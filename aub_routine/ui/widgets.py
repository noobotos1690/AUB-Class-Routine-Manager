"""Reusable Kivy widgets implementing the app's design system.

Everything is composed from plain Kivy primitives (no third-party UI kit) so the
look is consistent and the app stays a single small dependency footprint.
"""

from __future__ import annotations

from typing import Callable, Iterable, Sequence

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import (
    BooleanProperty,
    ColorProperty,
    ListProperty,
    NumericProperty,
    ObjectProperty,
    OptionProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from . import theme
from .icons import Icon

hx = theme.rgba


# --------------------------------------------------------------------------- text
def text(
    value: str = "",
    *,
    size: float = theme.SIZE_BASE,
    color: str = theme.TEXT,
    bold: bool = False,
    halign: str = "left",
    valign: str = "middle",
    **kwargs,
) -> Label:
    """Shortcut for a themed label."""
    label = Label(
        text=value,
        font_size=dp(size),
        bold=bold,
        color=hx(color),
        halign=halign,
        valign=valign,
        **kwargs,
    )
    label.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))
    return label


class WrapLabel(Label):
    """Label that grows vertically to fit wrapped text."""

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("color", hx(theme.TEXT))
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "top")
        super().__init__(**kwargs)
        self.bind(width=self._sync_width, texture_size=self._sync_height)
        self._sync_width()

    def _sync_width(self, *_args) -> None:
        self.text_size = (max(self.width, 1), None)

    def _sync_height(self, *_args) -> None:
        if self.size_hint_y is None:
            self.height = self.texture_size[1]


class EllipsisLabel(Label):
    """Single-line label that truncates instead of overflowing."""

    def __init__(self, value: str = "", **kwargs) -> None:
        kwargs.setdefault("shorten", True)
        kwargs.setdefault("shorten_from", "right")
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "middle")
        kwargs.setdefault("color", hx(theme.TEXT))
        super().__init__(text=value, **kwargs)
        self.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))


# --------------------------------------------------------------------------- surfaces
class Card(BoxLayout):
    bg = ColorProperty(theme.SURFACE)
    border_color = ColorProperty(theme.BORDER)
    radius = NumericProperty(theme.RADIUS)
    border_width = NumericProperty(1.0)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("padding", dp(theme.SP_4))
        super().__init__(**kwargs)
        with self.canvas.before:
            self._bg_color = Color(*hx(self.bg))
            self._bg_rect = RoundedRectangle(radius=[dp(self.radius)])
            self._line_color = Color(*hx(self.border_color))
            self._border = Line(width=dp(self.border_width))
        self.bind(
            pos=self._sync_canvas,
            size=self._sync_canvas,
            bg=self._sync_canvas,
            border_color=self._sync_canvas,
            radius=self._sync_canvas,
            border_width=self._sync_canvas,
        )
        self._sync_canvas()

    def _sync_canvas(self, *_args) -> None:
        radius = min(dp(self.radius), max(1.0, min(self.width, self.height) / 2))
        self._bg_rect.pos = (self.x, self.y)
        self._bg_rect.size = (self.width, self.height)
        self._bg_rect.radius = [radius]
        self._bg_color.rgba = hx(self.bg)
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)
        self._border.width = dp(self.border_width) if self.border_width > 0 else 0.1
        border_alpha = 1.0 if self.border_width > 0 else 0.0
        self._line_color.rgba = hx(self.border_color, border_alpha)


