"""Shared building blocks for dashboard panels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ...services import RoutineService
from .. import theme
from ..modals import ConfirmModal
from ..widgets import Card, Divider, EllipsisLabel, EmptyState, ScrollPanel, hx, text, vcenter


@dataclass
class Column:
    title: str
    ratio: float | None = 1.0
    align: str = "left"
    width: float = 0.0


class TableRow(BoxLayout):
    zebra = BooleanProperty(False)
    last = BooleanProperty(False)

    def __init__(self, columns: Sequence[Column], cells: Sequence[Widget | str], *,
                 height: float = 56, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(height))
        kwargs.setdefault("padding", (dp(14), 0))
        kwargs.setdefault("spacing", dp(8))
        super().__init__(**kwargs)
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE_ALT, 0))
            self._bg_rect = RoundedRectangle()
            self._line_color = Color(*hx(theme.BORDER))
            self._line = Line(width=1)
        self.bind(pos=self._sync, size=self._sync, zebra=self._sync, last=self._sync)

        for column, cell in zip(columns, cells):
            container = BoxLayout(size_hint_y=1)
            if column.ratio is None:
                container.size_hint_x = None
                container.width = dp(column.width)
            else:
                container.size_hint_x = column.ratio
            if isinstance(cell, str):
                label = EllipsisLabel(cell, font_size=dp(theme.SIZE_SM + 0.5),
                                      color=hx(theme.TEXT), halign=column.align)
                container.add_widget(label)
            else:
                if column.align == "right":
                    container.add_widget(Widget())
                container.add_widget(vcenter(cell))
            self.add_widget(container)
        self._sync()

    def _sync(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._bg_color.rgba = hx(theme.SURFACE_ALT if self.zebra else theme.SURFACE)
        self._line.points = [] if self.last else [self.x + dp(14), self.y, self.right - dp(14), self.y]
        self._line_color.rgba = hx(theme.BORDER)


class Table(Card):
    """Card-styled table with a fixed header and zebra rows."""

    def __init__(self, columns: Sequence[Column], *, row_height: float = 56,
                 empty_title: str = "Nothing here yet", empty_text: str = "",
                 empty_icon: str = "file", **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("padding", 0)
        kwargs.setdefault("spacing", 0)
        kwargs.setdefault("size_hint_y", None)
        super().__init__(**kwargs)
        self.columns = list(columns)
        self.row_height = row_height
        self.empty_title = empty_title
        self.empty_text = empty_text
        self.empty_icon = empty_icon
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))
        self.rows: list[TableRow] = []

        header = BoxLayout(size_hint_y=None, height=dp(38), padding=(dp(14), 0), spacing=dp(8))
        for column in self.columns:
            container = BoxLayout()
            if column.ratio is None:
                container.size_hint_x = None
                container.width = dp(column.width)
            else:
                container.size_hint_x = column.ratio
            label = text(column.title.upper(), size=9.5, color=theme.FAINT, bold=True,
                         halign=column.align)
            container.add_widget(label)
            header.add_widget(container)
        self.add_widget(header)
        self.add_widget(Divider())

        self._rows_box = BoxLayout(orientation="vertical", size_hint_y=None)
        self._rows_box.bind(minimum_height=self._rows_box.setter("height"))
        self.add_widget(self._rows_box)
        self._empty: EmptyState | None = None

    def set_rows(self, rows: Sequence[Sequence[Widget | str]], *, cell_height: float | None = None) -> None:
        self._rows_box.clear_widgets()
        self.rows = []
        if not rows:
            self._empty = EmptyState(self.empty_title, self.empty_text, icon=self.empty_icon)
            self._rows_box.add_widget(self._empty)
            return
        self._empty = None
        for index, cells in enumerate(rows):
            row = TableRow(self.columns, cells, height=cell_height or self.row_height,
                           zebra=index % 2 == 1, last=index == len(rows) - 1)
            self.rows.append(row)
            self._rows_box.add_widget(row)


def toolbar(*widgets: Widget, height: float = 46, spacing: float = 10) -> BoxLayout:
    bar = BoxLayout(size_hint_y=None, height=dp(height), spacing=dp(spacing))
    for widget in widgets:
        bar.add_widget(widget)
    return bar


def legend_chip(color: str, label: str) -> BoxLayout:
    box = BoxLayout(size_hint=(None, None), spacing=dp(6), width=dp(24 + 7 * len(label)))
    box.height = dp(16)
    dot = Widget(size_hint=(None, None), size=(dp(8), dp(8)))
    with dot.canvas:
        Color(*hx(color))
        rect = RoundedRectangle(radius=[dp(2)])
    dot.bind(pos=lambda inst, _v: setattr(rect, "pos", inst.pos),
             size=lambda inst, _v: setattr(rect, "size", inst.size))
    rect.pos, rect.size = dot.pos, dot.size
    box.add_widget(dot)
    box.add_widget(text(label, size=10, color=theme.MUTED))
    return box


def row_actions(*buttons: Widget, width: float = 118) -> BoxLayout:
    box = BoxLayout(size_hint=(None, 1), width=dp(width), spacing=dp(4))
    box.add_widget(Widget())
    for button in buttons:
        box.add_widget(vcenter(button))
    return box


class Panel(BoxLayout):
    """Base class for a dashboard content panel."""

    def __init__(self, dashboard, **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        super().__init__(**kwargs)

        self.dashboard = dashboard
        self.app = dashboard.app
        self.service: RoutineService = dashboard.service
        self.content = ScrollPanel()
        self.add_widget(self.content)

    # ------------------------------------------------------------------ helpers
    def can(self, permission: str) -> bool:
        return self.service.can(getattr(self.app, "current_user", None), permission)

    def notify(self, message: str, kind: str = "success", **kwargs) -> None:
        self.app.notify(message, kind=kind, **kwargs)

    def confirm(self, title: str, message: str, on_confirm: Callable[[], None],
                label: str = "Delete") -> None:
        ConfirmModal(title=title, message=message, confirm_label=label,
                     on_confirm=on_confirm).open()

    def reload(self) -> None:
        self.dashboard.rebuild()

    def refresh_data(self) -> None:
        self.dashboard.rebuild()

    def on_tick(self) -> None:
        """Called by the dashboard every 30 seconds while visible."""

    def add(self, widget: Widget) -> Widget:
        self.content.content.add_widget(widget)
        return widget

    def title_block(self, title: str, subtitle: str, actions: Iterable[Widget] = ()) -> BoxLayout:
        box = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        titles = BoxLayout(orientation="vertical", spacing=0)
        titles.add_widget(text(title, size=theme.SIZE_MD + 1, color=theme.INK, bold=True))
        if subtitle:
            titles.add_widget(text(subtitle, size=theme.SIZE_XS + 0.5, color=theme.FAINT))
        box.add_widget(titles)
        for action in actions:
            box.add_widget(action)
        return box
