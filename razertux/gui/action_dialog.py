"""Dialog to pick what a button does."""
from __future__ import annotations

from collections.abc import Callable

from evdev import ecodes as E
from PySide6.QtCore import QT_TRANSLATE_NOOP, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from razertux.config.model import (
    Action, ComboAction, DefaultAction, DisabledAction, DpiStageAction, ScrollStageAction,
    HypershiftAction, KeyAction, Macro, MacroAction,
)
from razertux.gui.keynames import MODIFIER_CODES, combo_label, key_label, keycode_from_qt
from razertux.gui.labels import WHEEL_BUTTONS, button_name
from razertux.hw.buttons import ButtonId

_TYPES = [
    ("default", QT_TRANSLATE_NOOP("ActionDialog", "Default")),
    ("disabled", QT_TRANSLATE_NOOP("ActionDialog", "Disabled")),
    ("key", QT_TRANSLATE_NOOP("ActionDialog", "Key")),
    ("combo", QT_TRANSLATE_NOOP("ActionDialog", "Key combination")),
    ("macro", QT_TRANSLATE_NOOP("ActionDialog", "Macro")),
    ("hypershift", QT_TRANSLATE_NOOP("ActionDialog", "Hypershift key")),
    ("dpi_up", QT_TRANSLATE_NOOP("ActionDialog", "Sensitivity stage up")),
    ("dpi_down", QT_TRANSLATE_NOOP("ActionDialog", "Sensitivity stage down")),
    ("dpi_cycle", QT_TRANSLATE_NOOP("ActionDialog", "Sensitivity stage cycle")),
    ("scroll_up", QT_TRANSLATE_NOOP("ActionDialog", "Scroll wheel stage up")),
    ("scroll_down", QT_TRANSLATE_NOOP("ActionDialog", "Scroll wheel stage down")),
    ("scroll_cycle", QT_TRANSLATE_NOOP("ActionDialog", "Scroll wheel stage cycle")),
]
_MODES = [
    ("once", QT_TRANSLATE_NOOP("ActionDialog", "Play once")),
    ("repeat_n", QT_TRANSLATE_NOOP("ActionDialog", "Repeat n times")),
    ("while_held", QT_TRANSLATE_NOOP("ActionDialog", "While pressed")),
    ("toggle", QT_TRANSLATE_NOOP("ActionDialog", "Toggle (on/off)")),
]

_PRESET_KEYS = [
    ("F1", E.KEY_F1),
    ("F2", E.KEY_F2),
    ("F3", E.KEY_F3),
    ("F4", E.KEY_F4),
    ("F5", E.KEY_F5),
    ("F6", E.KEY_F6),
    ("F7", E.KEY_F7),
    ("F8", E.KEY_F8),
    ("F9", E.KEY_F9),
    ("F10", E.KEY_F10),
    ("F11", E.KEY_F11),
    ("F12", E.KEY_F12),
    ("Page Up", E.KEY_PAGEUP),
    ("Page Down", E.KEY_PAGEDOWN),
    ("Home", E.KEY_HOME),
    ("End", E.KEY_END),
    ("Insert", E.KEY_INSERT),
    ("Delete", E.KEY_DELETE),
    ("Arrow Up", E.KEY_UP),
    ("Arrow Down", E.KEY_DOWN),
    ("Arrow Left", E.KEY_LEFT),
    ("Arrow Right", E.KEY_RIGHT),
    ("Browser Back", E.KEY_BACK),
    ("Browser Forward", E.KEY_FORWARD),
    ("Browser Refresh", E.KEY_REFRESH),
    ("Media Play / Pause", E.KEY_PLAYPAUSE),
    ("Media Stop", E.KEY_STOPCD),
    ("Media Next Track", E.KEY_NEXTSONG),
    ("Media Previous Track", E.KEY_PREVIOUSSONG),
    ("Volume Up", E.KEY_VOLUMEUP),
    ("Volume Down", E.KEY_VOLUMEDOWN),
    ("Mute", E.KEY_MUTE),
    ("Print Screen", E.KEY_SYSRQ),
    ("Scroll Lock", E.KEY_SCROLLLOCK),
    ("Pause / Break", E.KEY_PAUSE),
    ("Menu / App", E.KEY_COMPOSE),
    ("F13", E.KEY_F13),
    ("F14", E.KEY_F14),
    ("F15", E.KEY_F15),
    ("F16", E.KEY_F16),
    ("F17", E.KEY_F17),
    ("F18", E.KEY_F18),
    ("F19", E.KEY_F19),
    ("F20", E.KEY_F20),
    ("F21", E.KEY_F21),
    ("F22", E.KEY_F22),
    ("F23", E.KEY_F23),
    ("F24", E.KEY_F24),
    ("Numpad 0", E.KEY_KP0),
    ("Numpad 1", E.KEY_KP1),
    ("Numpad 2", E.KEY_KP2),
    ("Numpad 3", E.KEY_KP3),
    ("Numpad 4", E.KEY_KP4),
    ("Numpad 5", E.KEY_KP5),
    ("Numpad 6", E.KEY_KP6),
    ("Numpad 7", E.KEY_KP7),
    ("Numpad 8", E.KEY_KP8),
    ("Numpad 9", E.KEY_KP9),
    ("Numpad +", E.KEY_KPPLUS),
    ("Numpad -", E.KEY_KPMINUS),
    ("Numpad *", E.KEY_KPASTERISK),
    ("Numpad /", E.KEY_KPSLASH),
    ("Numpad Enter", E.KEY_KPENTER),
]