class Divider(Widget):
    color = ColorProperty(theme.BORDER)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(1))
        super().__init__(**kwargs)
        with self.canvas:
            self._color = Color(*hx(self.color))
            self._line = Line(width=1)
        self.bind(pos=self._sync, size=self._sync, color=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self._line.points = [self.x, self.y, self.right, self.y]
        self._color.rgba = hx(self.color)


class VSpace(Widget):
    def __init__(self, height: float = 12, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(height))
        super().__init__(**kwargs)


def vcenter(widget: Widget) -> Widget:
    """Wrap a fixed-height widget so it sits vertically centred in a row."""
    if widget.size_hint_y is not None:
        return widget
    box = BoxLayout(orientation="vertical", size_hint_x=widget.size_hint_x)
    if widget.size_hint_x is None:
        box.size_hint_x = None
        box.width = widget.width
        widget.bind(width=lambda inst, width: setattr(box, "width", width))
    box.add_widget(Widget())
    box.add_widget(widget)
    box.add_widget(Widget())
    return box


class Avatar(BoxLayout):
    initials = StringProperty("?")
    bg = ColorProperty(theme.PRIMARY_SOFT)
    fg = ColorProperty(theme.PRIMARY)
    diameter = NumericProperty(34)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(self.diameter), dp(self.diameter)))
        kwargs.pop("diameter", None)
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(self.diameter), dp(self.diameter))
        with self.canvas.before:
            self._bg_color = Color(*hx(self.bg))
            self._circle = Ellipse()
        self._label = Label(
            text=self.initials,
            font_size=dp(11.5),
            bold=True,
            color=hx(self.fg),
        )
        self.add_widget(self._label)
        self.bind(pos=self._sync, size=self._sync, initials=self._sync, bg=self._sync, fg=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        diameter = min(self.width, self.height)
        self._circle.pos = (self.center_x - diameter / 2, self.center_y - diameter / 2)
        self._circle.size = (diameter, diameter)
        self._bg_color.rgba = hx(self.bg)
        self._label.text = self.initials
        self._label.color = hx(self.fg)


class Badge(Label):
    bg = ColorProperty(theme.PRIMARY_SOFT)
    fg = ColorProperty(theme.PRIMARY)
    radius = NumericProperty(theme.RADIUS_SM)
    pad_x = NumericProperty(9)
    pad_y = NumericProperty(3)

    def __init__(self, value: str = "", **kwargs) -> None:
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("font_size", dp(theme.SIZE_XS + 0.5))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        kwargs.setdefault("padding", (dp(self.pad_x), dp(self.pad_y)))
        super().__init__(text=value, **kwargs)
        self.color = hx(self.fg)
        self.size_hint = (None, None)
        with self.canvas.before:
            self._bg_color = Color(*hx(self.bg))
            self._rect = RoundedRectangle(radius=[dp(self.radius)])
        self.bind(
            pos=self._sync,
            size=self._sync,
            text=self._sync_size,
            texture_size=self._sync_size,
            bg=self._sync,
            fg=self._sync,
        )
        self._sync_size()

    def _sync_size(self, *_args) -> None:
        width = self.texture_size[0] + dp(2 * self.pad_x)
        height = self.texture_size[1] + dp(2 * self.pad_y)
        self.width = max(width, dp(24))
        self.height = max(height, dp(20))
        self._sync()

    def _sync(self, *_args) -> None:
        radius = min(dp(self.radius), self.height / 2)
        self._rect.pos = (self.x, self.y)
        self._rect.size = (self.width, self.height)
        self._rect.radius = [radius]
        self._bg_color.rgba = hx(self.bg)
        self.color = hx(self.fg)


def badge(value: str, *, color: str = theme.PRIMARY, bg: str = theme.PRIMARY_SOFT,
          **kwargs) -> Badge:
    return Badge(value, fg=color, bg=bg, **kwargs)


# -------------------------------------------------------------------------- buttons
class AppButton(ButtonBehavior, BoxLayout):
    text = StringProperty("")
    variant = OptionProperty(
        "primary", options=("primary", "secondary", "ghost", "danger", "success", "inverse")
    )
    icon_name = StringProperty("")
    small = BooleanProperty(False)
    label_bold = BooleanProperty(True)
    fill = BooleanProperty(False)

    _STYLES = {
        "primary": (theme.PRIMARY, theme.WHITE, theme.PRIMARY, theme.PRIMARY_DARK),
        "secondary": (theme.SURFACE, theme.TEXT, theme.BORDER_STRONG, theme.SURFACE_ALT),
        "ghost": (theme.SURFACE, theme.MUTED, theme.SURFACE, theme.SURFACE_ALT),
        "danger": (theme.DANGER_SOFT, theme.DANGER, theme.DANGER_LINE, "#FECACA"),
        "success": (theme.SUCCESS_SOFT, theme.SUCCESS, theme.SUCCESS_LINE, "#A7F3D0"),
        "inverse": (theme.SURFACE_ALT, theme.INK, theme.BORDER, theme.BORDER_STRONG),
    }

    def __init__(self, **kwargs) -> None:
        explicit_height = kwargs.get("height")
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("padding", (dp(14), 0))
        kwargs.setdefault("spacing", dp(7))
        super().__init__(**kwargs)
        self.height = explicit_height or dp(34 if self.small else theme.BUTTON_HEIGHT)
        self.size_hint = (None, None)

        self._icon = None
        if self.icon_name:
            self._icon = Icon(name=self.icon_name, size_hint=(None, None),
                              size=(dp(15), dp(15)), stroke=2.3)
            self.add_widget(self._icon)

        self._label = Label(
            text=self.text,
            font_size=dp(theme.SIZE_SM if self.small else theme.SIZE_BASE),
            bold=self.label_bold,
            halign="left" if self._icon else "center",
            valign="middle",
            color=hx(theme.WHITE),
            shorten=True,
            shorten_from="right",
        )
        self.add_widget(self._label)
        self.bind(width=self._sync_label_width, pos=self._sync_canvas, size=self._sync_canvas)

        with self.canvas.before:
            self._bg_color = Color(*hx(theme.PRIMARY))
            self._bg_rect = RoundedRectangle(radius=[dp(theme.RADIUS_SM + 1)])
            self._line_color = Color(*hx(theme.PRIMARY, 0))
            self._border = Line(width=dp(1.1))

        self.bind(
            text=self._sync_text,
            variant=self._sync_style,
            state=self._sync_style,
            disabled=self._sync_style,
            icon_name=self._sync_text,
            pos=self._sync_canvas,
            size=self._sync_canvas,
            label_bold=self._sync_style,
        )
        self._sync_text()
        self._sync_canvas()
        self._sync_style()

    # ------------------------------------------------------------------ internal
    def _sync_text(self, *_args) -> None:
        self._label.text = self.text
        if self.icon_name and self._icon is None:
            self._icon = Icon(name=self.icon_name, size_hint=(None, None),
                              size=(dp(15), dp(15)), stroke=2.3)
            self.add_widget(self._icon, index=len(self.children))
        if self._icon is not None:
            self._icon.name = self.icon_name
        self._label.halign = "left" if self.icon_name else "center"
        self._sync_style()
        self._sync_label_width()

    def _sync_label_width(self, *_args) -> None:
        if not self.children:
            return
        if self.icon_name:
            available = self.width - dp(28) - dp(15) - dp(7)
        else:
            available = self.width - dp(16)
        self._label.text_size = (max(available, 1), None)

    def _sync_style(self, *_args) -> None:
        bg, fg, border, pressed = self._STYLES.get(self.variant, self._STYLES["primary"])
        if self.state == "down":
            bg = pressed
        if self.disabled:
            self.opacity = 0.5
        else:
            self.opacity = 1.0
        self._bg_color.rgba = hx(bg)
        self._line_color.rgba = hx(border, 1.0 if border != bg else 0.0)
        self._label.color = hx(fg)
        if self._icon is not None:
            self._icon.color = hx(fg)
        self._sync_canvas()

    def _sync_canvas(self, *_args) -> None:
        radius = dp(theme.RADIUS_SM + 1)
        self._bg_rect.pos = (self.x, self.y)
        self._bg_rect.size = (self.width, self.height)
        self._bg_rect.radius = [radius]
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)


