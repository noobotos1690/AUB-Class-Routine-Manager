"""Modal dialogs: pickers, schema-driven forms and confirmations."""

from __future__ import annotations

from typing import Callable, Sequence

from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ..services import ValidationError
from . import theme
from .icons import Icon
from .widgets import AppButton, Divider, SelectField, TextField, VSpace, hx, text


class BaseModal(ModalView):
    """Full-window scrim with a centred card."""

    def __init__(self, *, title: str, subtitle: str = "", width: float = 600,
                 height: float = 520, dismissible: bool = True, **kwargs) -> None:
        kwargs.setdefault("size_hint", (1, 1))
        kwargs.setdefault("auto_dismiss", False)
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        super().__init__(**kwargs)
        self.dismissible = dismissible
        self._esc_bound = False

        with self.canvas.before:
            Color(0.02, 0.04, 0.09, 0.55)
            self._scrim = RoundedRectangle()
        self.bind(pos=self._sync_scrim, size=self._sync_scrim)

        max_height = max(dp(360), Window.height - dp(90))
        card_height = min(dp(height), max_height)

        self.card = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            size=(dp(width), card_height),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        with self.card.canvas.before:
            self._card_color = Color(*hx(theme.SURFACE))
            self._card_bg = RoundedRectangle(radius=[dp(theme.RADIUS_LG)])
            self._card_line_color = Color(*hx(theme.BORDER))
            self._card_line = Line(width=dp(1))
        self.card.bind(pos=self._sync_card, size=self._sync_card)

        # header
        header = BoxLayout(size_hint_y=None, height=dp(74), padding=(dp(24), dp(18), dp(18), dp(8)),
                           spacing=dp(10))
        title_box = BoxLayout(orientation="vertical", spacing=dp(2))
        title_box.add_widget(text(title, size=theme.SIZE_XL, color=theme.INK, bold=True,
                                  size_hint_y=None, height=dp(26)))
        if subtitle:
            title_box.add_widget(text(subtitle, size=theme.SIZE_SM, color=theme.MUTED,
                                      size_hint_y=None, height=dp(18),
                                      shorten=True))
        header.add_widget(title_box)
        close = AppButton(text="", icon_name="close", variant="ghost", width=dp(34), height=dp(34))
        close.bind(on_release=lambda *_: self.cancel())
        header.add_widget(close)
        self.card.add_widget(header)
        self.card.add_widget(Divider())

        # body
        self.body = BoxLayout(orientation="vertical", padding=(dp(24), dp(16), dp(24), dp(16)))
        self.card.add_widget(self.body)

        self.card.add_widget(Divider())
        self.footer = BoxLayout(size_hint_y=None, height=dp(64), spacing=dp(8),
                                padding=(dp(24), dp(12), dp(24), dp(14)))
        self.card.add_widget(self.footer)

        self.add_widget(self.card)
        self.bind(on_open=self._on_open, on_dismiss=self._on_dismiss)
        self._sync_scrim()
        self._sync_card()

    # ------------------------------------------------------------------ lifecycle
    def _on_open(self, *_args) -> None:
        if not self._esc_bound:
            Window.bind(on_key_down=self._on_key_down)
            self._esc_bound = True

    def _on_dismiss(self, *_args) -> None:
        if self._esc_bound:
            Window.unbind(on_key_down=self._on_key_down)
            self._esc_bound = False

    def _on_key_down(self, _window, key, *_args) -> bool:
        if key == 27:
            self.cancel()
            return True
        return False

    def cancel(self) -> None:
        if self.dismissible:
            self.dismiss()

    # -------------------------------------------------------------------- layout
    def _sync_scrim(self, *_args) -> None:
        self._scrim.pos = self.pos
        self._scrim.size = self.size

    def _sync_card(self, *_args) -> None:
        radius = dp(theme.RADIUS_LG)
        self._card_bg.pos = self.card.pos
        self._card_bg.size = self.card.size
        self._card_bg.radius = [radius]
        self._card_line.rounded_rectangle = (
            self.card.x, self.card.y, self.card.width, self.card.height, radius
        )


