"""OLED tab for the settings dialog: theme and burn-in protection."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel,
                             QRadioButton, QSlider, QVBoxLayout, QWidget)

from dwellpy.config.constants import (
    BURNIN_DIM_AFTER_MAX, BURNIN_DIM_AFTER_MIN, BURNIN_DIM_OPACITY_MAX, BURNIN_DIM_OPACITY_MIN,
    BURNIN_ORBIT_PX_MAX, BURNIN_ORBIT_PX_MIN, BURNIN_ORBIT_SECS_MAX, BURNIN_ORBIT_SECS_MIN,
    Colors, DEFAULT_SETTINGS,
)
from dwellpy.ui.dialogs.settings.components.ui_components import (
    create_adjustment_button, create_section_header, get_checkbox_style, get_radio_style,
    get_slider_style, get_small_label_style,
)

THEME_CHOICES = [
    ('dark', "Dark", "The classic grey toolbar"),
    ('oled', "OLED (true black)",
     "Black background, thin dim outlines and dimmed icons: nothing bright or filled"),
]


class OledTab:
    """Theme selection and OLED burn-in protection settings."""

    def __init__(self, dialog):
        self.dialog = dialog
        self.settings_manager = dialog.settings_manager
        self.event_handlers = dialog.event_handlers

    def create_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(8)

        layout.addWidget(create_section_header("Theme", "Colours of the toolbar and floating widgets"))
        self._create_theme_choice(layout)

        layout.addWidget(create_section_header(
            "OLED burn-in protection",
            "Keeps the toolbar from wearing the same pixels all day"))

        get = self.settings_manager.get_setting
        self.dialog.burnin_orbit_check = self._checkbox(
            layout, "Pixel orbit", 'burnin_orbit_enabled',
            "Shifts the toolbar a few pixels now and then. Never while the pointer is over it.")
        self._slider_row(layout, "Orbit distance", 'burnin_orbit_px',
                         BURNIN_ORBIT_PX_MIN, BURNIN_ORBIT_PX_MAX, 1, "{} px")
        self._slider_row(layout, "Orbit step every", 'burnin_orbit_secs',
                         BURNIN_ORBIT_SECS_MIN, BURNIN_ORBIT_SECS_MAX, 10, "{} s")

        self.dialog.burnin_dim_check = self._checkbox(
            layout, "Dim when the pointer is elsewhere", 'burnin_dim_enabled',
            "Fades the toolbar after the pointer has been away; it comes back as soon as the pointer enters.")
        self._slider_row(layout, "Dim after", 'burnin_dim_after_secs',
                         BURNIN_DIM_AFTER_MIN, BURNIN_DIM_AFTER_MAX, 5, "{} s")
        self._slider_row(layout, "Dimmed opacity", 'burnin_dim_opacity',
                         BURNIN_DIM_OPACITY_MIN, BURNIN_DIM_OPACITY_MAX, 1, "{} %")

        self.dialog.burnin_drift_check = self._checkbox(
            layout, "Slowly drift outline colour and brightness", 'burnin_drift_enabled',
            "Over several minutes. Red, green and blue keep their meaning; only their brightness drifts.")

        self._sync_enabled(get('burnin_orbit_enabled', False), get('burnin_dim_enabled', False))
        layout.addStretch(1)
        return tab

    # ----- theme -----

    def _create_theme_choice(self, layout):
        frame = QFrame()
        row = QHBoxLayout(frame)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(20)
        row.setAlignment(Qt.AlignmentFlag.AlignLeft)

        group = QButtonGroup(frame)
        current = self.settings_manager.get_setting('theme', DEFAULT_SETTINGS['theme'])
        self.dialog.theme_radios = {}
        for key, label, tip in THEME_CHOICES:
            radio = QRadioButton(label)
            radio.setStyleSheet(get_radio_style())
            radio.setToolTip(tip)
            radio.setChecked(key == current)
            radio.toggled.connect(lambda checked, k=key: checked and self.settings_manager.set_setting('theme', k))
            group.addButton(radio)
            row.addWidget(radio)
            self.dialog.theme_radios[key] = radio
        self._theme_group = group
        layout.addWidget(frame)

    # ----- controls -----

    def _checkbox(self, layout, text, key, tip):
        frame = QFrame()
        row = QHBoxLayout(frame)
        row.setContentsMargins(0, 0, 0, 0)
        row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        check = QCheckBox(text)
        check.setChecked(bool(self.settings_manager.get_setting(key, DEFAULT_SETTINGS[key])))
        check.setStyleSheet(get_checkbox_style())
        check.setToolTip(tip)
        check.toggled.connect(lambda state, k=key: self._on_toggle(k, state))
        row.addWidget(check)
        layout.addWidget(frame)
        return check

    def _on_toggle(self, key, state):
        self.settings_manager.set_setting(key, bool(state))
        self._sync_enabled(self.dialog.burnin_orbit_check.isChecked(),
                           self.dialog.burnin_dim_check.isChecked())

    def _slider_row(self, layout, text, key, low, high, step, fmt):
        """Label, then ◀ slider ▶ value. The arrows repeat while hovered, for dwell use.

        The slider counts in `step` units, so a hovered arrow moves a useful amount.
        """
        frame = QFrame()
        column = QVBoxLayout(frame)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        label = QLabel(text + ":")
        label.setStyleSheet(get_small_label_style())
        column.addWidget(label)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(8)
        action = key  # event_handlers finds the slider as dialog.<action>_slider

        minus = create_adjustment_button("◀")
        minus.setToolTip(f"Decrease {text.lower()}")
        minus.setAccessibleName(f"Decrease {text}")
        minus.enterEvent = lambda e: self.event_handlers.set_hover_action(action, "minus")
        minus.leaveEvent = lambda e: self.event_handlers.clear_hover_action(action)
        controls.addWidget(minus)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(max(1, round(low / step)), high // step)
        value = int(self.settings_manager.get_setting(key, DEFAULT_SETTINGS[key]))
        slider.setValue(round(value / step))
        slider.setStyleSheet(get_slider_style())
        slider.setAccessibleName(text)
        controls.addWidget(slider)

        plus = create_adjustment_button("▶")
        plus.setToolTip(f"Increase {text.lower()}")
        plus.setAccessibleName(f"Increase {text}")
        plus.enterEvent = lambda e: self.event_handlers.set_hover_action(action, "plus")
        plus.leaveEvent = lambda e: self.event_handlers.clear_hover_action(action)
        controls.addWidget(plus)

        value_label = QLabel(fmt.format(value))
        value_label.setStyleSheet(f"""
            color: {Colors.TEXT_COLOR};
            font-weight: bold;
            min-width: 50px;
            background: rgba(0, 120, 215, 0.1);
            border: 1px solid rgba(0, 120, 215, 0.3);
            border-radius: 3px;
            padding: 2px 4px;
        """)
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls.addWidget(value_label)

        def on_change(units, k=key):
            real = max(low, min(high, units * step))
            value_label.setText(fmt.format(real))
            self.settings_manager.set_setting(k, real)

        slider.valueChanged.connect(on_change)
        column.addLayout(controls)
        layout.addWidget(frame)
        setattr(self.dialog, f"{key}_slider", slider)
        setattr(self.dialog, f"{key}_frame", frame)

    def _sync_enabled(self, orbit_on, dim_on):
        for key in ('burnin_orbit_px', 'burnin_orbit_secs'):
            getattr(self.dialog, f"{key}_frame").setEnabled(orbit_on)
        for key in ('burnin_dim_after_secs', 'burnin_dim_opacity'):
            getattr(self.dialog, f"{key}_frame").setEnabled(dim_on)