def primary_button(text_value: str, *, icon: str = "", **kwargs) -> AppButton:
    return AppButton(text=text_value, icon_name=icon, variant="primary", **kwargs)


# --------------------------------------------------------------------------- inputs
class _Input(TextInput):
    """TextInput with a rounded, focus-aware surface."""

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("multiline", False)
        kwargs.setdefault("write_tab", False)
        kwargs.setdefault("font_size", dp(theme.SIZE_BASE))
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_active = ""
        self.background_color = (0, 0, 0, 0)
        self.foreground_color = hx(theme.TEXT)
        self.hint_text_color = hx(theme.FAINT)
        self.cursor_color = hx(theme.PRIMARY)
        self.selection_color = hx(theme.PRIMARY, 0.22)
        self.padding = [dp(12), dp(11), dp(12), dp(11)]
        self.font_size = dp(theme.SIZE_BASE)
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle(radius=[dp(theme.RADIUS_SM + 2)])
            self._line_color = Color(*hx(theme.BORDER_STRONG))
            self._border = Line(width=dp(1.1))
        self.bind(pos=self._sync, size=self._sync, focus=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        focused = self.focus
        radius = dp(theme.RADIUS_SM + 2)
        self._bg_rect.pos = (self.x, self.y)
        self._bg_rect.size = (self.width, self.height)
        self._bg_rect.radius = [radius]
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)
        self._line_color.rgba = hx(theme.PRIMARY if focused else theme.BORDER_STRONG)
        self._border.width = dp(1.6 if focused else 1.1)


def _field_label(value: str) -> Label:
    label = Label(text=value, font_size=dp(theme.SIZE_SM), bold=True, color=hx(theme.TEXT),
                  size_hint_x=None, valign="middle")
    label.bind(texture_size=lambda inst, size: setattr(inst, "width", size[0]))
    return label


class FieldLabel(BoxLayout):
    def __init__(self, value: str, *, required: bool = False, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(17))
        kwargs.setdefault("spacing", dp(3))
        super().__init__(**kwargs)
        self.add_widget(_field_label(value))
        if required:
            self.add_widget(text("*", size=theme.SIZE_SM, color=theme.DANGER, bold=True,
                                 size_hint_x=None, width=dp(8)))
        self.add_widget(Widget())


class TextField(BoxLayout):
    label = StringProperty("")
    value = StringProperty("")
    placeholder = StringProperty("")
    hint = StringProperty("")
    required = BooleanProperty(False)
    multiline = BooleanProperty(False)
    input_filter = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("spacing", dp(2))
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        height = dp(148 if self.multiline else 96)
        self.height = height
        self.size_hint_y = None

        self._label_box = FieldLabel(self.label, required=self.required)
        self.add_widget(self._label_box)

        self.input = _Input(
            hint_text=self.placeholder,
            multiline=self.multiline,
            size_hint_y=None,
            height=dp(92 if self.multiline else theme.INPUT_HEIGHT),
        )
        if self.multiline:
            self.input.padding = [dp(12), dp(10), dp(12), dp(10)]
        self.add_widget(self.input)

        self._hint = text(self.hint, size=theme.SIZE_XS, color=theme.FAINT,
                          size_hint_y=None, height=dp(14))
        self.add_widget(self._hint)
        self._hint.opacity = 1.0 if self.hint else 0.0

        self._error = text("", size=theme.SIZE_XS, color=theme.DANGER,
                           size_hint_y=None, height=dp(14))
        self.add_widget(self._error)

        self.input.bind(text=self._on_text)
        self.bind(label=self._sync_label, value=self._sync_value, required=self._sync_label,
                  hint=self._sync_hint)
        self._sync_label()
        self._sync_value()
        self._sync_hint()

    def _on_text(self, _instance, value: str) -> None:
        self.value = value
        if value:
            self.set_error("")

    def _sync_label(self, *_args) -> None:
        self._label_box.clear_widgets()
        self._label_box.add_widget(_field_label(self.label))
        if self.required:
            self._label_box.add_widget(text("*", size=theme.SIZE_SM, color=theme.DANGER,
                                            bold=True, size_hint_x=None, width=dp(8)))
        self._label_box.add_widget(Widget())

    def _sync_value(self, *_args) -> None:
        if self.input.text != self.value:
            self.input.text = self.value

    def _sync_hint(self, *_args) -> None:
        self._hint.text = self.hint
        self._hint.opacity = 1.0 if self.hint else 0.0

    def set_error(self, message: str) -> None:
        self._error.text = message
        self.input._sync()

    def focus(self) -> None:  # type: ignore[override]
        self.input.focus = True

    def clear(self) -> None:
        self.value = ""
        self.set_error("")


