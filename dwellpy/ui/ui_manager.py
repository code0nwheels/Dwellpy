"""UI management for the Dwell Clicker application."""

from PyQt6.QtWidgets import (QMainWindow, QWidget, QPushButton, 
                           QHBoxLayout)
from PyQt6.QtCore import Qt, QPoint, QSize, QTimer
from PyQt6.QtGui import QIcon
from .scroll_widget import ScrollWidget
from .menu_widget import MenuWidget
from .components.cursor_movement_detector import CursorMovementDetector
from .components.ui_contraction import UIContractionManager
from .components.widget_coordination import WidgetCoordinationMixin
from .burn_in import BurnInController
import logging
import time
import os

from ..config.constants import (
    BUTTON_SIZE, LAYOUT_MARGIN, LAYOUT_SPACING, BORDER_RADIUS,
    CONTRACT_DELAY, EXPAND_DELAY, WIDGET_UNLOCK_THRESHOLD_DEFAULT, ICON_MAPPING, MENU_ITEM_SIZE_DEFAULT
)
from ..utils.coordinate_manager import get_cursor_position_tuple
from ..utils.helpers import get_asset_path, load_icon_pixmap
from . import theme

logger = logging.getLogger(__name__)


class DwellClickerUI(WidgetCoordinationMixin):
    """UI Manager for the Dwell Clicker application with temporary/default modes."""
    
    def __init__(self, click_manager, dwell_detector, button_manager, window_manager):
        self.click_manager = click_manager
        self.dwell_detector = dwell_detector
        self.button_manager = button_manager
        self.window_manager = window_manager
        
        # These will be set later
        self.settings_manager = None
        self.exit_manager = None
        
        # State variables
        self.is_active = False
        
        # Mode tracking
        self.current_mode = "LEFT"       # Currently active mode
        self.default_mode = "LEFT"       # Mode to return to after temporary use
        self.is_temporary_mode = False   # Flag for temporary mode
        self.last_mode_selection = None  # For tracking double selection
        self.last_selection_time = 0     # For timing double selection
        
        self.drag_state = None  # Can be None, "down", or "up"

        # Toolbar button that expanding put under the cursor; dwells on it are
        # ignored until the cursor leaves it (see guard_button_under_cursor)
        self._guarded_button = None
        
        # Store button references
        self.buttons = {}
        
        # Transparency state
        self.is_cursor_over_window = False
        self.opacity_timer = QTimer()
        self.opacity_timer.setSingleShot(True)
        self.opacity_timer.timeout.connect(self.set_transparent)
        # Cached transparency values - refreshed by apply_transparency_settings()
        # so the hot mouse-enter/leave path doesn't re-read settings on every event.
        self._transparency_enabled = False
        self._transparent_opacity = 1.0

        # Stuck widget detection timer
        self.stuck_widget_timer = QTimer()
        self.stuck_widget_timer.timeout.connect(self._check_for_stuck_widgets)
        self.stuck_widget_timer.start(2000)  # Check every 2 seconds

        # UI Contraction state
        self.contraction_manager = UIContractionManager(self)

        self.scroll_widget = ScrollWidget()
        self.scroll_widget.set_active(False)  # Start inactive

        # Track scroll widget hover state
        self.scroll_hover = None
        self.scroll_dwell_start_time = None
        self.scroll_dwell_triggered = False

        # Initialize menu widget
        self.menu_widget = MenuWidget()
        self.menu_widget.set_active(False)  # Start inactive
        self.menu_widget.menu_item_triggered.connect(self.handle_menu_item_selection)
        self.menu_widget.ui_manager = self  # Set reference for state checking
        
        # Track menu widget hover state
        self.menu_hover = None
        self.menu_dwell_start_time = None
        self.menu_dwell_triggered = False
        
        # Track widget initial orientation for consistent positioning
        self.widgets_initial_orientation = None
        
        # Movement state tracking for widget visibility
        initial_delay = 0.2  # Default delay, will be updated when settings manager connects
        self.cursor_movement_detector = CursorMovementDetector(dwell_delay=initial_delay)
        self.widgets_hidden_for_movement = False
        
        # Add a property to store the unlock threshold
        self.widget_unlock_threshold = WIDGET_UNLOCK_THRESHOLD_DEFAULT
        
        # Precompute button stylesheets and per-button last-applied cache
        # so update_button_states() only re-applies a stylesheet when it
        # actually changes (avoiding redundant Qt restyle passes). Must run
        # before setup_ui() because setup_ui calls update_button_states.
        self._styles = self._build_button_styles()
        self._last_applied_style = {}

        # UI setup
        self.setup_ui()

        # OLED burn-in protection (orbit, dim, drift); configured in connect_managers
        self.burn_in = BurnInController(self)
        self.window_manager.burn_in = self.burn_in

        # Register button commands
        self.register_button_commands()

    def _build_button_styles(self):
        """Precompute the small set of stylesheets used by update_button_states().

        Colours come from the current theme; call apply_theme() to rebuild
        them after the theme (or its drift) changes.
        """
        p = theme.current()
        base = (
            f"border-radius: {BORDER_RADIUS}px;\n"
            "font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;\n"
            "font-size: 9pt;\n"
            "font-weight: bold;"
        )

        def make(bg, color, border, hover_bg, hover_border, include_font=True):
            body = (
                f"background-color: {bg};\n"
                f"color: {color};\n"
                f"border: 1px solid {border};\n"
                + (base if include_font else f"border-radius: {BORDER_RADIUS}px;")
            )
            return (
                "QPushButton {\n" + body + "\n}\n"
                "QPushButton:hover {\n"
                f"background-color: {hover_bg};\n"
                f"border: 1px solid {hover_border};\n"
                "}"
            )

        def accent(color, hover, include_font=True):
            # Dark fills the button with the accent; OLED only outlines it
            return make(p.fill(color), p.text, color,
                        p.hover_fill(hover), hover, include_font=include_font)

        # Distinct visual states used across all buttons.
        return {
            # Click-mode buttons (LEFT/DOUBLE/DRAG/RIGHT)
            "click_blue_default": accent(p.blue, p.blue_hover),
            "click_dark_normal": make(p.button_bg, p.text, p.border, p.gray_hover, p.blue),
            "click_red_temporary": accent(p.red, p.red_hover),
            # Disabled / inactive style: shared by click buttons when inactive,
            # by SETUP/MOVE when inactive, and by SCROLL/MENU when inactive.
            "inactive_gray": make(p.button_bg, p.disabled_text, p.border, p.gray_hover, p.light_hover),
            # EXIT button variants
            "util_active_exit": make(p.button_bg, p.text, p.border, p.gray_hover, p.red),
            "util_inactive_exit": make(p.button_bg, p.disabled_text, p.border, p.gray_hover, p.red),
            # SETUP/MOVE/SCROLL/MENU active-but-feature-disabled style
            "util_active_normal": make(p.button_bg, p.text, p.border, p.gray_hover, p.light_hover),
            # Feature-enabled green style (SCROLL/MENU when active and enabled)
            "feature_active_green": accent(p.green, p.green_hover),
            # ON/OFF button — no color/font; only bg + border + radius
            "on_green": accent(p.green, p.green_hover, include_font=False),
            "off_red": accent(p.red, p.red_hover, include_font=False),
        }

    def apply_theme(self, reload_icons=True):
        """Restyle the toolbar and floating widgets with the current theme.

        reload_icons=False is the cheap path used by the colour drift, which
        changes outline/accent colours but not icon brightness.
        """
        self._styles = self._build_button_styles()
        self._last_applied_style = {}
        self.window.setStyleSheet(theme.toolbar_background_style())
        if reload_icons:
            for button_id, button in self.buttons.items():
                icon = self._load_icon(button_id)
                if icon is not None:
                    button.setIcon(icon)
            self.menu_widget.reload_icons()
        self.update_button_states()
        self.contraction_manager.apply_theme(reload_icons=reload_icons)
        self.scroll_widget.update()
        self.menu_widget.update()

    def _load_icon(self, button_id):
        """The button's icon at the theme's icon brightness, or None."""
        icon_path = self._get_icon_path(button_id)
        if not icon_path or not os.path.exists(icon_path):
            return None
        return QIcon(load_icon_pixmap(os.path.basename(icon_path), theme.current().icon_opacity))

    def _apply_style(self, button_id, style_key):
        """Set a button's stylesheet only if it differs from the last applied one."""
        style = self._styles[style_key]
        if self._last_applied_style.get(button_id) is style:
            return
        self.buttons[button_id].setStyleSheet(style)
        self._last_applied_style[button_id] = style
    
    def connect_managers(self, settings_manager, exit_manager):
        """Connect to the settings and exit managers after initialization."""
        self.settings_manager = settings_manager
        self.exit_manager = exit_manager
        
        # Give settings manager a reference to this UI manager for transparency updates
        self.settings_manager.ui_manager = self
        
        # Give exit manager a reference to this UI manager for cleanup
        self.exit_manager.ui_manager = self
        
        # Theme first, so everything below is styled once in the right colours
        if theme.set_theme(self.settings_manager.get_setting('theme', 'dark')) is not theme.DARK:
            self.apply_theme()

        # Apply transparency settings once settings manager is connected
        self.apply_transparency_settings()
        
        # Apply expansion settings to ensure proper initial layout
        self.contraction_manager.apply_expansion_settings()
        
        # Apply default active state if configured BEFORE applying scroll settings
        if self.settings_manager.get_setting('default_active', False):
            self.is_active = True
            self.update_button_states()
        
        # Apply scroll widget settings AFTER setting the active state
        self.apply_scroll_settings()
        
        # Apply menu widget settings AFTER setting the active state
        self.apply_menu_settings()

        # Restore the saved menu icon size
        self.update_menu_item_size(self.settings_manager.get_setting('menu_item_size', MENU_ITEM_SIZE_DEFAULT))
        
        # Apply widget appearance settings
        self.apply_widget_appearance_settings()
        
        # Apply widget unlock threshold settings
        self.apply_widget_unlock_threshold_settings()
        
        # Apply contraction settings LAST, after all button states are set
        self.contraction_manager.apply_contraction_settings()

        self.burn_in.apply_settings()

    def update_theme(self, name):
        """Switch theme live (from the settings dialog)."""
        theme.set_theme(name)
        self.apply_theme()
    
    def register_button_commands(self):
        """Register button commands with the button manager."""
        # Register basic button commands
        self.button_manager.register_command("ON_OFF", self.toggle_active)
        self.button_manager.register_command("LEFT", lambda: self.set_mode("LEFT"))
        self.button_manager.register_command("DOUBLE", lambda: self.set_mode("DOUBLE"))
        self.button_manager.register_command("DRAG", lambda: self.set_mode("DRAG"))
        self.button_manager.register_command("RIGHT", lambda: self.set_mode("RIGHT"))
        self.button_manager.register_command("SCROLL", self.toggle_scroll_widget)
        self.button_manager.register_command("MENU", self.toggle_menu_widget)
        self.button_manager.register_command("CONTRACTED", self.contraction_manager.expand_ui)
        # SETUP and EXIT will be set by the respective managers
    
    def setup_ui(self):
        """Set up the main UI components."""
        # Create main window without frame
        self.window = QMainWindow()
        self.window.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.window.setFixedHeight(60)  # Set fixed height for the toolbar
        self.window.setStyleSheet(theme.toolbar_background_style())
        
        # Set window icon for taskbar display
        try:
            # Use platform-appropriate icon format
            if os.name == 'nt':  # Windows
                icon_path = get_asset_path("Dwellpy.ico")
            else:  # Linux/macOS
                icon_path = get_asset_path("Dwellpy.png")
                
            if os.path.exists(icon_path):
                self.window.setWindowIcon(QIcon(icon_path))
        except Exception:
            pass  # Silently fail if icon can't be loaded
        
        # Set up window transparency events
        self.setup_transparency_events()
        
        # Add close event handler for both widgets cleanup
        original_close_event = self.window.closeEvent
        def close_event_handler(event):
            burn_in = getattr(self, 'burn_in', None)
            if burn_in is not None:
                burn_in.stop()
            self.cleanup_scroll_widget()
            self.cleanup_menu_widget()
            if original_close_event:
                original_close_event(event)
            else:
                event.accept()
        self.window.closeEvent = close_event_handler
        
        # Create central widget
        central_widget = QWidget()
        central_widget.setObjectName(theme.TOOLBAR_CENTRAL)  # styled by the window's sheet
        self.window.setCentralWidget(central_widget)
        
        # Create button layout
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(LAYOUT_MARGIN, LAYOUT_MARGIN, LAYOUT_MARGIN, LAYOUT_MARGIN)
        button_layout.setSpacing(LAYOUT_SPACING)
        
        # Set the layout to the central widget
        central_widget.setLayout(button_layout)
        
        # Store original layout for contraction
        self.contraction_manager.original_layout = button_layout
        
        # Create buttons
        # ON/OFF button
        self.buttons["ON_OFF"] = self.create_button("ON/OFF", "green", "ON_OFF")
        button_layout.addWidget(self.buttons["ON_OFF"])
        
        # Click type buttons
        self.buttons["LEFT"] = self.create_button("LEFT", "blue", "LEFT")
        button_layout.addWidget(self.buttons["LEFT"])
        
        self.buttons["DOUBLE"] = self.create_button("DOUBLE", "blue", "DOUBLE")
        button_layout.addWidget(self.buttons["DOUBLE"])
        
        self.buttons["DRAG"] = self.create_button("DRAG", "blue", "DRAG")
        button_layout.addWidget(self.buttons["DRAG"])
        
        self.buttons["RIGHT"] = self.create_button("RIGHT", "blue", "RIGHT")
        button_layout.addWidget(self.buttons["RIGHT"])
        
        # Scroll toggle button
        self.buttons["SCROLL"] = self.create_button("SCROLL", "gray", "SCROLL")
        button_layout.addWidget(self.buttons["SCROLL"])
        
        # Menu toggle button
        self.buttons["MENU"] = self.create_button("MENU", "gray", "MENU")
        button_layout.addWidget(self.buttons["MENU"])
        
        # Utility buttons
        self.buttons["SETUP"] = self.create_button("SETUP", "gray", "SETUP")
        button_layout.addWidget(self.buttons["SETUP"])
        
        self.buttons["MOVE"] = self.create_button("MOVE", "gray", "MOVE")
        button_layout.addWidget(self.buttons["MOVE"])
        
        self.buttons["EXIT"] = self.create_button("EXIT", "red", "EXIT")
        button_layout.addWidget(self.buttons["EXIT"])

        # Highlight initial mode
        self.update_button_states()

        # Pre-warm the widget tree so Qt's one-time stylesheet/layout/icon-decode
        # work happens at startup rather than on the first hover-to-expand. Without
        # this, when contraction is enabled the buttons are hidden before the
        # window is ever shown, and the first .show() call after expansion stalls
        # the GUI thread for a few hundred ms.
        central_widget.ensurePolished()
        for button in self.buttons.values():
            button.ensurePolished()
            button.grab()
    
    def setup_transparency_events(self):
        """Set up window transparency based on cursor presence."""
        # Store original event handlers
        self.window.original_enterEvent = self.window.enterEvent
        self.window.original_leaveEvent = self.window.leaveEvent
        
        # Set custom event handlers
        self.window.enterEvent = self.on_window_enter
        self.window.leaveEvent = self.on_window_leave
        
        # Start with transparent state if enabled
        self.apply_transparency_settings()
    
    def apply_transparency_settings(self):
        """Refresh the cached transparency values and apply them to the window.

        Called once at startup and again whenever the transparency settings
        change (via SettingsManager.apply_setting). The hot mouse-enter/leave
        path then reads the cached values instead of the settings dict.
        """
        if not self.settings_manager:
            self._transparency_enabled = False
            self._transparent_opacity = 1.0
            self.window.setWindowOpacity(1.0)
            return

        self._transparency_enabled = self.settings_manager.get_setting('transparency_enabled', False)
        transparency_level = self.settings_manager.get_setting('transparency_level', 70)
        # Convert percentage to opacity (70% transparent = 0.3 opaque)
        self._transparent_opacity = (100 - transparency_level) / 100.0

        self.refresh_window_opacity()

    def refresh_window_opacity(self):
        """Opaque under the cursor; otherwise the lower of transparency and burn-in dim."""
        if self.is_cursor_over_window:
            self.window.setWindowOpacity(1.0)
            return
        opacity = self._transparent_opacity if self._transparency_enabled else 1.0
        burn_in = getattr(self, 'burn_in', None)  # not yet created during setup_ui
        if burn_in is not None:
            opacity = min(opacity, burn_in.away_opacity_cap())
        self.window.setWindowOpacity(opacity)
    

    
    def apply_scroll_settings(self):
        """Apply scroll widget settings from the settings manager."""
        if not self.settings_manager:
            return
        
        # Get scroll settings
        scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
        scroll_offset = self.settings_manager.get_setting('scroll_offset', 50)
        scroll_angle = self.settings_manager.get_setting('scroll_angle', 45)
        scroll_speed = self.settings_manager.get_setting('scroll_speed', 100)
        scroll_amount = self.settings_manager.get_setting('scroll_amount', 3)
        scroll_opacity_base = self.settings_manager.get_setting('scroll_opacity_base', 70)
        scroll_opacity_hover = self.settings_manager.get_setting('scroll_opacity_hover', 90)
        
        # Apply settings to scroll widget
        self.scroll_widget.set_offset(distance=scroll_offset, angle=scroll_angle)
        self.scroll_widget.set_scroll_speed(interval=scroll_speed, amount=scroll_amount)
        self.scroll_widget.set_opacity(
            base=scroll_opacity_base,  # Pass raw percentage values
            hover=scroll_opacity_hover
        )
        
        # Enable/disable scroll widget based on setting and active state
        should_be_active = self.is_active and scroll_enabled
        
        # Set the widget's active state, but respect the widget appearance delay
        # Instead of immediately showing the widget, let the movement detection system handle visibility
        if should_be_active != self.scroll_widget.is_active:
            if should_be_active:
                # When enabling, don't show immediately - set active state but keep hidden
                # The movement detection system will show it after the configured delay
                self.scroll_widget.is_active = True
                # Don't call show() here - let _show_widgets_for_movement() handle it
            else:
                # When disabling, immediately hide
                self.scroll_widget.set_active(False)
        
        # Update button states to reflect scroll setting changes
        self.update_button_states()
    
    def on_window_enter(self, event):
        """Handle cursor entering the window area."""
        self.is_cursor_over_window = True
        self.opacity_timer.stop()  # Cancel any pending transparency change
        self.contraction_manager.contract_timer.stop()  # Cancel any pending contraction
        self.burn_in.pointer_entered()  # undim and cancel any pending dim

        # Always make opaque when cursor is over window
        self.set_opaque()

        # Expand UI if contracted and contraction is enabled
        if self.contraction_manager.is_contracted and self.settings_manager and self.settings_manager.get_setting('contract_ui_enabled', False):
            self.contraction_manager.expand_timer.start(EXPAND_DELAY)
        
        # Call original event handler if it exists
        if hasattr(self.window, 'original_enterEvent'):
            self.window.original_enterEvent(event)
    
    def on_window_leave(self, event):
        """Handle cursor leaving the window area."""
        self.is_cursor_over_window = False
        self.contraction_manager.expand_timer.stop()  # Cancel any pending expansion

        # Only set transparency if enabled in settings (cached value)
        if self._transparency_enabled:
            # Add a small delay before making transparent to avoid flickering
            # when cursor moves between buttons
            self.opacity_timer.start(100)  # 100ms delay
        self.burn_in.pointer_left()  # dim after the configured time away
        
        # Start contraction timer if contraction is enabled and UI is not already contracted
        if (self.settings_manager and 
            self.settings_manager.get_setting('contract_ui_enabled', False) and 
            not self.contraction_manager.is_contracted):
            self.contraction_manager.contract_timer.start(CONTRACT_DELAY)
        
        # Call original event handler if it exists
        if hasattr(self.window, 'original_leaveEvent'):
            self.window.original_leaveEvent(event)
    
    def set_opaque(self):
        """Make the window fully opaque."""
        self.window.setWindowOpacity(1.0)
    
    def set_transparent(self):
        """Make the window transparent if cursor is not over it and transparency is enabled."""
        if not self.is_cursor_over_window:
            self.refresh_window_opacity()
    
    def create_button(self, text, color, button_id):
        """Create a styled button with hover behavior."""
        # Create button with fixed size (no text, will use icon)
        button = QPushButton()
        button.setFixedSize(QSize(BUTTON_SIZE[0], BUTTON_SIZE[1]))
        button.setObjectName(button_id)  # Store ID as object name
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        
        # Load and set icon (update_button_states() applies the stylesheet)
        icon = self._load_icon(button_id)
        if icon is not None:
            # Scale icon to fit button size minus padding
            icon_size = min(BUTTON_SIZE[0], BUTTON_SIZE[1]) - 10
            button.setIcon(icon)
            button.setIconSize(QSize(icon_size, icon_size))
        
        # Connect signals
        button.clicked.connect(lambda: self.on_button_click(button_id))
        
        # Store original event handlers for the button
        original_enter_event = button.enterEvent
        original_leave_event = button.leaveEvent
        
        # Create custom event handlers
        def custom_enter_event(event):
            self.on_button_hover(button_id, event)
            # Call original handler if it exists
            if original_enter_event:
                original_enter_event(event)
        
        def custom_leave_event(event):
            self.on_button_leave(button_id, event)
            # Call original handler if it exists
            if original_leave_event:
                original_leave_event(event)
        
        # Replace event handlers
        button.enterEvent = custom_enter_event
        button.leaveEvent = custom_leave_event
        
        # Special handling for MOVE button
        if button_id == "MOVE":
            button.mousePressEvent = lambda event: self.window_manager.start_drag(event, self.window)
        
        return button
    
    def on_button_click(self, button_id):
        """Handle physical clicks on buttons."""
        # For ON/OFF button, always allow regardless of active state
        if button_id == "ON_OFF":
            self.toggle_active("toolbar click")
            return
            
        # Don't allow other buttons if clicker is off
        if not self.is_active and button_id not in ["ON_OFF"]:
            return
            
        # Execute the appropriate command via button manager
        self.button_manager.execute_command(button_id)
    
    def on_button_hover(self, button_id, event):
        """Handle when mouse hovers over a button - visual feedback only."""
        # Store the current hover button in button manager
        self.button_manager.set_hover(button_id)
    
    def on_button_leave(self, button_id, event):
        """Handle when mouse leaves a button - visual feedback only."""
        # Clear the hover button in the button manager
        self.button_manager.clear_hover(button_id)
        
        # Don't clear MOVE button hover status while dragging
        if button_id == "MOVE" and self.window_manager.is_dragging:
            return
    
    def update_button_states(self):
        """Update button appearances to show temporary vs default modes."""
        # Click-mode buttons (LEFT/DOUBLE/DRAG/RIGHT)
        for button_name in ("LEFT", "DOUBLE", "DRAG", "RIGHT"):
            if not self.is_active:
                self._apply_style(button_name, "inactive_gray")
            elif button_name == self.default_mode:
                self._apply_style(button_name, "click_blue_default")
            else:
                self._apply_style(button_name, "click_dark_normal")

        # Temporary mode override - red
        if self.is_active and self.is_temporary_mode:
            self._apply_style(self.current_mode, "click_red_temporary")

        # ON/OFF button - icon + style
        icon = self._load_icon("ON_OFF")
        if icon is not None:
            self.buttons["ON_OFF"].setIcon(icon)
        self._apply_style("ON_OFF", "on_green" if self.is_active else "off_red")

        # Utility buttons
        for button_name in ("SETUP", "MOVE", "EXIT"):
            if self.is_active:
                key = "util_active_exit" if button_name == "EXIT" else "util_active_normal"
            else:
                key = "util_inactive_exit" if button_name == "EXIT" else "inactive_gray"
            self._apply_style(button_name, key)

        # SCROLL button - depends on active state + scroll_enabled setting
        if "SCROLL" in self.buttons:
            scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True) if self.settings_manager else True
            if self.is_active and scroll_enabled:
                key = "feature_active_green"
            elif self.is_active:
                key = "util_active_normal"
            else:
                key = "inactive_gray"
            self._apply_style("SCROLL", key)

        # MENU button - depends on active state + menu_enabled setting
        if "MENU" in self.buttons:
            menu_enabled = self.settings_manager.get_setting('menu_enabled', True) if self.settings_manager else True
            if self.is_active and menu_enabled:
                key = "feature_active_green"
            elif self.is_active:
                key = "util_active_normal"
            else:
                key = "inactive_gray"
            self._apply_style("MENU", key)

    def _toolbar_button_at(self, position):
        """ID of the visible toolbar button at a global (x, y) position, or None."""
        point = QPoint(int(position[0]), int(position[1]))
        for button_id, button in self.buttons.items():
            if button.isVisible() and button.rect().contains(button.mapFromGlobal(point)):
                return button_id
        return None

    def guard_button_under_cursor(self):
        """
        Ignore dwells on the button the expanding toolbar put under the cursor.

        ON/OFF appears exactly where the contracted button was, so resting
        there to open the toolbar would also switch the clicker off. Physical
        clicks still work, and so does switching on, when every other button
        is inert anyway.
        """
        self._guarded_button = None
        try:
            position = get_cursor_position_tuple()
        except Exception:
            logger.exception("Could not read the cursor position after expanding")
            return
        # Show and place the rebuilt contents now: Qt would otherwise do it on
        # the next pass of the event loop, and no button would be found here
        self.window.centralWidget().show()
        self.window.layout().activate()
        self.window.centralWidget().layout().activate()
        self._guarded_button = self._toolbar_button_at(position)

    def _update_expansion_guard(self, cursor_pos):
        """Lift the guard once the cursor has left the guarded button."""
        if (self._guarded_button is not None
                and self._toolbar_button_at(cursor_pos) != self._guarded_button):
            self._guarded_button = None

    def toggle_active(self, source="unknown"):
        """Switch the clicker on or off, and the scroll and menu widgets with it.

        source says what asked for it, for the log.
        """
        self.is_active = not self.is_active
        logger.info("Clicker switched %s by %s", "on" if self.is_active else "off", source)
        
        # Clear button hover state when turning off to prevent stuck hover states
        if not self.is_active:
            self.button_manager.clear_hover()
            # Never leave the mouse button held down once the clicker is off -
            # with dwell clicks disabled there would be no way to release it
            self.release_held_drag()
        
        self.update_button_states()

        # Reset movement state when toggling - start with widgets hidden to respect appearance delay
        if self.is_active:
            # When activating, start with widgets hidden so they appear after the configured delay
            self.widgets_hidden_for_movement = True
        else:
            # When deactivating, widgets should be hidden anyway
            self.widgets_hidden_for_movement = False
        
        # Update contracted button text if UI is contracted
        self.contraction_manager.update_contracted_button_state()
        
        # Apply scroll settings which will show/hide widget based on active state
        self.apply_scroll_settings()
        
        # Apply menu settings which will show/hide widget based on active state
        self.apply_menu_settings()
    
    def set_mode(self, mode):
        """Set click mode with improved temporary/default behavior."""
        current_time = time.monotonic()
        
        # Determine if this button should currently be blue (permanent)
        # A button is visually blue if it matches what update_button_states() makes blue:
        # 1. It's the default mode button AND we're active AND
        # 2. Either we're not in temporary mode, OR this button is not the current temporary mode
        is_default_mode_button = (mode == self.default_mode)
        will_be_overridden_red = (self.is_active and self.is_temporary_mode and mode == self.current_mode)
        is_button_currently_blue = (is_default_mode_button and self.is_active and not will_be_overridden_red)
        
        # If clicking on a blue button (permanent mode), always ignore the click
        if is_button_currently_blue:
            return
        
        # If selecting the current mode...
        if mode == self.current_mode:
            # If it's temporary (red button), make it permanent (turn blue)
            if self.is_temporary_mode:
                self.default_mode = mode
                self.is_temporary_mode = False
            # If it's already permanent, ignore (this case should be caught above)
            else:
                return
        else:
            # Selecting a different mode - make it temporary (turn red)
            self.current_mode = mode
            self.is_temporary_mode = True
        
        # Update tracking variables
        self.last_mode_selection = mode
        self.last_selection_time = current_time
        
        # Abandon any active drag - release the button rather than leaving it held
        self.release_held_drag()

        # Update UI to reflect new state
        self.update_button_states()
        
        # Update contracted button text if UI is contracted
        self.contraction_manager.update_contracted_button_state()
    
    def process_dwell_event(self, center):
        """Process a dwell event with scroll and menu widget support."""
        # If a drag is in progress, the next dwell ALWAYS releases it - wherever it
        # lands, including on toolbar buttons. Otherwise a dwell on a button (e.g.
        # ON/OFF) would run that button's command and leave the mouse button held.
        # While the button is held, Qt's implicit mouse grab also stops hover state
        # updating, so button hover can't be trusted here anyway.
        if self.drag_state == "down":
            self.handle_drag(center)
            return

        # Handle scroll widget dwell
        if self.scroll_hover:
            if not self.scroll_widget.is_scrolling:
                self.scroll_widget.start_scrolling(self.scroll_hover)
            return

        # Handle menu widget dwell selection
        if self.menu_hover and self.menu_hover not in ['hamburger', 'expanded']:
            self.menu_widget.trigger_menu_item(self.menu_hover)
            # After triggering, reset hover to prevent immediate re-triggering
            self.menu_hover = None
            # Don't reset mode for menu widget selections (same as main UI buttons)
            return

        # Resting on the menu's hamburger or the empty part of the expanded
        # menu is not a click: the menu window is input-transparent, so a
        # click here would land on whatever application is underneath.
        if self.menu_hover in ('hamburger', 'expanded'):
            return

        # Stop scrolling if we've moved away from the scroll widget
        if self.scroll_widget.is_scrolling:
            self.scroll_widget.stop_scrolling()

        # Not a click either: one would press the button physically
        if (self.is_active and self._guarded_button is not None
                and self._toolbar_button_at(center) == self._guarded_button):
            return

        # Get current hover button from button manager
        current_hover = self.button_manager.get_current_hover()
        
        # Check if we're hovering over a button
        if current_hover is not None:
            button_id = current_hover
            
            # Always allow ON/OFF button to be toggled regardless of active state
            if button_id == "ON_OFF":
                self.toggle_active("toolbar dwell")
                return
            
            # Handle contracted button - always allow expansion
            if button_id == "CONTRACTED":
                self.contraction_manager.expand_ui()
                return
                
            # For all other buttons (except MOVE), only act if clicker is active
            if self.is_active and button_id != "MOVE":
                # Execute the command via button manager
                self.button_manager.execute_command(button_id)
                # Don't reset mode for UI button clicks
                return
            
            # If clicker is inactive, don't process other buttons
        if not self.is_active:
            return
        
        # No button detected or button handling complete, process normal dwell clicks
        # Only process if clicker is active
        if not self.is_active:
            return
        
        # Handle DRAG mode
        if self.current_mode == "DRAG":
            self.handle_drag(center)
            return  # Don't reset temporary mode for drag operations
        
        # Perform the appropriate click action for other modes
        if self.current_mode == "LEFT":
            self.click_manager.perform_left_click(center)
        elif self.current_mode == "RIGHT":
            self.click_manager.perform_right_click(center)
        elif self.current_mode == "DOUBLE":
            self.click_manager.perform_double_click(center)
        
        # If this was a temporary mode, switch back to default
        if self.is_temporary_mode:
            self.current_mode = self.default_mode
            self.is_temporary_mode = False
            self.update_button_states()
            # Update contracted button text if UI is contracted
            self.contraction_manager.update_contracted_button_state()
            # Force menu widget to repaint to show the reverted state
            if hasattr(self, 'menu_widget'):
                self.menu_widget.update()
    
    def release_held_drag(self):
        """Release the mouse button if a dwell drag is holding it, and reset drag state."""
        self.click_manager.release_if_held()
        self.drag_state = None

    def handle_drag(self, center):
        """Handle drag operations that require two dwells."""
        
        # Regular drag operation for mouse
        if self.drag_state is None:
            # First dwell - mouse down
            success = self.click_manager.mouse_down()
            
            if success:
                self.drag_state = "down"
        
        elif self.drag_state == "down":
            # Second dwell - mouse up
            success = self.click_manager.mouse_up()
            
            if success:
                self.drag_state = None
                
                # After completing drag, switch back to default if temporary
                if self.is_temporary_mode:
                    self.current_mode = self.default_mode
                    self.is_temporary_mode = False
        
        self.update_button_states()
        # Update contracted button text if UI is contracted
        self.contraction_manager.update_contracted_button_state()


    
    
    
    
    def _refresh_button_hover_states(self):
        """Force a refresh of button hover states by simulating mouse movement."""
        try:
            from PyQt6.QtCore import QCoreApplication
            from PyQt6.QtGui import QCursor
            
            # Get current cursor position
            cursor_pos = QCursor.pos()
            
            # Clear all button hover states first
            self.button_manager.clear_hover()
            
            # Check which button (if any) should be hovered based on current cursor position
            for button_id, button in self.buttons.items():
                if button.isVisible():
                    # Convert global cursor position to button coordinates
                    button_pos = button.mapFromGlobal(cursor_pos)
                    
                    # Check if cursor is within button bounds
                    if button.rect().contains(button_pos):
                        # Manually trigger the hover state
                        self.button_manager.set_hover(button_id)
                        break
            # Process any pending Qt events to ensure proper state updates
            QCoreApplication.processEvents()
            
        except Exception:
            # If there's any error, just clear the hover state
            self.button_manager.clear_hover()
    
    def handle_menu_item_selection(self, item_id):
        """Handle selection of a menu item."""
        if item_id == 'LEFT':
            self.set_mode('LEFT')
        elif item_id == 'DOUBLE':
            self.set_mode('DOUBLE')
        elif item_id == 'RIGHT':
            self.set_mode('RIGHT')
        elif item_id == 'DRAG':
            self.set_mode('DRAG')
        elif item_id == 'OFF':
            # Turn off the application with special handling for menu widget interaction
            if self.is_active:
                # First hide the menu widget to prevent event conflicts
                self.menu_widget.set_active(False)
                # Clear any menu widget hover states
                self.menu_hover = None
                self.menu_dwell_start_time = None
                self.menu_dwell_triggered = False
                # Now toggle the application off
                self.toggle_active("menu widget")
                # Force a refresh of mouse hover state for main UI
                self._refresh_button_hover_states()
        elif item_id == 'SETUP':
            # Execute the setup command if available
            if self.settings_manager:
                self.button_manager.execute_command('SETUP')
        
        # Force menu widget to repaint to show updated blue/red states
        if item_id in ['LEFT', 'DOUBLE', 'RIGHT', 'DRAG']:
            self.menu_widget.update()
    
    def toggle_menu_widget(self):
        """Toggle the menu widget on/off."""
        if not self.settings_manager:
            return
        
        # Get current menu enabled state and toggle it
        current_menu_enabled = self.settings_manager.get_setting('menu_enabled', True)
        new_menu_enabled = not current_menu_enabled
        
        # Update setting
        self.settings_manager.set_setting('menu_enabled', new_menu_enabled)
        
        # Apply the new menu settings (this handles show/hide)
        self.apply_menu_settings()
        
        # Update button states to reflect new state
        self.update_button_states()
    
    def toggle_scroll_widget(self):
        """Toggle the scroll widget on/off."""
        if not self.settings_manager:
            return
        
        # Get current scroll enabled state and toggle it
        current_scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
        new_scroll_enabled = not current_scroll_enabled
        
        # Update setting
        self.settings_manager.set_setting('scroll_enabled', new_scroll_enabled)
        
        # Apply the new scroll settings (this handles show/hide)
        self.apply_scroll_settings()
        
        # Update button states to reflect new state
        self.update_button_states()
    
    def cleanup_scroll_widget(self):
        """Clean up the scroll widget and UI contraction before application exit."""
        if hasattr(self, 'scroll_widget') and self.scroll_widget:
            # Stop any active scrolling
            self.scroll_widget.stop_scrolling()
            # Deactivate the widget (this will hide it)
            self.scroll_widget.set_active(False)
            # Close the widget completely
            self.scroll_widget.close()
            # Clear hover state
            self.scroll_hover = None
            self.scroll_dwell_start_time = None
            self.scroll_dwell_triggered = False
        
        # Clean up UI contraction
        if hasattr(self, 'contraction_manager'):
            self.contraction_manager.contract_timer.stop()
            self.contraction_manager.expand_timer.stop()
        if hasattr(self, 'opacity_timer'):
            self.opacity_timer.stop()
        
        # Expand UI if contracted
        if self.contraction_manager.is_contracted:
            self.contraction_manager.expand_ui()
    
    def cleanup_menu_widget(self):
        """Clean up the menu widget before application exit."""
        if hasattr(self, 'menu_widget') and self.menu_widget:
            # Deactivate the widget (this will hide it)
            self.menu_widget.set_active(False)
            # Close the widget completely
            self.menu_widget.close()
            # Clear hover state
            self.menu_hover = None
            self.menu_dwell_start_time = None
            self.menu_dwell_triggered = False

    def apply_menu_settings(self):
        """Apply menu widget settings from the settings manager."""
        if not self.settings_manager:
            return
        
        # Get menu settings
        menu_enabled = self.settings_manager.get_setting('menu_enabled', True)
        menu_offset = self.settings_manager.get_setting('menu_offset', 100)
        menu_angle = self.settings_manager.get_setting('menu_angle', -45)
        menu_opacity_base = self.settings_manager.get_setting('menu_opacity_base', 80)
        menu_opacity_hover = self.settings_manager.get_setting('menu_opacity_hover', 95)
        
        # Apply settings to menu widget
        self.menu_widget.set_offset(distance=menu_offset, angle=menu_angle)
        self.menu_widget.set_opacity(
            base=menu_opacity_base,
            hover=menu_opacity_hover
        )
        
        # Enable/disable menu widget based on setting and active state
        should_be_active = self.is_active and menu_enabled
        
        # Set the widget's active state, but respect the widget appearance delay
        # Instead of immediately showing the widget, let the movement detection system handle visibility
        if should_be_active != self.menu_widget.is_active:
            if should_be_active:
                # When enabling, don't show immediately - set active state but keep hidden
                # The movement detection system will show it after the configured delay
                self.menu_widget.is_active = True
                # Don't call show() here - let _show_widgets_for_movement() handle it
            else:
                # When disabling, immediately hide
                self.menu_widget.set_active(False)
        
        # Update button states to reflect menu setting changes
        self.update_button_states()
    
    def apply_widget_appearance_settings(self):
        """Apply widget appearance settings from the settings manager."""
        if not self.settings_manager:
            return
        
        # Get widget appearance delay setting
        appearance_delay = self.settings_manager.get_setting('widget_appearance_delay', 0.2)
        
        # Update the movement detector with the new delay
        self.cursor_movement_detector.set_dwell_delay(appearance_delay)
    
    def apply_widget_unlock_threshold_settings(self):
        """Apply widget unlock threshold from settings."""
        if not self.settings_manager:
            return
        
        # Get settings with defaults
        threshold = self.settings_manager.get_setting(
            'widget_unlock_threshold', 
            WIDGET_UNLOCK_THRESHOLD_DEFAULT
        )
        self.set_unlock_threshold(threshold)
    
    def set_unlock_threshold(self, threshold: int):
        """Set the widget unlock threshold."""
        self.widget_unlock_threshold = threshold
        
        # Update the unlock threshold on individual widgets
        if hasattr(self, 'menu_widget') and self.menu_widget:
            self.menu_widget.set_unlock_threshold(threshold)
        if hasattr(self, 'scroll_widget') and self.scroll_widget:
            self.scroll_widget.set_unlock_threshold(threshold)
    
    
    

    def update_menu_item_size(self, size):
        """Update the menu item size."""
        if self.menu_widget:
            self.menu_widget.set_item_size(size)
    
    def _get_icon_path(self, button_id):
        """Get the icon path for a button ID."""
        # Special case for ON_OFF button - use different icon based on state
        if button_id == "ON_OFF":
            icon_file = "on.png" if self.is_active else "off.png"
        else:
            icon_file = ICON_MAPPING.get(button_id, "setup.png")  # Default to setup icon
            
        try:
            return get_asset_path(icon_file)
        except Exception:
            return None
