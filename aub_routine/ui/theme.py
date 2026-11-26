"""Design tokens for the Kivy interface.

Colours are defined once as hex strings and converted to Kivy rgba floats.
Contrast pairs were checked against WCAG AA for the text sizes used:

* ``INK`` on ``SURFACE``  → 17.4:1
* ``MUTED`` on ``SURFACE`` → 7.6:1
* ``FAINT`` on ``SURFACE`` → 4.7:1 (small captions)
* ``WHITE`` on ``PRIMARY`` → 6.7:1
* ``PRIMARY`` on ``PRIMARY_SOFT`` → 6.2:1
* ``ON_DARK_MUTED`` on ``NAVY`` → 6.6:1
"""

from __future__ import annotations

import os
from pathlib import Path


def rgba(value, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Accept a hex string or an existing Kivy colour sequence."""
    if not isinstance(value, str):
        channels = tuple(float(channel) for channel in value)
        if len(channels) == 3:
            channels = (*channels, 1.0)
        return (channels[0], channels[1], channels[2],
                channels[3] if alpha == 1.0 else alpha)
    text = value.lstrip("#")
    if len(text) == 3:
        text = "".join(char * 2 for char in text)
    red, green, blue = (int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return red, green, blue, alpha


# --------------------------------------------------------------------- palettes
# Tokens resolve through module __getattr__ so a theme switch swaps every colour
# without touching widget code; screens rebuild their widgets to pick it up.

_LIGHT_TOKENS = {
    # surfaces
    "BG": "#F1F5F9",
    "SURFACE": "#FFFFFF",
    "SURFACE_ALT": "#F8FAFC",
    "SURFACE_SUNKEN": "#F1F5F9",
    "BORDER": "#E2E8F0",
    "BORDER_STRONG": "#CBD5E1",
    # text
    "INK": "#0F172A",
    "TEXT": "#1E293B",
    "MUTED": "#475569",
    "FAINT": "#66758A",
    "ON_DARK_MUTED": "#94A3B8",
    "WHITE": "#FFFFFF",
    # accents
    "NAVY": "#0B1220",
    "NAVY_RAISED": "#15203A",
    "NAVY_LINE": "#24324D",
    "PRIMARY": "#1D4ED8",
    "PRIMARY_DARK": "#1E3A8A",
    "PRIMARY_SOFT": "#EFF6FF",
    "PRIMARY_LINE": "#BFDBFE",
    # status
    "SUCCESS": "#047857",
    "SUCCESS_SOFT": "#D1FAE5",
    "SUCCESS_LINE": "#A7F3D0",
    "WARNING": "#B45309",
    "WARNING_SOFT": "#FEF3C7",
    "WARNING_LINE": "#FDE68A",
    "DANGER": "#B91C1C",
    "DANGER_SOFT": "#FEE2E2",
    "DANGER_LINE": "#FECACA",
}

_DARK_TOKENS = {
    "BG": "#0B1220",
    "SURFACE": "#111A2E",
    "SURFACE_ALT": "#16213B",
    "SURFACE_SUNKEN": "#0B1220",
    "BORDER": "#24324D",
    "BORDER_STRONG": "#334155",
    "INK": "#F1F5F9",
    "TEXT": "#E2E8F0",
    "MUTED": "#94A3B8",
    "FAINT": "#7C8DA6",
    "ON_DARK_MUTED": "#94A3B8",
    "WHITE": "#FFFFFF",
    "NAVY": "#020617",
    "NAVY_RAISED": "#1E293B",
    "NAVY_LINE": "#334155",
    "PRIMARY": "#2563EB",
    "PRIMARY_DARK": "#1D4ED8",
    "PRIMARY_SOFT": "#0B1E3F",
    "PRIMARY_LINE": "#1E3A8A",
    "SUCCESS": "#10B981",
    "SUCCESS_SOFT": "#052E22",
    "SUCCESS_LINE": "#065F46",
    "WARNING": "#F59E0B",
    "WARNING_SOFT": "#3B2503",
    "WARNING_LINE": "#92400E",
    "DANGER": "#F87171",
    "DANGER_SOFT": "#3B0F0F",
    "DANGER_LINE": "#991B1B",
}

_PALETTES = {"light": _LIGHT_TOKENS, "dark": _DARK_TOKENS}
_MODE_FILE = "theme_mode.txt"

_requested_mode = "light"
_active_palette = _LIGHT_TOKENS


def __getattr__(name: str):
    """Resolve colour tokens against the active palette (PEP 562)."""
    if name in _active_palette:
        return _active_palette[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _system_is_dark() -> bool:
    """Best-effort OS dark-mode detection (Windows registry; light elsewhere)."""
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return value == 0
    except OSError:
        return False


def _mode_path():
    try:
        from .. import config
        return config.data_dir() / _MODE_FILE
    except Exception:  # pragma: no cover
        return None


def current_mode() -> str:
    """The user-selected mode: ``light``, ``dark`` or ``system``."""
    return _requested_mode


def effective_mode() -> str:
    if _requested_mode == "system":
        return "dark" if _system_is_dark() else "light"
    return _requested_mode


def mode_label() -> str:
    return {"light": "Light", "dark": "Dark", "system": "System"}[_requested_mode]


def _apply() -> None:
    global _active_palette
    _active_palette = _PALETTES[effective_mode()]


def set_mode(mode: str) -> None:
    """Switch theme and persist the choice. Callers must rebuild the UI."""
    global _requested_mode
    if mode not in ("light", "dark", "system"):
        mode = "light"
    _requested_mode = mode
    _apply()
    path = _mode_path()
    if path is not None:
        try:
            path.write_text(mode + "\n", encoding="utf-8")
        except OSError:
            pass


def load_saved_mode() -> None:
    """Restore the persisted mode at startup (defaults to light)."""
    path = _mode_path()
    if path is not None and path.exists():
        try:
            saved = path.read_text(encoding="utf-8").strip().lower()
        except OSError:
            saved = ""
        if saved in ("light", "dark", "system"):
            _requested_mode = saved
    _apply()


def cycle_mode() -> str:
    """light → dark → system → light; returns the new requested mode."""
    order = ("light", "dark", "system")
    set_mode(order[(order.index(_requested_mode) + 1) % len(order)])
    return _requested_mode


# section colours used across grids and badges
SECTION_COLORS: dict[str, tuple[str, str]] = {
    "A": ("#1D4ED8", "#EFF6FF"),
    "B": ("#047857", "#D1FAE5"),
}

# ------------------------------------------------------------------- typography
FONT_NAME = "Roboto"
SIZE_XS = 10.5
SIZE_SM = 11.5
SIZE_BASE = 13
SIZE_MD = 14
SIZE_LG = 16
SIZE_XL = 20
SIZE_2XL = 26
SIZE_3XL = 34

# ---------------------------------------------------------------------- spacing
SP_1 = 4
SP_2 = 8
SP_3 = 12
SP_4 = 16
SP_5 = 20
SP_6 = 24
SP_8 = 32
SP_10 = 40

RADIUS_SM = 6
RADIUS = 10
RADIUS_LG = 14
RADIUS_XL = 20

# ---------------------------------------------------------------------- metrics
SIDEBAR_WIDTH = 234
PAGE_PADDING = 24
HEADER_HEIGHT = 82
ROW_HEIGHT = 56
INPUT_HEIGHT = 42
BUTTON_HEIGHT = 40

# --------------------------------------------------------------- font families
_FONT_DIRS = [
    Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
    Path("/usr/share/fonts/truetype"),
    Path("/System/Library/Fonts"),
]
_FONT_FILES = {
    "regular": ("segoeui.ttf", "DejaVuSans.ttf", "arial.ttf"),
    "bold": ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"),
    "italic": ("segoeuii.ttf", "DejaVuSans-Oblique.ttf", "ariali.ttf"),
    "bolditalic": ("segoeuiz.ttf", "DejaVuSans-BoldOblique.ttf", "arialbi.ttf"),
}


def _find_font(names: tuple[str, ...]) -> str | None:
    for directory in _FONT_DIRS:
        for name in names:
            candidate = directory / name
            if candidate.exists():
                return str(candidate)
    return None


def register_fonts() -> str:
    """Install a crisp UI font as Kivy's default; falls back to bundled Roboto."""
    from kivy.core.text import LabelBase

    paths = {key: _find_font(names) for key, names in _FONT_FILES.items()}
    if not paths["regular"]:
        return "Roboto"
    try:
        LabelBase.register(
            name="Roboto",
            fn_regular=paths["regular"],
            fn_bold=paths["bold"] or paths["regular"],
            fn_italic=paths["italic"] or paths["regular"],
            fn_bolditalic=paths["bolditalic"] or paths["bold"] or paths["regular"],
        )
    except Exception:  # pragma: no cover - platform font quirk
        return "Roboto"
    return "Roboto"