class SelectField(BoxLayout):
    label = StringProperty("")
    value = StringProperty("")
    placeholder = StringProperty("Choose an option")
    hint = StringProperty("")
    options = ListProperty([])  # list[tuple[value, label]]
    required = BooleanProperty(False)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("spacing", dp(2))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(96))
        super().__init__(**kwargs)
        self.size_hint_y = None

        self._label_box = FieldLabel(self.label, required=self.required)
        self.add_widget(self._label_box)

        self._trigger = ButtonBehaviorBox(height=dp(theme.INPUT_HEIGHT))
        self._trigger.bind(on_release=lambda *_: self.open())
        self.add_widget(self._trigger)

        self._hint_label = text(self.hint, size=theme.SIZE_XS, color=theme.FAINT,
                                size_hint_y=None, height=dp(14))
        self._hint_label.opacity = 1.0 if self.hint else 0.0
        self.add_widget(self._hint_label)

        self._error = text("", size=theme.SIZE_XS, color=theme.DANGER,
                           size_hint_y=None, height=dp(14))
        self.add_widget(self._error)

        self.bind(value=self._sync_trigger, options=self._sync_trigger, label=self._sync_label,
                  placeholder=self._sync_trigger, hint=self._sync_hint)
        self._sync_label()
        self._sync_trigger()
        self._sync_hint()

    def display_text(self) -> str:
        for value, label in self.options:
            if value == self.value:
                return label
        return ""

    def _sync_label(self, *_args) -> None:
        self._label_box.clear_widgets()
        self._label_box.add_widget(_field_label(self.label))
        if self.required:
            self._label_box.add_widget(text("*", size=theme.SIZE_SM, color=theme.DANGER,
                                            bold=True, size_hint_x=None, width=dp(8)))
        self._label_box.add_widget(Widget())

    def _sync_trigger(self, *_args) -> None:
        display = self.display_text()
        self._trigger.set_content(display or self.placeholder, bool(display))

    def _sync_hint(self, *_args) -> None:
        self._hint_label.text = self.hint
        self._hint_label.opacity = 1.0 if self.hint else 0.0

    def set_error(self, message: str) -> None:
        self._error.text = message

    def set_options(self, options: Sequence[tuple[str, str]], value: str | None = None) -> None:
        self.options = list(options)
        if value is not None:
            self.value = value
        elif self.value and all(item[0] != self.value for item in self.options):
            self.value = ""

    def open(self) -> None:
        if not self.options:
            return
        from .modals import PickerModal

        PickerModal(
            title=self.label or "Select",
            options=list(self.options),
            selected=self.value,
            on_pick=self._pick,
        ).open()

    def _pick(self, value: str) -> None:
        self.value = value
        self.set_error("")


class ButtonBehaviorBox(ButtonBehavior, BoxLayout):
    """Rounded field-styled surface used by :class:`SelectField`."""

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (dp(12), 0))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(**kwargs)
        self._value = text("", size=theme.SIZE_BASE, color=theme.TEXT, shorten=True)
        self.add_widget(self._value)
        self._chevron = Icon(name="chevron_down", size_hint=(None, None),
                             size=(dp(14), dp(14)), color=hx(theme.MUTED), stroke=2.4)
        self.add_widget(self._chevron)
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle(radius=[dp(theme.RADIUS_SM + 2)])
            self._line_color = Color(*hx(theme.BORDER_STRONG))
            self._border = Line(width=dp(1.1))
        self.bind(pos=self._sync, size=self._sync, state=self._sync)
        self._sync()

    def set_content(self, value: str, selected: bool) -> None:
        self._value.text = value
        self._value.color = hx(theme.TEXT if selected else theme.FAINT)

    def _sync(self, *_args) -> None:
        radius = dp(theme.RADIUS_SM + 2)
        self._bg_rect.pos = (self.x, self.y)
        self._bg_rect.size = (self.width, self.height)
        self._bg_rect.radius = [radius]
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)
        self._bg_color.rgba = hx(theme.SURFACE_ALT if self.state == "down" else theme.SURFACE)