class PickerModal(BaseModal):
    """Scrollable single-choice list used by every select field."""

    def __init__(self, *, title: str, options: Sequence[tuple[str, str]], selected: str,
                 on_pick: Callable[[str], None], **kwargs) -> None:
        row_height = 42
        height = min(182 + len(options) * row_height, 600)
        kwargs.setdefault("width", 470)
        kwargs.setdefault("height", height)
        super().__init__(title=title, subtitle="Choose one option", **kwargs)
        self.auto_dismiss = True
        self._options = list(options)
        self._on_pick = on_pick
        self._rows: list[Widget] = []

        if len(self._options) > 8:
            search = TextField(placeholder="Search options", height=dp(70))
            search.height = dp(70)
            search.bind(value=self._filter)
            self.body.add_widget(search)
            self.body.add_widget(VSpace(8))

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(6))
        self._list = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        self._list.bind(minimum_height=self._list.setter("height"))
        scroll.add_widget(self._list)
        self.body.add_widget(scroll)

        for value, label in self._options:
            self._add_row(value, label, value == selected)

        cancel = AppButton(text="Cancel", variant="secondary", width=dp(100))
        cancel.bind(on_release=lambda *_: self.dismiss())
        self.footer.add_widget(Widget())
        self.footer.add_widget(cancel)

        self._selected = selected
        self._list.bind(minimum_height=self._list.setter("height"))

    def _add_row(self, value: str, label: str, selected: bool) -> None:
        row = PickerRow(label=label, selected=selected)
        row.bind(on_release=lambda *_: self._pick(value))
        row._value = value  # type: ignore[attr-defined]
        self._list.add_widget(row)
        self._rows.append(row)

    def _pick(self, value: str) -> None:
        self.dismiss()
        self._on_pick(value)

    def _filter(self, _instance, query: str) -> None:
        needle = query.strip().casefold()
        self._list.clear_widgets()
        for value, label in self._options:
            if needle and needle not in label.casefold() and needle not in value.casefold():
                continue
            self._add_row(value, label, value == self._selected)


