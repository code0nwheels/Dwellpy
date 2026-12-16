"""Settings management for the Dwellpy application."""

import json
import os
import logging
from typing import Any, Dict, Optional

from ..config.constants import (
    DEFAULT_SETTINGS, SETTINGS_FILENAME,
    MIN_MOVE_LIMIT, MAX_MOVE_LIMIT,
    MIN_DWELL_TIME, MAX_DWELL_TIME,
    MIN_TRANSPARENCY, MAX_TRANSPARENCY,
    WIDGET_APPEARANCE_DELAY_MIN, WIDGET_APPEARANCE_DELAY_MAX,
    WIDGET_UNLOCK_THRESHOLD_MIN, WIDGET_UNLOCK_THRESHOLD_MAX,
    MENU_ITEM_SIZE_MIN, MENU_ITEM_SIZE_MAX,
    EXPANSION_DIRECTIONS, DEFAULT_EXPANSION_DIRECTION
)
from ..config.settings_schema import sanitize_settings
from .autostart import apply_auto_start
from ..utils.helpers import (
    get_settings_file_path, get_fallback_settings_file_path, get_screen_center, clamp_value
)

# How long to wait after the last change before writing settings to disk.
# Dragging a slider changes a setting many times a second.
SAVE_DEBOUNCE_MS = 400


def normalize_expansion_direction(direction: Any) -> str:
    """Map any stored expansion direction onto one the toolbar supports.

    Older builds offered up/down/left/right in the settings dialog even though
    the toolbar only lays out horizontally or vertically.
    """
    legacy = {'up': 'vertical', 'down': 'vertical', 'left': 'horizontal', 'right': 'horizontal'}
    direction = legacy.get(direction, direction)
    return direction if direction in EXPANSION_DIRECTIONS else DEFAULT_EXPANSION_DIRECTION
from ..ui.dialogs.settings_dialog import SettingsDialog