class SearchBox(BoxLayout):
    hint = StringProperty("Search")
    on_text = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("padding", (dp(10), 0))
        kwargs.setdefault("spacing", dp(6))
        super().__init__(**kwargs)
        self.width = dp(260)
        self.height = dp(theme.INPUT_HEIGHT)
        self.size_hint = (None, None)
        icon = Icon(name="search", size_hint=(None, None), size=(dp(14), dp(14)),
                    color=hx(theme.FAINT), stroke=2.2)
        self.add_widget(icon)
        self.input = TextInput(
            hint_text=self.hint,
            multiline=False,
            write_tab=False,
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            foreground_color=hx(theme.TEXT),
            hint_text_color=hx(theme.FAINT),
            cursor_color=hx(theme.PRIMARY),
            font_size=dp(theme.SIZE_SM + 0.5),
            size_hint_y=None,
            height=dp(30),
            padding=[dp(2), dp(5)],
        )
        self.add_widget(self.input)
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle(radius=[dp(theme.RADIUS_SM + 2)])
            self._line_color = Color(*hx(theme.BORDER_STRONG))
            self._border = Line(width=dp(1.1))
        self.bind(pos=self._sync, size=self._sync)
        self.input.bind(text=self._dispatch)
        self._sync()

    def _dispatch(self, _instance, value: str) -> None:
        if callable(self.on_text):
            self.on_text(value)

    def _sync(self, *_args) -> None:
        radius = dp(theme.RADIUS_SM + 2)
        self._bg_rect.pos = (self.x, self.y)
        self._bg_rect.size = (self.width, self.height)
        self._bg_rect.radius = [radius]
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)

    @property
    def text(self) -> str:
        return self.input.text


# --------------------------------------------------------------------------- layout
class ScrollPanel(ScrollView):
    def __init__(self, content: BoxLayout | None = None, **kwargs) -> None:
        kwargs.setdefault("do_scroll_x", False)
        kwargs.setdefault("bar_width", dp(9))
        kwargs.setdefault("bar_color", hx(theme.BORDER_STRONG))
        kwargs.setdefault("bar_inactive_color", hx(theme.BORDER_STRONG, 0.55))
        kwargs.setdefault("scroll_type", ["bars", "content"])
        super().__init__(**kwargs)
        self.content = content or BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=dp(theme.SP_4),
            padding=[dp(theme.PAGE_PADDING), dp(theme.SP_5), dp(theme.PAGE_PADDING), dp(theme.SP_6)],
        )
        self.content.bind(minimum_height=self.content.setter("height"))
        self.add_widget(self.content)


class PageHeader(BoxLayout):
    def __init__(self, title: str, subtitle: str = "", **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(theme.HEADER_HEIGHT))
        kwargs.setdefault("padding", [dp(theme.PAGE_PADDING), dp(14), dp(theme.PAGE_PADDING), dp(12)])
        kwargs.setdefault("spacing", dp(12))
        super().__init__(**kwargs)
        self.bg = theme.SURFACE
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle()
            self._line_color = Color(*hx(theme.BORDER))
            self._line = Line(width=1)
        self.bind(pos=self._sync, size=self._sync)

        text_box = BoxLayout(orientation="vertical", spacing=dp(2))
        self._title = text(title, size=theme.SIZE_XL, color=theme.INK, bold=True,
                           size_hint_y=None, height=dp(27))
        self._subtitle = text(subtitle, size=theme.SIZE_SM + 0.5, color=theme.MUTED,
                              size_hint_y=None, height=dp(18))
        text_box.add_widget(self._title)
        text_box.add_widget(self._subtitle)
        self.add_widget(text_box)

        self.actions = BoxLayout(size_hint=(None, 1), spacing=dp(8), width=dp(0))
        self.actions.bind(minimum_width=self.actions.setter("width"))
        self.add_widget(self.actions)
        self._sync()

    def set_title(self, title: str, subtitle: str = "") -> None:
        self._title.text = title
        self._subtitle.text = subtitle

    def set_actions(self, widgets: Iterable[Widget]) -> None:
        self.actions.clear_widgets()
        for widget in widgets:
            self.actions.add_widget(vcenter(widget))

    def _sync(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._line.points = [self.x, self.y, self.right, self.y]


class StatCard(Card):
    def __init__(self, label: str, value: str, hint: str = "", *, icon: str = "grid",
                 accent: str = theme.PRIMARY, accent_bg: str = theme.PRIMARY_SOFT, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", dp(16))
        kwargs.setdefault("spacing", dp(2))
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(104))
        super().__init__(**kwargs)

        top = BoxLayout(size_hint_y=None, height=dp(26), spacing=dp(8))
        chip = BoxLayout(size_hint=(None, None), size=(dp(26), dp(26)), padding=dp(5))
        chip.bg = accent_bg
        with chip.canvas.before:
            Color(*hx(accent_bg))
            rect = RoundedRectangle(radius=[dp(8)])
        chip.bind(pos=lambda inst, _v: setattr(rect, "pos", inst.pos),
                  size=lambda inst, _v: setattr(rect, "size", inst.size))
        rect.pos, rect.size = chip.pos, chip.size
        chip.add_widget(Icon(name=icon, color=hx(accent), stroke=2.2))
        top.add_widget(chip)
        top.add_widget(text(label, size=theme.SIZE_SM, color=theme.MUTED))
        self.add_widget(top)

        self.add_widget(text(value, size=theme.SIZE_2XL, color=theme.INK, bold=True,
                             size_hint_y=None, height=dp(34)))
        self.add_widget(text(hint, size=theme.SIZE_XS + 0.5, color=theme.FAINT,
                             size_hint_y=None, height=dp(15)))


class EmptyState(BoxLayout):
    def __init__(self, title: str, subtitle: str = "", *, icon: str = "file",
                 action: Widget | None = None, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("spacing", dp(6))
        kwargs.setdefault("padding", (dp(24), dp(28)))
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self.size_hint_y = None

        circle = BoxLayout(size_hint=(None, None), size=(dp(52), dp(52)),
                           pos_hint={"center_x": 0.5}, padding=dp(14))
        with circle.canvas.before:
            Color(*hx(theme.SURFACE_ALT))
            rect = RoundedRectangle(radius=[dp(26)])
        circle.bind(pos=lambda inst, _v: setattr(rect, "pos", inst.pos),
                    size=lambda inst, _v: setattr(rect, "size", inst.size))
        rect.pos, rect.size = circle.pos, circle.size
        icon_widget = Icon(name=icon, color=hx(theme.FAINT), stroke=2.0)
        circle.add_widget(icon_widget)
        self.add_widget(circle)
        self.add_widget(text(title, size=theme.SIZE_MD, color=theme.INK, bold=True,
                             halign="center", size_hint_y=None, height=dp(24)))
        if subtitle:
            message = WrapLabel(text=subtitle, font_size=dp(theme.SIZE_SM + 0.5),
                                color=hx(theme.MUTED), halign="center")
            message.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))
            self.add_widget(message)
        if action is not None:
            wrapper = BoxLayout(size_hint=(None, None), height=dp(action.height),
                                width=dp(200), pos_hint={"center_x": 0.5})
            wrapper.add_widget(action)
            self.add_widget(VSpace(6))
            self.add_widget(wrapper)
        self.bind(minimum_height=self.setter("height"))