class PickerRow(ButtonBehavior, BoxLayout):
    selected = BooleanProperty(False)
    label = StringProperty("")

    def __init__(self, *, label: str, selected: bool, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(42))
        kwargs.setdefault("padding", (dp(12), 0))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(**kwargs)
        self.label = label
        self.selected = selected
        self.add_widget(text(label, size=theme.SIZE_BASE - 0.5, color=theme.TEXT, shorten=True))
        self._check = Icon(name="check", size_hint=(None, None), size=(dp(16), dp(16)),
                           color=hx(theme.PRIMARY), stroke=2.4)
        self._check.opacity = 1 if selected else 0
        self.add_widget(self._check)
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.PRIMARY_SOFT, 1 if selected else 0))
            self._bg_rect = RoundedRectangle(radius=[dp(8)])
        self.bind(pos=self._sync, size=self._sync, state=self._sync, selected=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        radius = dp(8)
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._bg_rect.radius = [radius]
        active = self.selected or self.state == "down"
        self._bg_color.rgba = hx(theme.PRIMARY_SOFT if active else theme.SURFACE)
        self._check.opacity = 1 if self.selected else 0


class FormModal(BaseModal):
    """Form built from a small schema; validation errors stay in the dialog."""

    def __init__(
        self,
        *,
        title: str,
        subtitle: str = "",
        fields: Sequence[dict],
        rows: Sequence[Sequence[str]],
        on_submit: Callable[[dict[str, str]], None],
        submit_label: str = "Save",
        width: float = 620,
        height: float = 540,
        danger: tuple[str, Callable[[], None]] | None = None,
        **kwargs,
    ) -> None:
        super().__init__(title=title, subtitle=subtitle, width=width, height=height, **kwargs)
        self._on_submit = on_submit
        self._widgets: dict[str, Widget] = {}
        self._fields = list(fields)

        self._banner = Label(
            text="",
            size_hint_y=None,
            height=dp(0),
            font_size=dp(theme.SIZE_SM),
            color=hx(theme.DANGER),
            halign="left",
            valign="middle",
            padding=(dp(10), dp(6)),
            opacity=0,
        )
        self._banner.bind(width=lambda inst, width: setattr(inst, "text_size", (width - dp(20), None)))
        with self._banner.canvas.before:
            self._banner_color = Color(*hx(theme.DANGER_SOFT))
            self._banner_bg = RoundedRectangle(radius=[dp(8)])
        self._banner.bind(pos=self._sync_banner, size=self._sync_banner)
        self.body.add_widget(self._banner)

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(6))
        self._form = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        self._form.bind(minimum_height=self._form.setter("height"))
        scroll.add_widget(self._form)
        self.body.add_widget(scroll)

        by_key = {field["key"]: field for field in fields}
        for row in rows:
            row_box = BoxLayout(size_hint_y=None, spacing=dp(14))
            row_box.bind(minimum_height=row_box.setter("height"))
            tallest = 0
            for key in row:
                spec = by_key.get(key)
                if spec is None:
                    continue
                widget = self._build_field(spec)
                widget.size_hint_x = 1
                row_box.add_widget(widget)
                self._widgets[key] = widget
                tallest = max(tallest, widget.height)
            row_box.height = tallest
            self._form.add_widget(row_box)

        if danger:
            label, callback = danger
            delete = AppButton(text=label, variant="danger", width=dp(96))
            delete.bind(on_release=lambda *_: self._danger(callback))
            self.footer.add_widget(delete)
        else:
            self.footer.add_widget(Widget())

        cancel = AppButton(text="Cancel", variant="secondary", width=dp(96))
        cancel.bind(on_release=lambda *_: self.cancel())
        submit = AppButton(text=submit_label, variant="primary", width=dp(128))
        submit.bind(on_release=lambda *_: self.submit())
        self.footer.add_widget(cancel)
        self.footer.add_widget(submit)

    # ------------------------------------------------------------------- fields
    def _build_field(self, spec: dict) -> Widget:
        kind = spec.get("type", "text")
        if kind == "checkbox":
            widget = CheckField(label=spec.get("label", ""), value=bool(spec.get("value")))
            return widget
        if kind == "select":
            widget = SelectField(
                label=spec.get("label", ""),
                placeholder=spec.get("placeholder", "Choose an option"),
                hint=spec.get("hint", ""),
                required=spec.get("required", False),
                height=dp(96),
            )
            widget.set_options(spec.get("options", []), spec.get("value", ""))
            return widget
        widget = TextField(
            label=spec.get("label", ""),
            placeholder=spec.get("placeholder", ""),
            hint=spec.get("hint", ""),
            required=spec.get("required", False),
            multiline=spec.get("multiline", False),
            value=spec.get("value", ""),
        )
        if spec.get("multiline"):
            widget.height = dp(148)
            widget.input.height = dp(92)
        return widget

    def widget(self, key: str) -> Widget | None:
        return self._widgets.get(key)

    def set_value(self, key: str, value: str) -> None:
        widget = self._widgets.get(key)
        if widget is not None:
            widget.value = value

    def values(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for key, widget in self._widgets.items():
            result[key] = (widget.value or "").strip()
        return result

    # --------------------------------------------------------------------- flow
    def _sync_banner(self, *_args) -> None:
        self._banner_bg.pos = self._banner.pos
        self._banner_bg.size = self._banner.size
        self._banner_bg.radius = [dp(8)]

    def show_error(self, message: str, field_name: str | None = None) -> None:
        if field_name and field_name in self._widgets:
            self._widgets[field_name].set_error(message)
        self._banner.text = message
        self._banner.height = dp(38)
        self._banner.opacity = 1

    def clear_error(self) -> None:
        self._banner.height = dp(0)
        self._banner.opacity = 0
        for widget in self._widgets.values():
            widget.set_error("")

    def submit(self) -> None:
        self.clear_error()
        missing = []
        for field in self._fields:
            if not field.get("required"):
                continue
            widget = self._widgets.get(field["key"])
            if widget is not None and not (widget.value or "").strip():
                widget.set_error(f"{field.get('label', 'This field')} is required.")
                missing.append(field.get("label", field["key"]))
        if missing:
            self.show_error(f"Please complete: {', '.join(missing)}.")
            return
        try:
            self._on_submit(self.values())
        except ValidationError as exc:
            self.show_error(exc.message, exc.field_name)
        except Exception as exc:  # noqa: BLE001 - surfaced in the dialog, never silent
            self.show_error(str(exc))
        else:
            self.dismiss()

    def _danger(self, callback: Callable[[], None]) -> None:
        self.dismiss()
        callback()


class CheckField(ButtonBehavior, BoxLayout):
    """Simple labelled checkbox row for permission flags."""

    value = BooleanProperty(False)
    label = StringProperty("")

    def __init__(self, *, label: str = "", value: bool = False, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(34))
        kwargs.setdefault("spacing", dp(10))
        kwargs.setdefault("padding", (dp(4), 0))
        super().__init__(**kwargs)
        self.label = label
        self.value = value
        box = BoxLayout(size_hint=(None, None), size=(dp(20), dp(20)))
        with box.canvas.before:
            self._box_color = Color(*hx(theme.SURFACE))
            self._box_rect = RoundedRectangle(radius=[dp(5)])
            self._box_line = Color(*hx(theme.BORDER_STRONG))
            self._box_border = Line(width=dp(1.2))
        box.bind(pos=lambda *_: self._sync_box(box), size=lambda *_: self._sync_box(box))
        self._check = Icon(name="check", size_hint=(None, None), size=(dp(13), dp(13)),
                           color=hx(theme.WHITE), stroke=3.0)
        self._check.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        box.add_widget(self._check)
        self.add_widget(box)
        self.add_widget(text(label, size=theme.SIZE_SM, color=theme.TEXT))
        self.bind(on_release=lambda *_: setattr(self, "value", not self.value),
                  value=self._sync, pos=lambda *_: self._sync_box(box),
                  size=lambda *_: self._sync_box(box))
        self._sync()
        self._sync_box(box)

    def _sync_box(self, box: Widget) -> None:
        radius = dp(5)
        self._box_rect.pos = box.pos
        self._box_rect.size = box.size
        self._box_rect.radius = [radius]
        self._box_border.rounded_rectangle = (
            box.x, box.y, box.width, box.height, radius)
        self._sync()

    def _sync(self, *_args) -> None:
        self._box_color.rgba = hx(theme.PRIMARY if self.value else theme.SURFACE)
        self._box_line.rgba = hx(theme.PRIMARY if self.value else theme.BORDER_STRONG)
        self._check.opacity = 1.0 if self.value else 0.0


class ConfirmModal(BaseModal):
    def __init__(self, *, title: str, message: str, confirm_label: str = "Delete",
                 on_confirm: Callable[[], None], danger: bool = True,
                 cancel_label: str = "Cancel", **kwargs) -> None:
        kwargs.setdefault("width", 460)
        kwargs.setdefault("height", 268)
        super().__init__(title=title, width=kwargs.pop("width"), height=kwargs.pop("height"), **kwargs)
        body = BoxLayout(orientation="vertical", spacing=dp(10))
        message_label = Label(
            text=message,
            font_size=dp(theme.SIZE_BASE),
            color=hx(theme.MUTED),
            halign="left",
            valign="top",
            size_hint_y=None,
            height=dp(70),
        )
        message_label.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))
        body.add_widget(message_label)
        body.add_widget(Widget())
        self.body.add_widget(body)

        cancel = AppButton(text=cancel_label, variant="secondary", width=dp(100))
        cancel.bind(on_release=lambda *_: self.dismiss())
        confirm = AppButton(text=confirm_label, variant="danger" if danger else "primary",
                            width=dp(120))
        confirm.bind(on_release=lambda *_: self._confirm(on_confirm))
        self.footer.add_widget(Widget())
        self.footer.add_widget(cancel)
        self.footer.add_widget(confirm)

    def _confirm(self, callback: Callable[[], None]) -> None:
        self.dismiss()
        callback()


class AlertModal(BaseModal):
    def __init__(self, *, title: str, message: str, **kwargs) -> None:
        kwargs.setdefault("width", 470)
        kwargs.setdefault("height", 260)
        super().__init__(title=title, width=kwargs.pop("width"), height=kwargs.pop("height"), **kwargs)
        label = Label(text=message, font_size=dp(theme.SIZE_BASE), color=hx(theme.MUTED),
                      halign="left", valign="top", size_hint_y=None, height=dp(80))
        label.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)))
        self.body.add_widget(label)
        self.body.add_widget(Widget())
        close = AppButton(text="Close", variant="primary", width=dp(100))
        close.bind(on_release=lambda *_: self.dismiss())
        self.footer.add_widget(Widget())
        self.footer.add_widget(close)
