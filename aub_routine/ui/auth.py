"""Login and first-run administrator setup screens."""

from __future__ import annotations

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from .. import config
from ..services import ValidationError
from . import theme
from .icons import Icon
from .widgets import AppButton, BrandMark, Card, TextField, hx, text


class _AuthCard(Card):
    """Centred light card used by both auth screens."""

    def __init__(self, *, width: float = 430, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", dp(30))
        kwargs.setdefault("spacing", dp(14))
        kwargs.setdefault("size_hint", (None, None))
        super().__init__(**kwargs)
        self.size = (dp(width), self.minimum_height)
        self.bind(minimum_height=self.setter("height"))


class LoginScreen(Screen):
    def __init__(self, app, **kwargs) -> None:
        kwargs.setdefault("name", "login")
        super().__init__(**kwargs)
        self.app = app
        self._build()

    def apply_theme(self) -> None:
        self.clear_widgets()
        self._build()

    def _build(self) -> None:
        root = FloatLayout()
        self.add_widget(root)
        with root.canvas.before:
            Color(*hx(theme.BG))
            bg = Rectangle()
        root.bind(pos=lambda *_: setattr(bg, "pos", root.pos),
                  size=lambda *_: setattr(bg, "size", root.size))
        bg.pos, bg.size = root.pos, root.size

        card = _AuthCard()
        card.pos_hint = {"center_x": 0.5, "center_y": 0.55}
        root.add_widget(card)

        card.add_widget(BrandMark(52))
        card.add_widget(text(config.APP_NAME, size=theme.SIZE_XL, color=theme.INK,
                             bold=True, size_hint_y=None, height=dp(30)))
        card.add_widget(text(f"{config.UNIVERSITY} · {config.DEPARTMENT}",
                             size=theme.SIZE_SM, color=theme.MUTED,
                             size_hint_y=None, height=dp(20)))

        self.username = TextField(label="Username", placeholder="e.g. coordinator",
                                  required=True, value="")
        self.password = TextField(label="Password", placeholder="Your password",
                                  required=True, value="")
        self.password.input.password = True
        card.add_widget(self.username)
        card.add_widget(self.password)

        # show/hide toggle
        toggle_row = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
        self._show_btn = AppButton(text="Show", variant="ghost", small=True,
                                   width=dp(64), height=dp(24))
        self._show_btn.size_hint_y = None
        self._show_btn.bind(on_release=lambda *_: self._toggle_password())
        toggle_row.add_widget(self._show_btn)
        toggle_row.add_widget(Widget())
        card.add_widget(toggle_row)

        self._error = text("", size=theme.SIZE_SM, color=theme.DANGER,
                           size_hint_y=None, height=dp(18))
        card.add_widget(self._error)

        sign_in = AppButton(text="Sign in", variant="primary", width=dp(0))
        sign_in.size_hint_x = 1
        sign_in.height = dp(44)
        sign_in.bind(on_release=lambda *_: self._submit())
        card.add_widget(sign_in)
        card.add_widget(text("Forgot your password? Ask an administrator to reset it.",
                             size=theme.SIZE_XS, color=theme.FAINT,
                             halign="center", size_hint_y=None, height=dp(16)))

        self.password.input.bind(on_text_validate=lambda *_: self._submit())
        Clock.schedule_once(lambda *_: self.username.focus(), 0.3)

        theme_btn = AppButton(text=f"Theme: {theme.mode_label()}", variant="ghost",
                              small=True, width=dp(110), height=dp(30))
        theme_btn.size_hint_x = None
        theme_btn.bind(on_release=lambda *_: self.app.cycle_theme())
        card.add_widget(theme_btn)

    def _toggle_password(self) -> None:
        visible = not self.password.input.password
        self.password.input.password = visible
        self._show_btn.text = "Hide" if visible else "Show"

    def _submit(self) -> None:
        username = (self.username.value or "").strip()
        password = self.password.value or ""
        self._error.text = ""
        if not username or not password:
            self._error.text = "Enter your username and password."
            return
        user = self.app.service.login(username, password)
        if user is None:
            self._error.text = "Invalid username or password."
            return
        self.app.login(user)


class SetupScreen(Screen):
    """First-run wizard: creates the initial administrator account."""

    def __init__(self, app, **kwargs) -> None:
        kwargs.setdefault("name", "setup")
        super().__init__(**kwargs)
        self.app = app
        self._build()

    def apply_theme(self) -> None:
        self.clear_widgets()
        self._build()

    def _build(self) -> None:
        root = FloatLayout()
        self.add_widget(root)
        with root.canvas.before:
            Color(*hx(theme.BG))
            bg = Rectangle()
        root.bind(pos=lambda *_: setattr(bg, "pos", root.pos),
                  size=lambda *_: setattr(bg, "size", root.size))
        bg.pos, bg.size = root.pos, root.size

        card = _AuthCard(width=460)
        card.pos_hint = {"center_x": 0.5, "center_y": 0.55}
        root.add_widget(card)

        card.add_widget(BrandMark(52))
        card.add_widget(text("Set up the administrator", size=theme.SIZE_XL,
                             color=theme.INK, bold=True, size_hint_y=None, height=dp(30)))
        card.add_widget(text(
            "No administrator account exists yet. Create the first one to manage "
            "users, departments and the routine. This account can reset any other "
            "user's password later.",
            size=theme.SIZE_SM, color=theme.MUTED, size_hint_y=None, height=dp(40)))

        self.username = TextField(label="Admin username", placeholder="e.g. admin",
                                  required=True, value="")
        self.password = TextField(label="Password", placeholder="Min. 10 chars, letter + digit",
                                  required=True, value="")
        self.password.input.password = True
        self.confirm = TextField(label="Confirm password", placeholder="Repeat password",
                                 required=True, value="")
        self.confirm.input.password = True
        card.add_widget(self.username)
        card.add_widget(self.password)
        card.add_widget(self.confirm)

        self._error = text("", size=theme.SIZE_SM, color=theme.DANGER,
                           size_hint_y=None, height=dp(18))
        card.add_widget(self._error)

        create = AppButton(text="Create administrator", variant="primary",
                           width=dp(0))
        create.size_hint_x = 1
        create.height = dp(44)
        create.bind(on_release=lambda *_: self._submit())
        card.add_widget(create)

        theme_btn = AppButton(text=f"Theme: {theme.mode_label()}", variant="ghost",
                              small=True, width=dp(110), height=dp(30))
        theme_btn.size_hint_x = None
        theme_btn.bind(on_release=lambda *_: self.app.cycle_theme())
        card.add_widget(theme_btn)

    def _submit(self) -> None:
        username = (self.username.value or "").strip()
        password = self.password.value or ""
        confirm = self.confirm.value or ""
        self._error.text = ""
        if not username or not password or not confirm:
            self._error.text = "Fill in every field."
            return
        if password != confirm:
            self._error.text = "Passwords do not match."
            return
        try:
            user = self.app.service.setup_admin(username, password)
        except ValidationError as exc:
            self._error.text = exc.message
            return
        except Exception as exc:  # noqa: BLE001
            self._error.text = str(exc)
            return
        self.app.login(user)