class SectionHeader(BoxLayout):
    def __init__(self, title: str, subtitle: str = "", **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(36))
        super().__init__(**kwargs)
        box = BoxLayout(orientation="vertical", spacing=dp(1))
        box.add_widget(text(title, size=theme.SIZE_MD, color=theme.INK, bold=True))
        if subtitle:
            box.add_widget(text(subtitle, size=theme.SIZE_XS + 0.5, color=theme.FAINT))
        self.add_widget(box)


class LiveDot(Widget):
    color = ColorProperty(theme.SUCCESS)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(8), dp(8)))
        super().__init__(**kwargs)
        with self.canvas:
            self._color = Color(*hx(self.color))
            self._dot = Ellipse()
        self.bind(pos=self._sync, size=self._sync, color=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self._dot.pos = self.pos
        self._dot.size = self.size
        self._color.rgba = hx(self.color)


class NavItem(ButtonBehavior, BoxLayout):
    label = StringProperty("")
    icon_name = StringProperty("grid")
    active = BooleanProperty(False)
    badge_text = StringProperty("")

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(44))
        kwargs.setdefault("padding", (dp(12), 0))
        kwargs.setdefault("spacing", dp(10))
        super().__init__(**kwargs)
        self._icon = Icon(name=self.icon_name, size_hint=(None, None), size=(dp(18), dp(18)),
                          color=hx(theme.MUTED), stroke=2.0)
        self.add_widget(vcenter(self._icon))
        self._label = text(self.label, size=theme.SIZE_BASE, color=theme.MUTED)
        self.add_widget(self._label)
        self._badge = Label(text=self.badge_text, font_size=dp(10), bold=True,
                            color=hx(theme.WHITE), size_hint=(None, None), size=(dp(0), dp(18)))
        self.add_widget(vcenter(self._badge))

        with self.canvas.before:
            self._bg_color = Color(*hx(theme.NAVY_RAISED, 0))
            self._bg_rect = RoundedRectangle(radius=[dp(8)])
            self._bar_color = Color(*hx(theme.PRIMARY, 0))
            self._bar = RoundedRectangle(radius=[dp(2)])
        self.bind(pos=self._sync, size=self._sync, active=self._sync, label=self._sync_text,
                  icon_name=self._sync_text, state=self._sync)
        self._sync_text()

    def _sync_text(self, *_args) -> None:
        self._label.text = self.label
        self._icon.name = self.icon_name
        self._sync()

    def _sync(self, *_args) -> None:
        active = self.active
        bg = theme.PRIMARY_SOFT if (active or self.state == "down") else theme.SURFACE
        self._bg_color.rgba = hx(bg, 1.0 if (active or self.state == "down") else 0.0)
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._bg_rect.radius = [dp(8)]
        self._bar_color.rgba = hx(theme.PRIMARY, 1.0 if active else 0.0)
        self._bar.pos = (self.x - dp(1), self.y + dp(9))
        self._bar.size = (dp(3), self.height - dp(18))
        self._label.color = hx(theme.PRIMARY if active else theme.MUTED)
        self._label.bold = active
        self._icon.color = hx(theme.PRIMARY if active else theme.MUTED)
        self._badge.color = hx(theme.WHITE, 1.0 if self.badge_text else 0.0)


