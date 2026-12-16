"""Positioning and show/hide logic for the floating scroll and menu widgets."""

import sys
import time

from ...config.constants import MENU_OFF_MIN_DWELL
from ...utils.coordinate_manager import get_cursor_position


class WidgetCoordinationMixin:
    """
    The part of the UI manager that keeps the floating widgets in the right
    place: following the cursor, stacking when space is tight, hiding while
    the cursor moves, and releasing widgets that get stuck locked.

    Mixed into ``DwellClickerUI``; it relies on that class for the widgets
    (``scroll_widget``, ``menu_widget``), ``settings_manager``,
    ``cursor_movement_detector`` and the hover state attributes.
    """

    def update_scroll_widget_position(self, cursor_pos):
        """Update scroll widget position to follow cursor and track hover state."""
        # Only update if scroll widget is enabled
        if not self.settings_manager.get_setting('scroll_enabled', True):
            return
        
        # Continue with position updates only if widgets should be visible
        if self.is_active and not self.widgets_hidden_for_movement:
            menu_enabled = self.settings_manager.get_setting('menu_enabled', True)
            
            if menu_enabled:
                self._update_coordinated_widget_positions(cursor_pos)
            else:
                menu_expanded = hasattr(self.menu_widget, 'is_expanded') and self.menu_widget.is_expanded
                scroll_activated = self.scroll_hover is not None
                
                if menu_expanded and not scroll_activated:
                    if self.scroll_widget.isVisible():
                        self.scroll_widget.hide()
                else:
                    if not self.scroll_widget.isVisible():
                        self.scroll_widget.show()
                        self.scroll_widget.setWindowOpacity(self.scroll_widget.base_opacity)
                        if sys.platform != "darwin":
                            self.scroll_widget.raise_()
                    self.scroll_widget.update_position(cursor_pos)
            
            # Check for hover on scroll widget and update the state
            new_hover = self.scroll_widget.check_hover(cursor_pos)
            if new_hover != self.scroll_hover:
                if self.scroll_widget.is_scrolling:
                    self.scroll_widget.stop_scrolling()
                self.scroll_hover = new_hover

    def update_menu_widget_position(self, cursor_pos):
        """Update menu widget position to follow cursor and track hover state."""
        # Only update if menu widget is enabled
        if not self.settings_manager.get_setting('menu_enabled', True):
            return
        
        # Only continue if widgets are not hidden for movement
        if self.is_active and not self.widgets_hidden_for_movement:
            scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
            
            if not scroll_enabled:
                # Normal positioning if scroll is disabled, with a 20px offset
                self.menu_widget.update_position(cursor_pos, y_offset=20)
            
            # Check for hover on menu widget and update state
            previous_hover = self.menu_hover
            self.menu_hover = self.menu_widget.check_hover(cursor_pos)
            if (self.menu_hover != previous_hover
                    and self.menu_hover not in (None, 'hamburger', 'expanded')):
                # The dwell tolerates slow movement, so it may have been running
                # since before the menu opened. Only time spent on this item counts.
                self.dwell_detector.restart(
                    hold=MENU_OFF_MIN_DWELL if self.menu_hover == 'OFF' else 0.0)
            elif previous_hover == 'OFF' and self.menu_hover != 'OFF':
                self.dwell_detector.restart()  # drop OFF's longer hold

    def _update_coordinated_widget_positions(self, cursor_pos):
        """Update both widgets with coordinated positioning and off-screen stacking detection."""
        import math
        from PyQt6.QtCore import QPoint, QSize
        
        # Get DPI-aware cursor position from coordinate manager
        try:
            qt_cursor_pos = get_cursor_position()
            cursor_x, cursor_y = qt_cursor_pos.x(), qt_cursor_pos.y()
        except Exception:
            # Fallback to provided cursor_pos if coordinate manager fails
            if hasattr(cursor_pos, '__iter__'):
                cursor_x, cursor_y = cursor_pos
            else:
                cursor_x, cursor_y = cursor_pos.x(), cursor_pos.y()
        
        # Initialize coordinated lock state if not exists
        if not hasattr(self, '_coordinated_locked'):
            self._coordinated_locked = False
        
        # Check if menu widget is expanded and scroll widget should be hidden
        menu_expanded = hasattr(self.menu_widget, 'is_expanded') and self.menu_widget.is_expanded
        scroll_activated = self.scroll_hover is not None
        
        # Hide scroll widget if menu is expanded and scroll is not activated
        if menu_expanded and not scroll_activated:
            if self.scroll_widget.isVisible():
                self.scroll_widget.hide()
            # When menu is expanded, don't reposition it but still track cursor for hover detection
            # This allows the widget to stay in place while maintaining hover functionality
            self.menu_widget.update_position(cursor_pos, coordinated_mode=True)
            return
        
        # Show scroll widget if it should be visible (menu not expanded or scroll is activated)
        scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
        if scroll_enabled and self.is_active and not self.widgets_hidden_for_movement:
            if not self.scroll_widget.isVisible():
                self.scroll_widget.show()
                self.scroll_widget.setWindowOpacity(self.scroll_widget.base_opacity)
                # Only raise on non-macOS platforms to prevent focus stealing
                if sys.platform != "darwin":
                    self.scroll_widget.raise_()
        
        # Check if widgets should be locked based on cursor proximity
        # Only check if widgets are visible and have been positioned
        if self.scroll_widget.isVisible() and self.menu_widget.isVisible():
            # Get current positions of both widgets
            scroll_center = self.scroll_widget.rect().center()
            scroll_global_center = self.scroll_widget.mapToGlobal(scroll_center)
            menu_center = self.menu_widget.rect().center()
            menu_global_center = self.menu_widget.mapToGlobal(menu_center)
            
            # Calculate distances to cursor
            scroll_distance = math.sqrt((cursor_x - scroll_global_center.x()) ** 2 + (cursor_y - scroll_global_center.y()) ** 2)
            menu_distance = math.sqrt((cursor_x - menu_global_center.x()) ** 2 + (cursor_y - menu_global_center.y()) ** 2)
            
            # Use lock thresholds similar to individual widgets
            lock_threshold = 120
            unlock_threshold = self.settings_manager.get_setting('widget_unlock_threshold', 150)
            
            # Check if either widget is close enough to lock both
            should_lock = (scroll_distance < lock_threshold or menu_distance < lock_threshold)
            should_unlock = (scroll_distance > unlock_threshold and menu_distance > unlock_threshold)
            
            # Update lock state
            if not self._coordinated_locked and should_lock:
                self._coordinated_locked = True
                # Update widget visual states to show they're locked
                self.scroll_widget.is_locked = True
                self.menu_widget.is_locked = True
                self.scroll_widget.update()
                self.menu_widget.update()
                return  # Don't move when locking
            elif self._coordinated_locked and should_unlock:
                self._coordinated_locked = False
                # Update widget visual states
                self.scroll_widget.is_locked = False
                self.menu_widget.is_locked = False
                self.scroll_widget.update()
                self.menu_widget.update()
                # Continue to update positions after unlocking
            elif self._coordinated_locked:
                return  # Stay locked in place
        
        # Calculate initial side-by-side positioning
        widget_distance = 80  # Distance from cursor to each widget
        
        # Initial positions - place menu widget below cursor for accessibility
        scroll_widget_x = int(cursor_x + widget_distance - self.scroll_widget.width() // 2)
        scroll_widget_y = int(cursor_y - self.scroll_widget.height() // 2)
        
        # Place menu widget below cursor for easy access (hamburger appears beneath cursor)
        menu_widget_x = int(cursor_x - self.menu_widget.width() // 2)
        menu_widget_y = int(cursor_y + 20)  # 20 pixels below cursor
        
        # Check for off-screen positioning and implement intelligent positioning
        scroll_pos = QPoint(scroll_widget_x, scroll_widget_y)
        menu_pos = QPoint(menu_widget_x, menu_widget_y)
        
        scroll_size = QSize(self.scroll_widget.width(), self.scroll_widget.height())
        menu_size = QSize(self.menu_widget.width(), self.menu_widget.height())
        
        # Detect off-screen positioning
        scroll_off_screen = self.scroll_widget._detect_off_screen_position(scroll_pos, scroll_size)
        menu_off_screen = self.menu_widget._detect_off_screen_position(menu_pos, menu_size)
        
        # Check specifically for horizontal off-screen issues
        scroll_horizontal_issue = scroll_off_screen['off_screen'] and (scroll_off_screen['off_left'] or scroll_off_screen['off_right'])
        menu_horizontal_issue = menu_off_screen['off_screen'] and (menu_off_screen['off_left'] or menu_off_screen['off_right'])
        
        # Implement intelligent positioning preferences
        if scroll_horizontal_issue and menu_horizontal_issue:
            # Both widgets would go off-screen horizontally - use full stacking mode
            stack_distance = 25  # Distance from cursor to widgets
            
            # Get screen geometry to check available space
            screen_geometry = self.scroll_widget._get_screen_geometry()
            if screen_geometry:
                # Calculate available space above and below cursor
                space_above = cursor_y - screen_geometry.top()
                space_below = screen_geometry.bottom() - cursor_y
                # Calculate total space needed for stacked widgets
                total_stack_height = (self.scroll_widget.height() + self.menu_widget.height() + 
                                    stack_distance * 2)  # stack_distance on each side of cursor
                
                # Determine stacking arrangement based on available space
                if space_above >= total_stack_height // 2 and space_below >= total_stack_height // 2:
                    # Enough space on both sides - use preferred arrangement (scroll on top)
                    scroll_widget_x = int(cursor_x - self.scroll_widget.width() // 2)
                    scroll_widget_y = int(cursor_y - stack_distance - self.scroll_widget.height())
                    
                    menu_widget_x = int(cursor_x - self.menu_widget.width() // 2)
                    menu_widget_y = int(cursor_y + stack_distance)
                    
                elif space_below > space_above:
                    # More space below - stack both widgets below cursor (scroll still on top)
                    scroll_widget_x = int(cursor_x - self.scroll_widget.width() // 2)
                    scroll_widget_y = int(cursor_y + stack_distance)
                    
                    menu_widget_x = int(cursor_x - self.menu_widget.width() // 2)
                    menu_widget_y = int(cursor_y + stack_distance + self.scroll_widget.height() + 5)
                    
                else:
                    # More space above - stack both widgets above cursor (scroll still on top)
                    menu_widget_x = int(cursor_x - self.menu_widget.width() // 2)
                    menu_widget_y = int(cursor_y - stack_distance - self.menu_widget.height())
                    
                    scroll_widget_x = int(cursor_x - self.scroll_widget.width() // 2)
                    scroll_widget_y = int(cursor_y - stack_distance - self.menu_widget.height() - 
                                        self.scroll_widget.height() - 5)
            else:
                # Fallback to default positioning if screen geometry unavailable
                scroll_widget_x = int(cursor_x - self.scroll_widget.width() // 2)
                scroll_widget_y = int(cursor_y - stack_distance - self.scroll_widget.height())
                
                menu_widget_x = int(cursor_x - self.menu_widget.width() // 2)
                menu_widget_y = int(cursor_y + stack_distance)
        elif scroll_horizontal_issue or menu_horizontal_issue:
            # Only one widget would go off-screen horizontally - selective vertical offset
            vertical_offset = 40  # Distance to offset the problematic widget vertically
            
            if scroll_horizontal_issue:
                # Scroll widget goes off-screen horizontally - bump it down while keeping menu in normal position
                scroll_widget_x = int(cursor_x - self.scroll_widget.width() // 2)  # Center horizontally
                scroll_widget_y = int(cursor_y + vertical_offset)  # Offset down from cursor
                
                # Keep menu widget in normal side position
                menu_widget_x = int(cursor_x - widget_distance - self.menu_widget.width() // 2)
                menu_widget_y = int(cursor_y - self.menu_widget.height() // 2)
            else:  # menu_horizontal_issue
                # Menu widget goes off-screen horizontally - bump it down while keeping scroll in normal position
                menu_widget_x = int(cursor_x - self.menu_widget.width() // 2)  # Center horizontally
                menu_widget_y = int(cursor_y + vertical_offset)  # Offset down from cursor
                  # Keep scroll widget in normal side position
                scroll_widget_x = int(cursor_x + widget_distance - self.scroll_widget.width() // 2)
                scroll_widget_y = int(cursor_y - self.scroll_widget.height() // 2)
                
        else:
            # No horizontal off-screen issues - use normal side-by-side positioning
            # Keep the original calculated positions (they will be adjusted for screen bounds later)
            pass
        
        # Apply final position adjustments to ensure both widgets stay on screen
        scroll_pos = QPoint(scroll_widget_x, scroll_widget_y)
        menu_pos = QPoint(menu_widget_x, menu_widget_y)
        
        # For selective vertical offset cases, only adjust the widget that's NOT vertically offset
        if (scroll_horizontal_issue and not menu_horizontal_issue) or (menu_horizontal_issue and not scroll_horizontal_issue):
            # One widget was selectively offset - only adjust positions minimally to stay in bounds
            if scroll_horizontal_issue and not menu_horizontal_issue:
                # Scroll was offset vertically, only adjust menu horizontally if needed
                menu_pos = self.menu_widget._adjust_position_for_screen_bounds(menu_pos, menu_size)
                # For scroll widget, just ensure it stays within vertical bounds
                screen_geometry = self.scroll_widget._get_screen_geometry()
                if screen_geometry:
                    if scroll_pos.y() < screen_geometry.top():
                        scroll_pos.setY(screen_geometry.top())
                    elif scroll_pos.y() + scroll_size.height() > screen_geometry.bottom():
                        scroll_pos.setY(screen_geometry.bottom() - scroll_size.height())
            else:
                # Menu was offset vertically, only adjust scroll horizontally if needed  
                scroll_pos = self.scroll_widget._adjust_position_for_screen_bounds(scroll_pos, scroll_size)
                # For menu widget, just ensure it stays within vertical bounds
                screen_geometry = self.menu_widget._get_screen_geometry()
                if screen_geometry:
                    if menu_pos.y() < screen_geometry.top():
                        menu_pos.setY(screen_geometry.top())
                    elif menu_pos.y() + menu_size.height() > screen_geometry.bottom():
                        menu_pos.setY(screen_geometry.bottom() - menu_size.height())
        else:
            # Normal adjustment for both widgets (full stacking mode or normal side-by-side)
            scroll_pos = self.scroll_widget._adjust_position_for_screen_bounds(scroll_pos, scroll_size)
            menu_pos = self.menu_widget._adjust_position_for_screen_bounds(menu_pos, menu_size)
        
        scroll_widget_x, scroll_widget_y = scroll_pos.x(), scroll_pos.y()
        menu_widget_x, menu_widget_y = menu_pos.x(), menu_pos.y()
          # Update scroll widget position with coordinated mode
        self.scroll_widget.update_position(cursor_pos, coordinated_mode=True)
        self.scroll_widget.move(scroll_widget_x, scroll_widget_y)
        
        # Ensure scroll widget appears on top when stacking - but avoid focus stealing on macOS
        if sys.platform != "darwin":
            self.scroll_widget.raise_()
        
        # Update menu widget with coordinated position
        self.menu_widget.update_position(cursor_pos, coordinated_mode=True)
        self.menu_widget.set_coordinated_position((menu_widget_x, menu_widget_y))

    def update_movement_detection(self, cursor_pos):
        """Update movement detection and control widget visibility."""
        self._update_expansion_guard(cursor_pos)

        # Update movement detector and get current movement state
        movement_state = self.cursor_movement_detector.update_position(cursor_pos)
        
        # Check if cursor is near any widget (override hiding if close to widgets)
        cursor_near_widget = self._is_cursor_near_widgets(cursor_pos)
        
        # Handle widget visibility based on movement state and proximity
        should_hide = self.cursor_movement_detector.should_hide_widgets(movement_state) and not cursor_near_widget
        should_show = self.cursor_movement_detector.should_show_widgets(movement_state) or cursor_near_widget
        
        # Only hide/show if active
        if self.is_active:
            if should_hide and not self.widgets_hidden_for_movement:
                # Hide both widgets when movement detected and not near widgets
                self._hide_widgets_for_movement()
            elif should_show and self.widgets_hidden_for_movement:
                # Show both widgets when dwelling detected or near widgets
                self._show_widgets_for_movement()

    def _hide_widgets_for_movement(self):
        """Hide widgets when cursor movement is detected."""
        if not self.widgets_hidden_for_movement:
            self.widgets_hidden_for_movement = True
            
            # Completely hide widgets when moving for cleaner experience
            if self.scroll_widget.isVisible():
                self.scroll_widget.hide()
            if self.menu_widget.isVisible():
                self.menu_widget.hide()
                
            # Reset any active hover states
            if self.menu_hover == 'OFF':
                self.dwell_detector.restart()  # drop OFF's longer hold
            self.scroll_hover = None
            self.scroll_dwell_start_time = None
            self.scroll_dwell_triggered = False
            self.menu_hover = None
            self.menu_dwell_start_time = None
            self.menu_dwell_triggered = False
            
            # Stop any active scrolling
            if self.scroll_widget.is_scrolling:
                self.scroll_widget.stop_scrolling()
                
            # Clear hover states in widgets
            if hasattr(self.scroll_widget, '_set_hover'):
                self.scroll_widget._set_hover(None)
            if hasattr(self.menu_widget, '_set_hover'):
                self.menu_widget._set_hover(None)
            if hasattr(self.menu_widget, '_set_expanded'):
                self.menu_widget._set_expanded(False)

    def _show_widgets_for_movement(self):
        """Show widgets when cursor dwelling is detected."""
        if self.widgets_hidden_for_movement:
            self.widgets_hidden_for_movement = False
            # Show widgets and restore their normal state
            scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
            menu_enabled = self.settings_manager.get_setting('menu_enabled', True)
            
            if scroll_enabled and self.is_active:
                self.scroll_widget.show()
                self.scroll_widget.setWindowOpacity(self.scroll_widget.base_opacity)
                # Only raise on non-macOS platforms to prevent focus stealing
                if sys.platform != "darwin":
                    self.scroll_widget.raise_()
            
            if menu_enabled and self.is_active:
                self.menu_widget.show()
                self.menu_widget.setWindowOpacity(self.menu_widget.base_opacity)
                # Only raise on non-macOS platforms to prevent focus stealing
                if sys.platform != "darwin":
                    self.menu_widget.raise_()

    def _is_cursor_near_widgets(self, cursor_pos):
        """
        Check if the cursor is near any of the main UI, scroll, or menu widgets.
        This helps prevent widgets from immediately hiding if the user slightly
        overshoots the target.
        """
        
        # If there's no movement history, we can't determine direction
        if not self.cursor_movement_detector.movement_velocity_history:
            return False
            
        # Convert cursor position
        if hasattr(cursor_pos, '__iter__'):
            cursor_x, cursor_y = cursor_pos
        else:
            cursor_x, cursor_y = cursor_pos.x(), cursor_pos.y()
        
        # Only check proximity to widgets that are currently visible
        # Don't use predicted positions - that creates the always-near problem
        
        # Check scroll widget if enabled and currently visible
        scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
        if scroll_enabled and self.scroll_widget.isVisible() and not self.widgets_hidden_for_movement:
            # First check if cursor is actually hovering over the scroll widget UI
            scroll_hover = self.scroll_widget.check_hover(cursor_pos)
            if scroll_hover is not None:
                return True  # Definitely keep visible if hovering over UI
            
            # Otherwise check proximity and movement direction
            scroll_rect = self.scroll_widget.geometry()
            scroll_center_x = scroll_rect.x() + scroll_rect.width() // 2
            scroll_center_y = scroll_rect.y() + scroll_rect.height() // 2
            
            # Use a larger proximity threshold for staying visible (more forgiving)
            stay_visible_threshold = 140  # pixels - increased for easier interaction
            scroll_distance = ((cursor_x - scroll_center_x) ** 2 + 
                             (cursor_y - scroll_center_y) ** 2) ** 0.5
            
            # Be more forgiving with movement detection - only hide if clearly moving away
            if scroll_distance <= stay_visible_threshold:
                if not self._is_cursor_clearly_moving_away_from_point(cursor_pos, (scroll_center_x, scroll_center_y)):
                    return True
        
        # Check menu widget if enabled and currently visible
        menu_enabled = self.settings_manager.get_setting('menu_enabled', True)
        if menu_enabled and self.menu_widget.isVisible() and not self.widgets_hidden_for_movement:
            # First check if cursor is actually hovering over the menu widget UI
            menu_hover = self.menu_widget.check_hover(cursor_pos)
            if menu_hover is not None:
                return True  # Definitely keep visible if hovering over UI
            
            # Otherwise check proximity and movement direction
            menu_rect = self.menu_widget.geometry()
            menu_center_x = menu_rect.x() + menu_rect.width() // 2
            menu_center_y = menu_rect.y() + menu_rect.height() // 2
            
            stay_visible_threshold = 140  # pixels - increased for easier interaction
            menu_distance = ((cursor_x - menu_center_x) ** 2 + 
                           (cursor_y - menu_center_y) ** 2) ** 0.5
            
            # Be more forgiving with movement detection - only hide if clearly moving away
            if menu_distance <= stay_visible_threshold:
                if not self._is_cursor_clearly_moving_away_from_point(cursor_pos, (menu_center_x, menu_center_y)):
                    return True
        
        return False

    def _is_cursor_clearly_moving_away_from_point(self, current_pos, target_point):
        """
        Check if the cursor is moving decisively away from a target point.
        This helps prevent widgets from immediately hiding if the user slightly
        overshoots the target.
        """
        
        # If there's no movement history, we can't determine direction
        if not self.cursor_movement_detector.movement_velocity_history:
            return False 
            
        # Convert positions
        if hasattr(current_pos, '__iter__'):
            curr_x, curr_y = current_pos
        else:
            curr_x, curr_y = current_pos.x(), current_pos.y()
            
        last_x, last_y = self.cursor_movement_detector.last_position
        target_x, target_y = target_point
        
        # Calculate distances
        last_distance = ((last_x - target_x) ** 2 + (last_y - target_y) ** 2) ** 0.5
        current_distance = ((curr_x - target_x) ** 2 + (curr_y - target_y) ** 2) ** 0.5
        
        # Only consider it "clearly moving away" if distance increased significantly
        # This is more forgiving for small movements during interaction
        movement_threshold = 8  # pixels - increased threshold for more forgiveness
        return current_distance > last_distance + movement_threshold

    def _check_for_stuck_widgets(self):
        """Periodically check if widgets are stuck and fix them."""
        if not self.is_active:
            return
        
        current_time = time.monotonic()
        
        # Check menu widget for stuck state
        menu_enabled = self.settings_manager.get_setting('menu_enabled', True)
        if menu_enabled and self.menu_widget.isVisible():
            # Check if menu widget has been locked too long
            if (hasattr(self.menu_widget, 'is_locked') and 
                self.menu_widget.is_locked and 
                hasattr(self.menu_widget, 'last_lock_time') and
                self.menu_widget.last_lock_time > 0):
                
                lock_duration = current_time - self.menu_widget.last_lock_time
                if lock_duration > 10.0:  # If locked for more than 10 seconds, force unlock
                    self.menu_widget.force_unlock()
        
        # Check scroll widget for stuck state
        scroll_enabled = self.settings_manager.get_setting('scroll_enabled', True)
        if scroll_enabled and self.scroll_widget.isVisible():
            # Check if scroll widget has been locked too long
            if (hasattr(self.scroll_widget, 'is_locked') and 
                self.scroll_widget.is_locked and 
                hasattr(self.scroll_widget, 'last_lock_time') and
                self.scroll_widget.last_lock_time > 0):
                
                lock_duration = current_time - self.scroll_widget.last_lock_time
                if lock_duration > 10.0:  # If locked for more than 10 seconds, force unlock
                    # Add a force_unlock method to scroll widget if it doesn't exist
                    if hasattr(self.scroll_widget, 'force_unlock'):
                        self.scroll_widget.force_unlock()
                    else:
                        # Fallback: manually unlock
                        self.scroll_widget.is_locked = False
                        self.scroll_widget.last_lock_time = 0
