"""Refactored settings dialog for the Dwellpy application."""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QFrame, QTabWidget, QWidget)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
import os

from ...config.constants import Colors, BORDER_RADIUS, Fonts
from ...utils.helpers import center_window, get_asset_path
from .settings.components.event_handlers import SettingsEventHandlers
from .settings.components.ui_components import create_section_header
from .settings.tabs.dwell_movement_tab import DwellMovementTab
from .settings.tabs.general_tab import GeneralTab
from .settings.tabs.visual_feedback_tab import VisualFeedbackTab
from .settings.tabs.widgets_tab import WidgetsTab
from .settings.tabs.oled_tab import OledTab


class SettingsDialog(QDialog):
    """Refactored settings dialog for Dwellpy configuration."""
    
    def __init__(self, settings_manager, button_manager, parent=None):
        """Initialize the settings dialog."""
        super().__init__(parent)
        
        # Store references
        self.settings_manager = settings_manager
        self.button_manager = button_manager
        
        # Initialize drag position
        self.drag_pos = None
        
        # Initialize event handlers FIRST
        self.event_handlers = SettingsEventHandlers(self)
        
        # Initialize tab components AFTER event handlers
        self.dwell_tab = DwellMovementTab(self)
        self.visual_tab = VisualFeedbackTab(self)
        self.widgets_tab = WidgetsTab(self)
        self.general_tab = GeneralTab(self)
        self.oled_tab = OledTab(self)
        
        # Setup UI
        self.setup_ui()
        
        # Connect signals
        self.connect_signals()
    
    def setup_ui(self):
        """Setup the dialog UI."""
        # Set window properties
        self.setWindowTitle("Dwellpy Settings")
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Try to set window icon
        try:
            icon_path = get_asset_path("Dwellpy.ico")
            if os.path.exists(icon_path):
                self.setWindowIcon(QIcon(icon_path))
        except Exception:
            pass  # Silently fail if icon can't be loaded
        
        # Apply dark theme with left-side tab styling
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {Colors.DARK_BG};
                color: {Colors.TEXT_COLOR};
                border: 1px solid {Colors.BORDER_COLOR};
                border-radius: {BORDER_RADIUS}px;
            }}
            QTabWidget::pane {{
                border: 1px solid {Colors.BORDER_COLOR};
                background-color: {Colors.DARK_BG};
                margin-top: 0px;
                border-radius: 0px 0px {BORDER_RADIUS}px {BORDER_RADIUS}px;
            }}
            QTabBar::tab {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 {Colors.DARK_BUTTON_BG}, stop:1 #252525);
                color: {Colors.TEXT_COLOR};
                padding: 12px 20px;  /* Increased from 8px 16px */
                margin-right: 2px;  /* Increased from 1px */
                border-top-left-radius: {BORDER_RADIUS}px;
                border-top-right-radius: {BORDER_RADIUS}px;
                border: 1px solid {Colors.BORDER_COLOR};
                border-bottom: none;
                font-family: {Fonts.PRIMARY_FAMILY};
                font-size: 11px;  /* Increased from 10px */
                font-weight: bold;
                min-width: 80px;  /* Increased from 70px */
            }}
            QTabBar::tab:selected {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 {Colors.BLUE_ACCENT}, stop:1 {Colors.BLUE_HOVER});
                border-color: {Colors.BLUE_ACCENT};
            }}
            QTabBar::tab:hover:!selected {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 {Colors.BLUE_HOVER}, stop:1 {Colors.BLUE_ACCENT});
                border-color: {Colors.BLUE_HOVER};
            }}
            QTabBar::tab:disabled {{
                background-color: {Colors.DARK_BG};
                color: #666666;
            }}
            QTabBar::tab:focus {{
                outline: 2px solid {Colors.BLUE_ACCENT};
                outline-offset: 2px;
            }}
        """)
        
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Tab widget (now at the top since no title bar)
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabPosition(QTabWidget.TabPosition.North)
        self.tab_widget.setDocumentMode(True)
        self.tab_widget.setMouseTracking(True)  # Enable mouse tracking for dragging
        main_layout.addWidget(self.tab_widget)
        
        # Create tabs using modularized components
        self.create_tabs()
        
        # Bottom section with OK button
        self.create_bottom_section(main_layout)
        
        # Set dialog size and position
        self.resize(700, 500)  # Reduced from 750x550 to minimize blank space
        center_window(self)
        
        # Set focus policy for better keyboard navigation
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.tab_widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        
        # Set accessibility properties
        self.setAccessibleName("Dwellpy Settings Dialog")
        self.setAccessibleDescription("Configure Dwellpy settings including dwell timing, visual feedback, and widget behavior")
        
        # Set tab order for better keyboard navigation
        self.setTabOrder(self.tab_widget, self.findChild(QPushButton, ""))  # OK button)
        
        # Install event filters on child widgets to enable dragging from anywhere
        self.install_drag_event_filters()
    
    def install_drag_event_filters(self):
        """Install event filters on child widgets to enable dragging from anywhere."""
        # Install event filter on tab widget
        self.tab_widget.installEventFilter(self)
        
        # Install event filter on bottom section
        bottom_widget = self.findChild(QFrame)
        if bottom_widget:
            bottom_widget.installEventFilter(self)
    
    def eventFilter(self, obj, event):
        """Event filter to handle mouse events for dragging from child widgets."""
        if event.type() == event.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.LeftButton:
                self.drag_pos = event.globalPosition().toPoint()
                return True
        elif event.type() == event.Type.MouseMove:
            if event.buttons() & Qt.MouseButton.LeftButton and self.drag_pos:
                new_pos = event.globalPosition().toPoint() - self.drag_pos
                self.move(self.pos() + new_pos)
                self.drag_pos = event.globalPosition().toPoint()
                return True
        elif event.type() == event.Type.MouseButtonRelease:
            if event.button() == Qt.MouseButton.LeftButton:
                self.drag_pos = None
                return True
        return super().eventFilter(obj, event)
    
    def mousePressEvent(self, event):
        """Handle mouse press for window dragging."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = event.globalPosition().toPoint()
            event.accept()
        else:
            super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """Handle mouse move for window dragging."""
        if event.buttons() & Qt.MouseButton.LeftButton and self.drag_pos:
            new_pos = event.globalPosition().toPoint() - self.drag_pos
            self.move(self.pos() + new_pos)
            self.drag_pos = event.globalPosition().toPoint()
            event.accept()
        else:
            super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """Handle mouse release for window dragging."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_pos = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)
    
    def create_behavior_tab(self):
        """Create a combined behavior tab with core dwell settings and general behavior."""
        from PyQt6.QtWidgets import QVBoxLayout, QFrame
        
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(8)
        
        # Core Dwell Settings Section
        dwell_header = self.create_section_header("Core Dwell Settings", 
                                                 "Essential settings that control how dwell clicking works")
        layout.addWidget(dwell_header)
        
        # Create a frame for all dwell settings
        dwell_settings_frame = QFrame()
        dwell_settings_layout = QVBoxLayout(dwell_settings_frame)
        dwell_settings_layout.setContentsMargins(10, 8, 10, 8)
        dwell_settings_layout.setSpacing(12)
        
        # Add dwell settings
        self.dwell_tab.create_move_limit_section(dwell_settings_layout)
        self.dwell_tab.create_dwell_time_section(dwell_settings_layout)
        layout.addWidget(dwell_settings_frame)
        
        # Application Behavior Section
        app_header = self.create_section_header("Application Behavior",
                                               "General application settings and startup behavior")
        layout.addWidget(app_header)
        
        # Create a frame for app behavior settings
        app_settings_frame = QFrame()
        app_settings_layout = QVBoxLayout(app_settings_frame)
        app_settings_layout.setContentsMargins(10, 8, 10, 8)
        app_settings_layout.setSpacing(12)
        
        # Add app behavior content
        self.general_tab.create_active_state_section(app_settings_layout)
        self.general_tab.create_ui_contraction_section(app_settings_layout)
        layout.addWidget(app_settings_frame)
        
        # Add minimal stretch to push content to the top
        layout.addStretch(1)
        
        return tab
    
    def create_section_header(self, title, description):
        """Create a section header."""
        return create_section_header(title, description)
    
    def create_tabs(self):
        """Create all tabs using modularized components."""
        # Behavior Tab (Core + General combined)
        behavior_tab = self.create_behavior_tab()
        self.tab_widget.addTab(behavior_tab, "Behavior")
        
        # Visual Feedback Tab
        visual_tab = self.visual_tab.create_tab()
        self.tab_widget.addTab(visual_tab, "Visual")
        
        # Widgets Tab (combines scroll and menu settings)
        widgets_tab = self.widgets_tab.create_tab()
        self.tab_widget.addTab(widgets_tab, "Widgets")

        # Theme and OLED burn-in protection
        oled_tab = self.oled_tab.create_tab()
        self.tab_widget.addTab(oled_tab, "OLED")
        
        # Add tooltips to tabs for better user experience
        self.tab_widget.setTabToolTip(0, "Core dwell clicking settings, startup behavior, and UI behavior")
        self.tab_widget.setTabToolTip(1, "Visual appearance and feedback settings")
        self.tab_widget.setTabToolTip(2, "Widget configuration - scroll and menu widgets")
        self.tab_widget.setTabToolTip(3, "Theme and OLED burn-in protection")
    
    def create_bottom_section(self, main_layout):
        """Create the bottom section with OK button."""
        bottom_frame = QFrame()
        bottom_frame.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                          stop:0 {Colors.DARK_BUTTON_BG}, stop:1 #252525);
                border-top: 1px solid {Colors.BORDER_COLOR};
                padding: 12px;
                border-bottom-left-radius: {BORDER_RADIUS}px;
                border-bottom-right-radius: {BORDER_RADIUS}px;
            }}
        """)
        
        bottom_layout = QVBoxLayout(bottom_frame)
        bottom_layout.setContentsMargins(15, 0, 15, 0)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setAlignment(Qt.AlignmentFlag.AlignRight)
        
        # OK button (now just closes the dialog since settings apply immediately)
        ok_button = QPushButton("OK")
        ok_button.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {Colors.BLUE_ACCENT}, stop:1 {Colors.BLUE_HOVER});
                color: white;
                border: none;
                border-radius: {BORDER_RADIUS}px;
                padding: 8px 16px;
                font-weight: bold;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {Colors.BLUE_HOVER}, stop:1 {Colors.BLUE_ACCENT});
            }}
            QPushButton:pressed {{
                background: {Colors.BLUE_ACCENT};
            }}
        """)
        ok_button.clicked.connect(self.close)
        button_layout.addWidget(ok_button)
        
        bottom_layout.addLayout(button_layout)
        
        main_layout.addWidget(bottom_frame)
    
    def keyPressEvent(self, event):
        """Handle key press events for accessibility."""
        if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            self.accept()
        elif event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() == Qt.Key.Key_Tab:
            # Allow normal tab navigation
            super().keyPressEvent(event)
        else:
            super().keyPressEvent(event)
    
    def connect_signals(self):
        """Connect all signal handlers."""
        # Slider value changes
        self.move_limit_slider.valueChanged.connect(self.event_handlers.update_move_limit_value)
        self.time_slider.valueChanged.connect(self.event_handlers.update_time_value)
        self.transparency_slider.valueChanged.connect(self.event_handlers.update_transparency_value)
        self.scroll_speed_slider.valueChanged.connect(self.event_handlers.update_scroll_speed_value)
        self.widget_delay_slider.valueChanged.connect(self.event_handlers.update_widget_delay_value)
        self.unlock_threshold_slider.valueChanged.connect(self.event_handlers.update_unlock_threshold_value)
        self.menu_size_slider.valueChanged.connect(self.event_handlers.update_menu_size_value)
        
        # Checkbox toggles
        self.transparency_check.toggled.connect(self.event_handlers.on_transparency_toggle)
        self.scroll_check.toggled.connect(self.event_handlers.on_scroll_toggle)
        self.menu_check.toggled.connect(self.event_handlers.on_menu_toggle)
        self.visible_clicks_check.toggled.connect(self.event_handlers.on_visible_clicks_toggle)
        self.active_check.toggled.connect(self.event_handlers.on_active_toggle)
        self.contract_ui_check.toggled.connect(self.event_handlers.on_contract_ui_toggle)
        self.auto_start_check.toggled.connect(self.event_handlers.on_auto_start_toggle)
        
        # Color button clicks are handled in the VisualFeedbackTab
    
    def showEvent(self, event):
        """Handle show event."""
        super().showEvent(event)
        # Ensure window stays on top
        self.raise_()
        self.activateWindow()
    
    def mouseDoubleClickEvent(self, event):
        """Handle double-click event for window dragging."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.close()
    
    def closeEvent(self, event):
        """Handle close event."""
        # Clean up timers
        self.event_handlers.cleanup_timers()
        super().closeEvent(event) 