class Sidebar(BoxLayout):
    def __init__(self, *, brand: str, role: str, items: Sequence[tuple[str, str, str]],
                 on_select: Callable[[str], None], **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_x", None)
        kwargs.setdefault("width", dp(theme.SIDEBAR_WIDTH))
        kwargs.setdefault("padding", (dp(12), dp(20), dp(12), dp(16)))
        kwargs.setdefault("spacing", dp(4))
        super().__init__(**kwargs)
        self.bg = theme.SURFACE
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle()
            self._side_color = Color(*hx(theme.BORDER))
            self._side = Line(width=1)
        self.bind(pos=self._sync, size=self._sync)

        self._on_select = on_select
        self.items: dict[str, NavItem] = {}

        # brand block
        brand_box = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10), padding=(dp(4), 0))
        mark = BoxLayout(size_hint=(None, None), size=(dp(38), dp(38)), padding=dp(6))
        with mark.canvas.before:
            Color(*hx(theme.PRIMARY))
            mark_rect = RoundedRectangle(radius=[dp(10)])
        mark.bind(pos=lambda inst, _v: setattr(mark_rect, "pos", inst.pos),
                  size=lambda inst, _v: setattr(mark_rect, "size", inst.size))
        mark_rect.pos, mark_rect.size = mark.pos, mark.size
        mark.add_widget(Label(text="AUB", font_size=dp(11), bold=True, color=hx(theme.WHITE)))
        brand_box.add_widget(mark)
        brand_text = BoxLayout(orientation="vertical", spacing=0)
        brand_text.add_widget(text(brand, size=theme.SIZE_MD, color=theme.INK, bold=True))
        brand_text.add_widget(text("Class Routine Manager", size=theme.SIZE_XS, color=theme.MUTED))
        brand_box.add_widget(brand_text)
        self.add_widget(brand_box)

        self.add_widget(VSpace(18))
        self.add_widget(text(role.upper(), size=dp(9.5), color=hx(theme.FAINT), bold=True,
                             size_hint_y=None, height=dp(18), padding=(dp(10), 0)))
        self.add_widget(VSpace(6))

        for key, label_value, icon_value in items:
            item = NavItem(label=label_value, icon_name=icon_value)
            item.bind(on_release=lambda inst: self._select(inst))
            item._key = key  # type: ignore[attr-defined]
            self.items[key] = item
            self.add_widget(item)

        self.add_widget(Widget())

        self.footer = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self._footer_note = text("", size=dp(9.5), color=hx(theme.MUTED), halign="left")
        self.footer.add_widget(self._footer_note)
        self.add_widget(self.footer)
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def _select(self, item: NavItem) -> None:
        self._on_select(item._key)  # type: ignore[attr-defined]

    def set_active(self, key: str) -> None:
        for item_key, item in self.items.items():
            item.active = item_key == key

    def set_footer_note(self, message: str) -> None:
        self._footer_note.text = message

    def _sync(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._side.points = [self.right, self.y, self.right, self.top]
        self._side_color.rgba = hx(theme.BORDER)


class CompactSelect(ButtonBehaviorBox):
    """Toolbar-sized dropdown trigger (no visible label)."""

    options = ListProperty([])
    value = StringProperty("")
    placeholder = StringProperty("Select")
    on_change = ObjectProperty(None, allownone=True)
    min_width = NumericProperty(200)

    def __init__(self, options=None, value: str = "", placeholder: str = "Select", **kwargs) -> None:
        kwargs.setdefault("height", dp(theme.INPUT_HEIGHT))
        super().__init__(**kwargs)
        self.size_hint = (None, 1)
        self.width = dp(self.min_width)
        self.placeholder = placeholder
        if options:
            self.options = list(options)
        self.value = value
        self.bind(on_release=lambda *_: self.open(), value=self._sync_value,
                  options=self._sync_value, placeholder=self._sync_value)
        self._sync_value()

    def set_options(self, options: Sequence[tuple[str, str]], value: str | None = None) -> None:
        self.options = list(options)
        if value is not None:
            self.value = value
        elif self.value and all(item[0] != self.value for item in self.options):
            self.value = ""

    def _label(self) -> str:
        for option_value, label in self.options:
            if option_value == self.value:
                return label
        return ""

    def _sync_value(self, *_args) -> None:
        label = self._label()
        self.set_content(label or self.placeholder, bool(label))

    def open(self) -> None:
        if not self.options:
            return
        from .modals import PickerModal

        PickerModal(title=self.placeholder, options=list(self.options),
                    selected=self.value, on_pick=self._pick).open()

    def _pick(self, value: str) -> None:
        self.value = value
        if callable(self.on_change):
            self.on_change(value)


class SegmentedControl(BoxLayout):
    """Row of mutually exclusive pill buttons used for filters."""

    value = StringProperty("")
    on_change = ObjectProperty(None, allownone=True)
    options = ListProperty([])
    compact = BooleanProperty(False)

    def __init__(self, options=None, value: str = "", **kwargs) -> None:
        kwargs.setdefault("size_hint", (None, 1))
        kwargs.setdefault("spacing", dp(6))
        super().__init__(**kwargs)
        self._options: list[tuple[str, str]] = list(options or [])
        self._buttons: dict[str, AppButton] = {}
        self._initial = value
        self.bind(pos=self._sync_height)
        self._build()

    def _build(self) -> None:
        self.clear_widgets()
        self._buttons.clear()
        for option_value, label in self._options:
            button = AppButton(
                text=label,
                variant="primary" if option_value == self._initial else "secondary",
                small=not self.compact,
            )
            button.height = dp(32 if self.compact else 34)
            button.size_hint_x = 1
            button.width = dp(10)
            button.label_bold = True
            button.bind(on_release=lambda _inst, v=option_value: self._select(v))
            self._buttons[option_value] = button
            self.add_widget(button)
        self.height = dp(32 if self.compact else 34)
        self.value = self._initial

    def _sync_height(self, *_args) -> None:
        self.height = dp(32 if self.compact else 34)

    def _select(self, value: str) -> None:
        if value == self.value:
            return
        self.value = value
        for option_value, button in self._buttons.items():
            button.variant = "primary" if option_value == value else "secondary"
        if callable(self.on_change):
            self.on_change(value)

    def set_value(self, value: str) -> None:
        self.value = value
        for option_value, button in self._buttons.items():
            button.variant = "primary" if option_value == value else "secondary"


class BrandMark(BoxLayout):
    """Blue rounded square with the AUB wordmark."""

    def __init__(self, size: float = 44, **kwargs) -> None:
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(size), dp(size)))
        kwargs.setdefault("padding", dp(8))
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(*hx(theme.PRIMARY))
            rect = RoundedRectangle(radius=[dp(size * 0.28)])
        self.bind(pos=lambda inst, _v: setattr(rect, "pos", inst.pos),
                  size=lambda inst, _v: setattr(rect, "size", inst.size))
        rect.pos, rect.size = self.pos, self.size
        self.add_widget(Label(text="AUB", font_size=dp(size * 0.28), bold=True,
                              color=hx(theme.WHITE)))