class KeyCapture(QPushButton):
    """Button that records a key or key combination ("Click to record").

    press()/release() take evdev codes so tests can drive it without events.
    """

    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.combo_mode = False
        self.codes: list[int] = []
        self._held: set[int] = set()
        self._pressed: list[int] = []
        self._done = True
        self.setAutoDefault(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._refresh()

    def set_codes(self, codes: list[int]) -> None:
        self.codes = list(codes)
        self._refresh()

    def clear_codes(self) -> None:
        self.codes, self._held, self._pressed, self._done = [], set(), [], True
        self._refresh()

    def _refresh(self) -> None:
        if self.hasFocus() and not self._done:
            self.setText(self.tr("Press a key now …"))
        elif self.codes:
            self.setText(combo_label(self.codes))
        else:
            self.setText(self.tr("Click to record"))
        self.changed.emit()

    def press(self, code: int) -> None:
        if self._done:  # a new recording starts with the first press
            self.codes, self._held, self._pressed, self._done = [], set(), [], False
        self._held.add(code)
        self._pressed.append(code)
        if code not in MODIFIER_CODES:
            mods = [c for c in self._pressed if c in MODIFIER_CODES]
            self.codes = (mods if self.combo_mode else []) + [code]
            self._done = True
        else:
            self.codes = list(self._pressed)
        self._refresh()

    def release(self, code: int) -> None:
        self._held.discard(code)
        if not self._held and not self._done:  # only modifiers were pressed
            if not self.combo_mode:
                self.codes = self.codes[:1]
            self._done = True
            self._refresh()

    def focusNextPrevChild(self, next_: bool) -> bool:  # Tab is recordable
        return False

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.isAutoRepeat():
            return
        self.press(keycode_from_qt(e))
        e.accept()

    def keyReleaseEvent(self, e: QKeyEvent) -> None:
        if not e.isAutoRepeat():
            self.release(keycode_from_qt(e))
        e.accept()

    def focusInEvent(self, e) -> None:
        super().focusInEvent(e)
        self._done = True
        self.setText(self.tr("Press a key …"))

    def focusOutEvent(self, e) -> None:
        super().focusOutEvent(e)
        self._refresh()


class ActionDialog(QDialog):
    def __init__(self, parent: QWidget | None, current: Action, macros: dict[str, Macro],
                 *, button: ButtonId | None = None, layer: str = "standard",
                 on_learn: Callable[[], object] | None = None, scroll_stages: bool = False):
        """on_learn: offer "Learn button …" (an unchecked or experimental key).
        scroll_stages: offer the scroll wheel stage actions (mice with stages: Naga V2 Pro)."""
        super().__init__(parent)
        self.setWindowTitle(self.tr("Assignment: %1").replace("%1", button_name(button))
                            if button else self.tr("Assignment"))
        self._macros = macros
        allow_hypershift = layer == "standard" and button not in WHEEL_BUTTONS

        self.type_combo = QComboBox()
        for key, text in _TYPES:
            if key == "hypershift" and not allow_hypershift:
                continue
            if key.startswith("scroll_") and not (scroll_stages or isinstance(current, ScrollStageAction)):
                continue
            self.type_combo.addItem(self.tr(text), key)
        self.capture = KeyCapture()
        self.capture.changed.connect(self._update)
        self.preset_combo = QComboBox()
        self.preset_combo.addItem(self.tr("Pick key …"), None)
        for label, code in _PRESET_KEYS:
            self.preset_combo.addItem(label, code)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_picked)
        self._mod_checks = [
            (E.KEY_LEFTCTRL, QCheckBox("Ctrl")),
            (E.KEY_LEFTALT, QCheckBox("Alt")),
            (E.KEY_LEFTSHIFT, QCheckBox("Shift")),
            (E.KEY_LEFTMETA, QCheckBox("Meta")),
        ]
        self._mod_row = QWidget()
        mod_lay = QHBoxLayout(self._mod_row)
        mod_lay.setContentsMargins(0, 0, 0, 0)
        for _code, cb in self._mod_checks:
            cb.toggled.connect(self._on_mod_toggled)
            mod_lay.addWidget(cb)
        mod_lay.addStretch(1)
        self._input_row = QWidget()
        input_lay = QHBoxLayout(self._input_row)
        input_lay.setContentsMargins(0, 0, 0, 0)
        input_lay.addWidget(self.capture, 1)
        input_lay.addWidget(self.preset_combo)
        self.macro_combo = QComboBox()
        for mid, m in macros.items():
            self.macro_combo.addItem(m.name, mid)
        self.mode_combo = QComboBox()
        for key, text in _MODES:
            self.mode_combo.addItem(self.tr(text), key)
        self.count_spin = QSpinBox()
        self.count_spin.setRange(1, 999)
        self.hint = QLabel()
        self.hint.setWordWrap(True)

        form = QFormLayout()
        form.addRow(self.tr("Action:"), self.type_combo)
        self._rows = {
            "modifiers": (QLabel(self.tr("Modifiers:")), self._mod_row),
            "capture": (QLabel(self.tr("Input:")), self._input_row),
            "macro": (QLabel(self.tr("Macro:")), self.macro_combo),
            "mode": (QLabel(self.tr("Mode:")), self.mode_combo),
            "count": (QLabel(self.tr("Count:")), self.count_spin),
        }
        for label, field in self._rows.values():
            form.addRow(label, field)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                        | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText(self.tr("Apply"))
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.tr("Cancel"))
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.learn_btn: QPushButton | None = None
        if on_learn is not None:
            self.learn_btn = self.buttons.addButton(self.tr("Learn button …"),
                                                    QDialogButtonBox.ButtonRole.ActionRole)
            self.learn_btn.setToolTip(self.tr("Show RazerTux which signal this button sends"))
            self.learn_btn.clicked.connect(lambda _=False: on_learn())
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.hint)
        lay.addWidget(self.buttons)

        self.type_combo.currentIndexChanged.connect(self._update)
        self.mode_combo.currentIndexChanged.connect(self._update)
        self.macro_combo.currentIndexChanged.connect(self._update)
        self._load(current)
        self._update()

    # -- test/driver helpers -------------------------------------------------
    def select_type(self, key: str) -> None:
        self.type_combo.setCurrentIndex(self.type_combo.findData(key))

    def _sync_mod_checks(self) -> None:
        active = set(self.capture.codes)
        alt_map = {
            E.KEY_LEFTCTRL: {E.KEY_LEFTCTRL, E.KEY_RIGHTCTRL},
            E.KEY_LEFTALT: {E.KEY_LEFTALT, E.KEY_RIGHTALT},
            E.KEY_LEFTSHIFT: {E.KEY_LEFTSHIFT, E.KEY_RIGHTSHIFT},
            E.KEY_LEFTMETA: {E.KEY_LEFTMETA, E.KEY_RIGHTMETA},
        }
        for code, cb in self._mod_checks:
            cb.blockSignals(True)
            cb.setChecked(bool(active & alt_map[code]))
            cb.blockSignals(False)

    def _on_mod_toggled(self, _checked: bool = False) -> None:
        if not self.capture.combo_mode:
            return
        non_mods = [c for c in self.capture.codes if c not in MODIFIER_CODES]
        mods = [code for code, cb in self._mod_checks if cb.isChecked()]
        self.capture.set_codes(mods + non_mods)

    def _on_preset_picked(self, index: int) -> None:
        code = self.preset_combo.itemData(index)
        if code is None:
            return
        if self.capture.combo_mode:
            mods = [m for m, cb in self._mod_checks if cb.isChecked()]
            self.capture.set_codes(mods + [code])
        else:
            self.capture.press(code)
            self.capture.release(code)
        self.preset_combo.blockSignals(True)
        self.preset_combo.setCurrentIndex(0)
        self.preset_combo.blockSignals(False)

    def select_macro(self, macro_id: str) -> None:
        self.macro_combo.setCurrentIndex(self.macro_combo.findData(macro_id))

    def select_mode(self, mode: str) -> None:
        self.mode_combo.setCurrentIndex(self.mode_combo.findData(mode))

    def _type(self) -> str:
        return self.type_combo.currentData()

    def _load(self, a: Action) -> None:
        match a:
            case DisabledAction():
                self.select_type("disabled")
            case KeyAction(code):
                self.select_type("key")
                self.capture.set_codes([code])
            case ComboAction(codes):
                self.select_type("combo")
                self.capture.set_codes(codes)
            case MacroAction(mid, mode, count):
                self.select_type("macro")
                self.select_macro(mid)
                self.select_mode(mode)
                self.count_spin.setValue(max(count, 1))
            case HypershiftAction():
                self.select_type("hypershift")
            case DpiStageAction(direction):
                self.select_type(f"dpi_{direction}")
            case ScrollStageAction(direction):
                self.select_type(f"scroll_{direction}")
            case _:
                self.select_type("default")

    def _update(self, *_: object) -> None:
        t = self._type()
        was_combo = self.capture.combo_mode
        self.capture.combo_mode = t == "combo"
        if was_combo != self.capture.combo_mode:
            self.capture.clear_codes()
        self._sync_mod_checks()
        show = {"modifiers": t == "combo", "capture": t in ("key", "combo"), "macro": t == "macro",
                "mode": t == "macro", "count": t == "macro" and self.mode_combo.currentData() == "repeat_n"}
        for name, (label, field) in self._rows.items():
            label.setVisible(show[name])
            field.setVisible(show[name])
        self.hint.setText(self.tr("No macros yet (see the “Macros” tab).")
                          if t == "macro" and not self._macros else "")
        self.ok_button.setEnabled(self.result_action() is not None)

    def result_action(self) -> Action | None:
        """The chosen action, or None while the input is incomplete."""
        match self._type():
            case "default":
                return DefaultAction()
            case "disabled":
                return DisabledAction()
            case "hypershift":
                return HypershiftAction()
            case "dpi_up":
                return DpiStageAction("up")
            case "dpi_down":
                return DpiStageAction("down")
            case "dpi_cycle":
                return DpiStageAction("cycle")
            case "scroll_up" | "scroll_down" | "scroll_cycle":
                return ScrollStageAction(self._type().removeprefix("scroll_"))
            case "key":
                return KeyAction(self.capture.codes[0]) if self.capture.codes else None
            case "combo":
                codes = self.capture.codes
                if not codes:
                    return None
                return ComboAction(list(codes)) if len(codes) > 1 else KeyAction(codes[0])
            case "macro":
                mid = self.macro_combo.currentData()
                if mid is None:
                    return None
                mode = self.mode_combo.currentData()
                return MacroAction(mid, mode, self.count_spin.value() if mode == "repeat_n" else 1)
        return None

    @classmethod
    def pick(cls, parent: QWidget | None, current: Action, macros: dict[str, Macro],
             *, button: ButtonId | None = None, layer: str = "standard",
             on_learn: Callable[[], object] | None = None,
             scroll_stages: bool = False) -> Action | None:
        d = cls(parent, current, macros, button=button, layer=layer, on_learn=on_learn,
                scroll_stages=scroll_stages)
        return d.result_action() if d.exec() == QDialog.DialogCode.Accepted else None
