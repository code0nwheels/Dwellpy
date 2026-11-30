"""Widgets tab (scroll widget and menu widget settings) for the settings dialog."""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QSlider, QCheckBox
from PyQt6.QtCore import Qt

from dwellpy.config.constants import (
    Colors, MENU_ITEM_SIZE_MIN, MENU_ITEM_SIZE_MAX, MENU_ITEM_SIZE_DEFAULT,
    WIDGET_UNLOCK_THRESHOLD_MIN, WIDGET_UNLOCK_THRESHOLD_MAX, WIDGET_UNLOCK_THRESHOLD_DEFAULT,
)
from dwellpy.ui.dialogs.settings.components.ui_components import (
    create_section_header, create_adjustment_button, get_slider_style, get_checkbox_style,
    get_small_label_style
)


class WidgetsTab:
    """Builds the combined scroll/menu widget settings tab."""

    def __init__(self, dialog):
        self.dialog = dialog

    def create_tab(self):
        """Create the widgets tab. Controls are stored on the dialog."""
        dialog = self.dialog

        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(12)
        
        # Scroll Widget Section
        scroll_header = create_section_header("Scroll Widget",
                                             "A floating scroll widget that appears near your cursor for easy scrolling")
        layout.addWidget(scroll_header)
        
        # Scroll Widget Enable
        scroll_enable_frame = QFrame()
        scroll_enable_layout = QHBoxLayout(scroll_enable_frame)
        scroll_enable_layout.setContentsMargins(0, 0, 0, 0)
        scroll_enable_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        
        dialog.scroll_check = QCheckBox("Enable scroll widget")
        dialog.scroll_check.setChecked(dialog.settings_manager.get_setting('scroll_enabled', True))
        dialog.scroll_check.setStyleSheet(get_checkbox_style())
        dialog.scroll_check.setToolTip("Show a floating scroll widget when you dwell")
        scroll_enable_layout.addWidget(dialog.scroll_check)
        layout.addWidget(scroll_enable_frame)
        
        # Scroll Speed Control (Label above, slider below)
        scroll_speed_frame = QFrame()
        scroll_speed_layout = QVBoxLayout(scroll_speed_frame)
        scroll_speed_layout.setContentsMargins(0, 0, 0, 0)
        scroll_speed_layout.setSpacing(4)
        
        # Label on top
        scroll_speed_label = QLabel("Scroll Speed:")
        scroll_speed_label.setStyleSheet(get_small_label_style())
        scroll_speed_layout.addWidget(scroll_speed_label)
        
        # Controls below in horizontal layout
        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(8)
        
        # Minus button
        scroll_speed_minus_btn = create_adjustment_button("◀")
        scroll_speed_minus_btn.setToolTip("Decrease scroll speed")
        scroll_speed_minus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_minus_scroll_speed()
        scroll_speed_minus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_minus_scroll_speed()
        controls_layout.addWidget(scroll_speed_minus_btn)
        
        # Slider
        dialog.scroll_speed_slider = QSlider(Qt.Orientation.Horizontal)
        dialog.scroll_speed_slider.setRange(1, 10)
        current_interval = dialog.settings_manager.get_setting('scroll_speed', 100)
        speed_value = 11 - (current_interval // 20)
        dialog.scroll_speed_slider.setValue(max(1, min(10, speed_value)))
        dialog.scroll_speed_slider.setStyleSheet(get_slider_style())
        controls_layout.addWidget(dialog.scroll_speed_slider)
        
        # Plus button
        scroll_speed_plus_btn = create_adjustment_button("▶")
        scroll_speed_plus_btn.setToolTip("Increase scroll speed")
        scroll_speed_plus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_plus_scroll_speed()
        scroll_speed_plus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_plus_scroll_speed()
        controls_layout.addWidget(scroll_speed_plus_btn)
        
        # Value label
        dialog.scroll_speed_label = QLabel(str(dialog.scroll_speed_slider.value()))
        dialog.scroll_speed_label.setStyleSheet(f"""
            color: {Colors.TEXT_COLOR};
            font-weight: bold;
            min-width: 25px;
            background: rgba(0, 120, 215, 0.1);
            border: 1px solid rgba(0, 120, 215, 0.3);
            border-radius: 3px;
            padding: 2px 4px;
        """)
        dialog.scroll_speed_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls_layout.addWidget(dialog.scroll_speed_label)
        
        scroll_speed_layout.addLayout(controls_layout)
        layout.addWidget(scroll_speed_frame)
        
        # Widget Appearance & Behavior Section (shared between both widgets)
        appearance_header = create_section_header("Widget Appearance & Behavior",
                                                "Control when and how widgets appear (applies to both scroll and menu widgets)")
        layout.addWidget(appearance_header)
        
        # Widget Appearance Delay Control (Label above, slider below)
        widget_delay_frame = QFrame()
        widget_delay_layout = QVBoxLayout(widget_delay_frame)
        widget_delay_layout.setContentsMargins(0, 0, 0, 0)
        widget_delay_layout.setSpacing(4)
        
        # Label on top
        widget_delay_label = QLabel("Widget Appearance Delay:")
        widget_delay_label.setStyleSheet(get_small_label_style())
        widget_delay_layout.addWidget(widget_delay_label)
        
        # Controls below in horizontal layout
        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(8)
        
        # Minus button
        widget_delay_minus_btn = create_adjustment_button("◀")
        widget_delay_minus_btn.setToolTip("Decrease appearance delay")
        widget_delay_minus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_minus_widget_delay()
        widget_delay_minus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_minus_widget_delay()
        controls_layout.addWidget(widget_delay_minus_btn)
        
        # Slider
        dialog.widget_delay_slider = QSlider(Qt.Orientation.Horizontal)
        dialog.widget_delay_slider.setRange(1, 10)
        current_delay = dialog.settings_manager.get_setting('widget_appearance_delay', 0.2)
        slider_value = int(current_delay * 10)
        dialog.widget_delay_slider.setValue(max(1, min(10, slider_value)))
        dialog.widget_delay_slider.setStyleSheet(get_slider_style())
        controls_layout.addWidget(dialog.widget_delay_slider)
        
        # Plus button
        widget_delay_plus_btn = create_adjustment_button("▶")
        widget_delay_plus_btn.setToolTip("Increase appearance delay")
        widget_delay_plus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_plus_widget_delay()
        widget_delay_plus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_plus_widget_delay()
        controls_layout.addWidget(widget_delay_plus_btn)
        
        # Value label - Fix: divide by 10 to get correct seconds
        delay_seconds = dialog.widget_delay_slider.value() / 10.0
        dialog.widget_delay_label = QLabel(f"{delay_seconds:.1f}s")
        dialog.widget_delay_label.setStyleSheet(f"""
            color: {Colors.TEXT_COLOR};
            font-weight: bold;
            min-width: 35px;
            background: rgba(0, 120, 215, 0.1);
            border: 1px solid rgba(0, 120, 215, 0.3);
            border-radius: 3px;
            padding: 2px 4px;
        """)
        dialog.widget_delay_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls_layout.addWidget(dialog.widget_delay_label)
        
        widget_delay_layout.addLayout(controls_layout)
        layout.addWidget(widget_delay_frame)
        
        # Widget Unlock Threshold Control (Label above, slider below)
        unlock_threshold_frame = QFrame()
        unlock_threshold_layout = QVBoxLayout(unlock_threshold_frame)
        unlock_threshold_layout.setContentsMargins(0, 0, 0, 0)
        unlock_threshold_layout.setSpacing(4)
        
        # Label on top
        unlock_threshold_label = QLabel("Widget Unlock Threshold:")
        unlock_threshold_label.setStyleSheet(get_small_label_style())
        unlock_threshold_layout.addWidget(unlock_threshold_label)
        
        # Controls below in horizontal layout
        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(8)
        
        # Minus button
        unlock_threshold_minus_btn = create_adjustment_button("◀")
        unlock_threshold_minus_btn.setToolTip("Decrease unlock threshold")
        unlock_threshold_minus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_minus_unlock_threshold()
        unlock_threshold_minus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_minus_unlock_threshold()
        controls_layout.addWidget(unlock_threshold_minus_btn)
        
        # Slider
        dialog.unlock_threshold_slider = QSlider(Qt.Orientation.Horizontal)
        dialog.unlock_threshold_slider.setRange(WIDGET_UNLOCK_THRESHOLD_MIN, WIDGET_UNLOCK_THRESHOLD_MAX)
        default_value = WIDGET_UNLOCK_THRESHOLD_DEFAULT
        
        dialog.unlock_threshold_slider.setValue(dialog.settings_manager.get_setting('widget_unlock_threshold', default_value))
        dialog.unlock_threshold_slider.setStyleSheet(get_slider_style())
        controls_layout.addWidget(dialog.unlock_threshold_slider)
        
        # Plus button
        unlock_threshold_plus_btn = create_adjustment_button("▶")
        unlock_threshold_plus_btn.setToolTip("Increase unlock threshold")
        unlock_threshold_plus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_plus_unlock_threshold()
        unlock_threshold_plus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_plus_unlock_threshold()
        controls_layout.addWidget(unlock_threshold_plus_btn)
        
        # Value label
        dialog.unlock_threshold_label = QLabel(f"{dialog.settings_manager.get_setting('widget_unlock_threshold', default_value)}px")
        dialog.unlock_threshold_label.setStyleSheet(f"""
            color: {Colors.TEXT_COLOR};
            font-weight: bold;
            min-width: 35px;
            background: rgba(0, 120, 215, 0.1);
            border: 1px solid rgba(0, 120, 215, 0.3);
            border-radius: 3px;
            padding: 2px 4px;
        """)
        dialog.unlock_threshold_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls_layout.addWidget(dialog.unlock_threshold_label)
        
        unlock_threshold_layout.addLayout(controls_layout)
        layout.addWidget(unlock_threshold_frame)
        
        # Menu Widget Section
        menu_header = create_section_header("Menu Widget",
                                           "Customize the appearance of the menu widget")
        layout.addWidget(menu_header)
        
        # Menu Widget Enable
        menu_enable_frame = QFrame()
        menu_enable_layout = QHBoxLayout(menu_enable_frame)
        menu_enable_layout.setContentsMargins(0, 0, 0, 0)
        menu_enable_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        
        dialog.menu_check = QCheckBox("Enable menu widget")
        dialog.menu_check.setChecked(dialog.settings_manager.get_setting('menu_enabled', True))
        dialog.menu_check.setStyleSheet(get_checkbox_style())
        dialog.menu_check.setToolTip("Show a circular menu widget when you dwell")
        menu_enable_layout.addWidget(dialog.menu_check)
        layout.addWidget(menu_enable_frame)
        
        # Icon Size Control (Label above, slider below)
        icon_size_frame = QFrame()
        icon_size_layout = QVBoxLayout(icon_size_frame)
        icon_size_layout.setContentsMargins(0, 0, 0, 0)
        icon_size_layout.setSpacing(4)
        
        # Label on top
        icon_size_label = QLabel("Icon Size:")
        icon_size_label.setStyleSheet(get_small_label_style())
        icon_size_layout.addWidget(icon_size_label)
        
        # Controls below in horizontal layout
        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(8)
        
        # Minus button
        icon_size_minus_btn = create_adjustment_button("◀")
        icon_size_minus_btn.setToolTip("Decrease icon size")
        icon_size_minus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_minus_menu_size()
        icon_size_minus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_minus_menu_size()
        controls_layout.addWidget(icon_size_minus_btn)
        
        # Slider
        dialog.menu_size_slider = QSlider(Qt.Orientation.Horizontal)
        dialog.menu_size_slider.setRange(MENU_ITEM_SIZE_MIN, MENU_ITEM_SIZE_MAX)
        
        dialog.menu_size_slider.setValue(dialog.settings_manager.get_setting('menu_item_size', MENU_ITEM_SIZE_DEFAULT))
        dialog.menu_size_slider.setStyleSheet(get_slider_style())
        controls_layout.addWidget(dialog.menu_size_slider)
        
        # Plus button
        icon_size_plus_btn = create_adjustment_button("▶")
        icon_size_plus_btn.setToolTip("Increase icon size")
        icon_size_plus_btn.enterEvent = lambda e: dialog.event_handlers.on_enter_plus_menu_size()
        icon_size_plus_btn.leaveEvent = lambda e: dialog.event_handlers.on_leave_plus_menu_size()
        controls_layout.addWidget(icon_size_plus_btn)
        
        # Value label
        dialog.menu_size_label = QLabel(str(dialog.settings_manager.get_setting('menu_item_size', MENU_ITEM_SIZE_DEFAULT)))
        dialog.menu_size_label.setStyleSheet(f"""
            color: {Colors.TEXT_COLOR};
            font-weight: bold;
            min-width: 35px;
            background: rgba(0, 120, 215, 0.1);
            border: 1px solid rgba(0, 120, 215, 0.3);
            border-radius: 3px;
            padding: 2px 4px;
        """)
        dialog.menu_size_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls_layout.addWidget(dialog.menu_size_label)
        
        icon_size_layout.addLayout(controls_layout)
        layout.addWidget(icon_size_frame)
        
        # Add stretch to push content to the top
        layout.addStretch()
        
        return tab