# ---------------------------------------------------------------------------- toast
class Toast(BoxLayout):
    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("orientation", "horizontal")
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("padding", (dp(16), 0, dp(10), 0))
        kwargs.setdefault("spacing", dp(10))
        kwargs.setdefault("height", dp(46))
        super().__init__(**kwargs)
        self.opacity = 0
        self.bg = theme.NAVY
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.NAVY))
            self._rect = RoundedRectangle(radius=[dp(10)])
            self._accent_color = Color(*hx(theme.SUCCESS))
            self._accent = RoundedRectangle(radius=[dp(5)])
        self.bind(pos=self._sync, size=self._sync)

        self._dot = LiveDot(color=theme.SUCCESS)
        self.add_widget(self._dot)
        self._label = text("", size=theme.SIZE_SM, color=theme.WHITE, shorten=True)
        self.add_widget(self._label)
        self._action = AppButton(text="Open", variant="inverse", small=True, height=dp(30))
        self._action.width = dp(64)
        self._action.opacity = 0
        self._action.disabled = True
        self._action.bind(on_release=lambda *_: self._run_action())
        self.add_widget(self._action)

        self._timer = None
        self._callback: Callable[[], None] | None = None

    def _sync(self, *_args) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._rect.radius = [dp(10)]
        self._accent.pos = (self.x, self.y + dp(10))
        self._accent.size = (dp(3), self.height - dp(20))
        self._accent_color.rgba = hx(getattr(self, "_accent_color_value", theme.SUCCESS))

    def _run_action(self) -> None:
        callback = self._callback
        self.hide()
        if callable(callback):
            callback()

    def show(self, message: str, *, kind: str = "success",
             action_label: str = "", action: Callable[[], None] | None = None,
             duration: float = 4.5) -> None:
        palette = {
            "success": (theme.SUCCESS, theme.SUCCESS_SOFT),
            "info": (theme.PRIMARY, theme.PRIMARY_SOFT),
            "warning": (theme.WARNING, theme.WARNING_SOFT),
            "error": (theme.DANGER, theme.DANGER_SOFT),
        }
        accent, _ = palette.get(kind, palette["info"])
        self._accent_color_value = accent
        self._accent_color.rgba = hx(accent)
        self._dot.color = accent
        self._label.text = message
        self._label.text_size = (None, None)
        self._label.texture_update()
        text_width = self._label.texture_size[0]
        self._label.text_size = (min(text_width, dp(520)), None)
        self._label.height = dp(46)

        self._callback = action
        if action_label and callable(action):
            self._action.text = action_label
            self._action.opacity = 1
            self._action.disabled = False
            self._action.width = dp(18) + dp(7) + dp(6 * len(action_label))
        else:
            self._action.opacity = 0
            self._action.disabled = True
            self._action.width = dp(0)

        self.width = min(dp(620), max(dp(280), text_width + dp(104)))
        self.opacity = 1
        if self._timer is not None:
            self._timer.cancel()
        if duration > 0:
            self._timer = Clock.schedule_once(lambda *_: self.hide(), duration)

    def hide(self) -> None:
        self.opacity = 0
        if self.parent is not None:
            self.parent.remove_widget(self)


class ToastLayer(FloatLayout):
    """Transparent full-window overlay that hosts transient notifications."""

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("size_hint", (1, 1))
        super().__init__(**kwargs)
        self._toast: Toast | None = None
        self.bind(size=self._reposition, pos=self._reposition)

    def notify(self, message: str, **kwargs) -> None:
        if self._toast is not None:
            self._toast.hide()
        toast = Toast()
        self._toast = toast
        self.add_widget(toast)
        toast.show(message, **kwargs)
        toast.bind(width=self._reposition)
        self._reposition()

    def _reposition(self, *_args) -> None:
        if self._toast is None:
            return
        self._toast.pos = (self.center_x - self._toast.width / 2, self.y + dp(24))