class SettingsManager:
    """
    Manages application settings and persistence.
    
    This class handles:
    - Loading and saving settings to disk
    - Providing settings access interface
    - Applying settings to other components
    - Managing the settings UI dialog
    """
    
    def __init__(self, dwell_detector, settings_file: Optional[str] = None,
                 fallback_settings_file: Optional[str] = None):
        """
        Initialize the settings manager.
        
        Args:
            dwell_detector: The DwellDetector instance to configure
            settings_file: Override for the settings file location (used by tests)
            fallback_settings_file: Override for the per-user fallback location (used by tests)
        """
        self.logger = logging.getLogger(__name__)
        self.dwell_detector = dwell_detector
        self._settings_file = settings_file
        self._fallback_settings_file = fallback_settings_file
        self._save_timer = None
        self.settings_dialog: Optional[SettingsDialog] = None
        
        # Initialize settings with defaults
        self.settings: Dict[str, Any] = DEFAULT_SETTINGS.copy()
        
        # Reference to UI manager for immediate updates (set by UI manager)
        self.ui_manager = None
        
        # Load settings from disk
        self.load_settings()
        
        # Apply loaded settings to detector
        self.apply_detector_settings()
        
        self.logger.info("Settings manager initialized")
    
    def get_setting(self, key: str, default: Any = None) -> Any:
        """
        Get a setting value with optional default fallback.
        
        Args:
            key: Setting key to retrieve
            default: Default value if key doesn't exist
            
        Returns:
            The setting value or default
        """
        return self.settings.get(key, default)
    
    def set_setting(self, key: str, value: Any) -> None:
        """
        Set a setting value.
        
        Args:
            key: Setting key to set
            value: Value to set
        """
        old_value = self.settings.get(key)
        if old_value == value:
            return  # No change
        
        self.settings[key] = value
        self.logger.debug(f"Setting changed: {key} = {value} (was: {old_value})")
        
        # Apply immediately; write to disk shortly afterwards
        self.apply_setting(key, value)
        self._schedule_save()

    def _schedule_save(self) -> None:
        """Save soon, coalescing bursts of changes into one write."""
        from PyQt6.QtCore import QCoreApplication, QTimer
        if QCoreApplication.instance() is None:
            # No event loop to run a timer on (e.g. unit tests)
            self.save_settings()
            return
        if self._save_timer is None:
            self._save_timer = QTimer()
            self._save_timer.setSingleShot(True)
            self._save_timer.timeout.connect(self.save_settings)
        self._save_timer.start(SAVE_DEBOUNCE_MS)
    
    def apply_setting(self, key: str, value: Any) -> None:
        """Apply a single setting immediately."""
        apply_map = {
            'move_limit': self.update_move_limit,
            'dwell_time': self.update_dwell_time,
            'transparency_enabled': self.update_transparency_enabled,
            'transparency_level': self.update_transparency_level,
            'scroll_enabled': self.update_scroll_enabled,
            'scroll_speed': self.update_scroll_speed,
            'visible_clicks_enabled': self.update_visible_clicks_enabled,
            'default_active': self.update_default_active,
            'contract_ui_enabled': self.update_contract_ui_enabled,
            'expansion_direction': self.update_expansion_direction,
            'auto_start_enabled': lambda val: self.update_auto_start_enabled(val)[0],
            'widget_appearance_delay': self.update_widget_appearance_delay,
            'widget_unlock_threshold': self.update_widget_unlock_threshold,
            'menu_item_size': self.update_menu_item_size,
            'theme': self.update_theme,
        }
        for burn_in_key in ('burnin_orbit_enabled', 'burnin_orbit_px', 'burnin_orbit_secs',
                            'burnin_dim_enabled', 'burnin_dim_after_secs', 'burnin_dim_opacity',
                            'burnin_drift_enabled'):
            apply_map[burn_in_key] = self.update_burn_in
        
        # Click colours need no apply step: the feedback widget reads the
        # 'click_color_*' settings each time it draws.
        if key in apply_map:
            apply_map[key](value)
    
    def apply_detector_settings(self) -> None:
        """Apply current settings to the dwell detector."""
        # Apply movement limit
        move_limit = clamp_value(
            self.settings['move_limit'], 
            MIN_MOVE_LIMIT, 
            MAX_MOVE_LIMIT
        )
        self.dwell_detector.move_limit = move_limit
        
        # Apply dwell time
        dwell_time = clamp_value(
            self.settings['dwell_time'],
            MIN_DWELL_TIME,
            MAX_DWELL_TIME
        )
        self.dwell_detector.dwell_time = dwell_time
        
        self.logger.info(f"Applied settings to detector: move_limit={move_limit}px, dwell_time={dwell_time}s")
        
        # Also apply to the cursor movement detector in the UI manager if it exists
        if self.ui_manager and hasattr(self.ui_manager, 'cursor_movement_detector'):
            self.ui_manager.cursor_movement_detector.set_movement_threshold(move_limit)
    
    def get_settings_file_path(self) -> str:
        """Get the path to the settings file."""
        return self._settings_file or get_settings_file_path(SETTINGS_FILENAME)

    def get_fallback_settings_file_path(self) -> str:
        """Get the per-user path, used when the application directory is read-only."""
        return self._fallback_settings_file or get_fallback_settings_file_path(SETTINGS_FILENAME)

    def _newer_fallback_file(self, settings_file: str) -> Optional[str]:
        """The per-user settings file, if it should be loaded instead of settings_file.

        That is the case when it is the only one, or the more recently saved
        one: a version that kept settings per user, or a save that could not
        be written next to the application.
        """
        fallback_file = self.get_fallback_settings_file_path()
        if os.path.abspath(fallback_file) == os.path.abspath(settings_file):
            return None
        try:
            if not os.path.exists(fallback_file):
                return None
            if not os.path.exists(settings_file):
                return fallback_file
            if os.path.getmtime(fallback_file) > os.path.getmtime(settings_file):
                return fallback_file
        except OSError as e:
            self.logger.warning(f"Could not compare settings files: {e}")
        return None
    
    def load_settings(self) -> None:
        """Load settings from JSON file, validating every value."""
        settings_file = self.get_settings_file_path()
        source = settings_file if os.path.exists(settings_file) else None
        fallback_file = self._newer_fallback_file(settings_file)
        migrating = fallback_file is not None
        if migrating:
            source = fallback_file

        if source is None:
            # Set default position near screen center for new installations
            self.settings = DEFAULT_SETTINGS.copy()
            center_x, center_y = get_screen_center()
            self.settings['window_position'] = (center_x - 150, center_y - 25)
            self.logger.info("No existing settings file found, using defaults")
            return

        self.logger.info(f"Loading settings from: {source}")
        try:
            with open(source, 'r', encoding='utf-8') as f:
                loaded_settings = json.load(f)
        except (OSError, ValueError) as e:
            # Unreadable or corrupt: keep a copy for the user, then use defaults
            self.logger.error(f"Could not read settings from {source}: {e}")
            self._backup_corrupt_file(source)
            self.settings = DEFAULT_SETTINGS.copy()
            center_x, center_y = get_screen_center()
            self.settings['window_position'] = (center_x - 150, center_y - 25)
            return

        self.settings, problems = sanitize_settings(loaded_settings)
        for problem in problems:
            self.logger.warning(f"Settings: {problem}")
        self.logger.info(f"Loaded settings ({len(problems)} adjustment(s))")

        if migrating:
            self.logger.info(f"Copying settings from {source} to {settings_file}")
            self.save_settings()

    def _backup_corrupt_file(self, path: str) -> None:
        """Keep a corrupt settings file aside instead of silently overwriting it."""
        try:
            os.replace(path, path + ".corrupt")
            self.logger.info(f"Kept the unreadable settings file as {path}.corrupt")
        except OSError as e:
            self.logger.warning(f"Could not set aside corrupt settings file: {e}")
    
    def save_settings(self) -> None:
        """Save current settings to JSON file (atomically)."""
        if self._save_timer is not None:
            self._save_timer.stop()

        settings_file = self.get_settings_file_path()
        try:
            self._write_settings_file(settings_file)
            self.logger.debug(f"Settings saved to: {settings_file}")
            return
        except Exception as e:
            first_error = e

        # The application directory may be read-only (e.g. Program Files
        # without administrator rights): keep the settings per user instead.
        fallback_file = self.get_fallback_settings_file_path()
        if os.path.abspath(fallback_file) == os.path.abspath(settings_file):
            self.logger.error(f"Error saving settings: {first_error}")
            return
        try:
            self._write_settings_file(fallback_file)
            self.logger.warning(f"Could not save settings to {settings_file} ({first_error}); "
                                f"saved to {fallback_file} instead")
        except Exception as e:
            self.logger.error(f"Error saving settings to {settings_file} ({first_error}) "
                              f"and to {fallback_file} ({e})")

    def _write_settings_file(self, settings_file: str) -> None:
        """Write the settings to a temporary file and swap it in, so a crash
        mid-write can never leave a truncated settings file behind."""
        temp_file = settings_file + ".tmp"
        try:
            os.makedirs(os.path.dirname(settings_file), exist_ok=True)
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_file, settings_file)
        except Exception:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except OSError:
                pass
            raise

    def open_setup(self, button_manager, parent_window=None) -> None:
        """
        Open the settings dialog.
        
        Args:
            button_manager: ButtonManager instance for button interactions
            parent_window: Parent window for the dialog
        """
        # Check if dialog is already open
        if self.settings_dialog is not None and self.settings_dialog.isVisible():
            # Bring existing dialog to front
            self.settings_dialog.raise_()
            self.settings_dialog.activateWindow()
            self.logger.debug("Settings dialog already open, bringing to front")
            return
        
        # Create new settings dialog
        self.settings_dialog = SettingsDialog(
            settings_manager=self,
            button_manager=button_manager,
            parent=parent_window
        )
        
        # Show the dialog
        self.settings_dialog.show()
        self.logger.info("Settings dialog opened")
    
    
    def update_theme(self, name: str) -> None:
        """Switch the colour theme ('dark' or 'oled') immediately."""
        self.settings['theme'] = name
        if self.ui_manager:
            self.ui_manager.update_theme(name)
        self.logger.info(f"Theme: {name}")

    def update_burn_in(self, _value: Any = None) -> None:
        """Re-read the burn-in protection settings (orbit, dim, drift)."""
        if self.ui_manager and getattr(self.ui_manager, 'burn_in', None):
            self.ui_manager.burn_in.apply_settings()

    def update_move_limit(self, value: int) -> None:
        """
        Update move limit setting and apply immediately.
        
        Args:
            value: New move limit value in pixels
        """
        clamped_value = clamp_value(value, MIN_MOVE_LIMIT, MAX_MOVE_LIMIT)
        self.settings['move_limit'] = clamped_value
        self.dwell_detector.move_limit = clamped_value
        
        # Sync widget appearance movement threshold with dwell detection
        if self.ui_manager and hasattr(self.ui_manager, 'cursor_movement_detector'):
            self.ui_manager.cursor_movement_detector.set_movement_threshold(clamped_value)
        
        self.logger.info(f"Move limit updated to: {clamped_value}px")
    
    def update_dwell_time(self, value: float) -> None:
        """
        Update dwell time setting and apply immediately.
        
        Args:
            value: New dwell time value in seconds
        """
        clamped_value = clamp_value(value, MIN_DWELL_TIME, MAX_DWELL_TIME)
        self.settings['dwell_time'] = clamped_value
        self.dwell_detector.dwell_time = clamped_value
        self.logger.info(f"Dwell time updated to: {clamped_value}s")
    
    def update_transparency_enabled(self, enabled: bool) -> None:
        """
        Update transparency enabled setting and apply immediately.
        
        Args:
            enabled: Whether transparency is enabled
        """
        self.settings['transparency_enabled'] = enabled
        
        # Apply transparency change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.apply_transparency_settings()
        
        self.logger.info(f"Transparency enabled: {enabled}")
    
    def update_transparency_level(self, level: int) -> None:
        """
        Update transparency level setting and apply immediately.
        
        Args:
            level: Transparency level as percentage (0-100)
        """
        clamped_level = clamp_value(level, MIN_TRANSPARENCY, MAX_TRANSPARENCY)
        self.settings['transparency_level'] = clamped_level
        
        # Apply transparency change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.apply_transparency_settings()
        
        self.logger.debug(f"Transparency level updated to: {clamped_level}%")
    
    def update_scroll_enabled(self, enabled: bool) -> None:
        """
        Update scroll widget enabled setting and apply immediately.
        
        Args:
            enabled: Whether scroll widget is enabled
        """
        self.settings['scroll_enabled'] = enabled
        
        # Apply scroll widget change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.apply_scroll_settings()
        
        self.logger.info(f"Scroll widget enabled: {enabled}")
    
    def update_scroll_speed(self, interval: int) -> None:
        """
        Update scroll speed setting and apply immediately.
        
        Args:
            interval: Scroll interval in milliseconds (lower = faster)
        """
        # Clamp interval between 20ms and 200ms
        clamped_interval = max(20, min(200, interval))
        self.settings['scroll_speed'] = clamped_interval
        
        # Apply scroll speed change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.apply_scroll_settings()
        
        self.logger.debug(f"Scroll speed updated to: {clamped_interval}ms interval")
    
    
    
    def update_default_active(self, active: bool) -> None:
        """
        Update default active state setting.
        
        Args:
            active: Whether app should start active by default
        """
        self.settings['default_active'] = active
        self.logger.info(f"Default active state updated to: {active}")
    
    def update_visible_clicks_enabled(self, enabled: bool) -> None:
        """
        Update visible clicks enabled setting.
        
        Args:
            enabled: Whether visible click feedback is enabled
        """
        self.settings['visible_clicks_enabled'] = enabled
        self.logger.info(f"Visible clicks enabled: {enabled}")
    
    def update_contract_ui_enabled(self, enabled: bool) -> None:
        """
        Update UI contraction enabled setting and apply immediately.
        
        Args:
            enabled: Whether UI contraction is enabled
        """
        self.settings['contract_ui_enabled'] = enabled
        
        # Apply contraction change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.contraction_manager.apply_contraction_settings()
        
        self.logger.info(f"UI contraction enabled: {enabled}")
    
    def update_expansion_direction(self, direction: str) -> None:
        """
        Update UI expansion direction setting and apply immediately.
        
        Args:
            direction: Expansion direction ('auto', 'horizontal', 'vertical')
        """
        direction = normalize_expansion_direction(direction)
        self.settings['expansion_direction'] = direction
        
        # Apply expansion direction change immediately if UI manager is available
        contraction_manager = getattr(self.ui_manager, 'contraction_manager', None)
        if contraction_manager is not None:
            contraction_manager.apply_expansion_settings()
        
        self.logger.info(f"UI expansion direction updated to: {direction}")
    
    def update_auto_start_enabled(self, enabled: bool) -> tuple[bool, str]:
        """
        Update auto-start setting and apply immediately.
        
        Args:
            enabled: Whether app should start automatically on login
            
        Returns:
            Tuple of (success: bool, error_message: str). error_message is empty on success.
        """
        self.settings['auto_start_enabled'] = enabled
        
        # Apply auto-start configuration immediately
        success, error_message = self._apply_auto_start_setting(enabled)
        
        if success:
            self.logger.info(f"Auto-start enabled: {enabled}")
        
        return success, error_message

    def _apply_auto_start_setting(self, enabled: bool) -> tuple[bool, str]:
        """Enable or disable starting Dwellpy at login (see managers/autostart.py)."""
        return apply_auto_start(enabled)

    
    
        # Note: We don't auto-save here to avoid excessive disk writes
        # Window position is saved when the app closes or settings dialog closes
    
    def update_widget_appearance_delay(self, delay: float) -> None:
        """
        Update widget appearance delay setting.
        
        Args:
            delay: Time in seconds to wait before showing widgets after cursor stops
        """
        # Clamp delay between min and max values
        clamped_delay = max(WIDGET_APPEARANCE_DELAY_MIN, min(WIDGET_APPEARANCE_DELAY_MAX, delay))
        self.settings['widget_appearance_delay'] = clamped_delay
        
        # Apply widget appearance delay change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.apply_widget_appearance_settings()
        
        self.logger.debug(f"Widget appearance delay updated to: {clamped_delay} seconds")
    
    def update_widget_unlock_threshold(self, threshold: int) -> None:
        """
        Update widget unlock threshold setting.
        
        Args:
            threshold: Distance in pixels cursor must move from widget before it starts following again
        """
        # Import constants for validation
        
        # Clamp threshold between min and max values
        clamped_threshold = max(WIDGET_UNLOCK_THRESHOLD_MIN, min(WIDGET_UNLOCK_THRESHOLD_MAX, threshold))
        self.settings['widget_unlock_threshold'] = clamped_threshold
        
        # Apply immediately to UI manager if it exists
        if self.ui_manager:
            self.ui_manager.set_unlock_threshold(clamped_threshold)
        
        self.logger.info(f"Widget unlock threshold updated to: {clamped_threshold}px")
    
    def update_menu_item_size(self, size: int) -> None:
        """
        Update menu item size setting and apply immediately.
        
        Args:
            size: New menu item size in pixels
        """
        clamped_size = clamp_value(size, MENU_ITEM_SIZE_MIN, MENU_ITEM_SIZE_MAX)
        self.settings['menu_item_size'] = clamped_size
        
        # Apply size change immediately if UI manager is available
        if self.ui_manager:
            self.ui_manager.update_menu_item_size(clamped_size)
        
        self.logger.info(f"Menu item size updated to: {clamped_size}px")