"""Weekly timetable grid used by coordinator, teacher and student views."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Callable, Sequence

from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ColorProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from .. import config
from ..models import Session
from ..services import RoutineService, format_time
from . import theme
from .icons import Icon
from .widgets import Badge, Divider, EllipsisLabel, hx, text


def week_dates(today: date | None = None) -> dict[str, date]:
    """Return the Sunday-Thursday dates of the current (or next) academic week."""
    today = today or date.today()
    name = today.strftime("%A")
    if name in config.DAYS:
        sunday = today - timedelta(days=config.DAYS.index(name))
    else:
        sunday = today + timedelta(days=(6 - today.weekday()) % 7)
    return {day: sunday + timedelta(days=index) for index, day in enumerate(config.DAYS)}


def short_date(value: date) -> str:
    return value.strftime("%d %b")


class SessionChip(ButtonBehavior, BoxLayout):
    """One class inside a timetable cell."""

    mode = StringProperty("full")  # full | compact | micro
    accent = ColorProperty(theme.PRIMARY)
    tint = ColorProperty(theme.PRIMARY_SOFT)

    def __init__(self, session: Session, service: RoutineService, *,
                 on_press_session: Callable[[Session], None] | None = None,
                 mode: str = "full", **kwargs) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("padding", (dp(9), dp(3), dp(6), dp(3)))
        kwargs.setdefault("spacing", dp(0))
        super().__init__(**kwargs)
        self.session = session
        self.mode = mode
        accent, tint = theme.SECTION_COLORS.get(session.section, (theme.PRIMARY, theme.PRIMARY_SOFT))
        self.accent = accent
        self.tint = tint
        self.height = dp({"full": 72, "compact": 36, "micro": 22}[mode])

        with self.canvas.before:
            self._bg_color = Color(*hx(tint))
            self._bg_rect = RoundedRectangle(radius=[dp(7)])
            self._bar_color = Color(*hx(accent))
            self._bar = RoundedRectangle(radius=[dp(2)])
            self._border_color = Color(*hx(accent, 0.28))
            self._border = Line(width=dp(1))
        self.bind(pos=self._sync, size=self._sync, state=self._sync)

        title_row = BoxLayout(size_hint_y=None, height=dp(17), spacing=dp(5))
        title_row.add_widget(text(session.course_code, size=10.5 if mode == "micro" else 11.5,
                                  color=theme.INK, bold=True, shorten=True))
        if mode != "micro":
            title_row.add_widget(Badge(session.section, fg=accent, bg=tint,
                                       pad_x=4, pad_y=0, radius=4))
        self.add_widget(title_row)

        if mode == "full":
            self.add_widget(EllipsisLabel(
                service.course_title(session.course_code),
                font_size=dp(9.8), color=hx(theme.MUTED),
                size_hint_y=None, height=dp(15),
            ))
            bottom = BoxLayout(size_hint_y=None, height=dp(17), spacing=dp(4))
            teacher = EllipsisLabel(service.teacher_name(session.teacher_id), font_size=dp(9.4),
                                    color=hx(theme.TEXT))
            bottom.add_widget(teacher)
            room = Label(text=service.room_code(session.room_id), font_size=dp(9.4), bold=True,
                         color=hx(accent), size_hint=(None, None), shorten=True,
                         size=(dp(46), dp(15)))
            bottom.add_widget(room)
            self.add_widget(bottom)
            self.add_widget(Widget())
        elif mode == "compact":
            self.add_widget(EllipsisLabel(
                f"{service.room_code(session.room_id)} · {service.teacher_name(session.teacher_id)}",
                font_size=dp(9.0), color=hx(theme.MUTED),
                size_hint_y=None, height=dp(14),
            ))

        if on_press_session is not None:
            self.bind(on_release=lambda *_: on_press_session(session))
        self._sync()

    def _sync(self, *_args) -> None:
        pressed = self.state == "down"
        radius = dp(7)
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._bg_rect.radius = [radius]
        self._bg_color.rgba = hx(self.tint, 1.0 if not pressed else 0.85)
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)
        self._border_color.rgba = hx(self.accent, 0.35 if not pressed else 0.7)
        self._bar.pos = (self.x + dp(1), self.y + dp(3))
        self._bar.size = (dp(3), max(dp(4), self.height - dp(6)))
        self._bar_color.rgba = hx(self.accent)


class GridCell(ButtonBehavior, BoxLayout):
    """A clickable timetable cell that paints its own hairline borders."""

    empty = BooleanProperty(False)
    today = BooleanProperty(False)
    edge_right = BooleanProperty(True)
    edge_bottom = BooleanProperty(True)

    def __init__(self, **kwargs) -> None:
        kwargs.setdefault("padding", dp(4))
        kwargs.setdefault("spacing", dp(2))
        super().__init__(**kwargs)
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle(radius=[dp(0)])
            self._line_color = Color(*hx(theme.BORDER))
            self._right_line = Line(width=1)
        self.bind(pos=self._sync, size=self._sync, state=self._sync, empty=self._sync)
        self._sync()

    def _sync(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        hover = self.state == "down"
        self._bg_color.rgba = hx(theme.PRIMARY_SOFT if hover and not self.empty else theme.SURFACE)
        self._right_line.points = [self.right, self.y, self.right, self.top]
        self._line_color.rgba = hx(theme.BORDER)


class Timetable(BoxLayout):
    """Read-only or editable week grid.

    ``on_session`` makes session chips open an editor; ``on_empty`` makes empty
    cells open the "new class" dialog with the day and slot pre-filled.
    """

    ROW_HEIGHT = 84.0
    HEADER_HEIGHT = 42.0
    TIME_WIDTH = 84.0

    def __init__(
        self,
        service: RoutineService,
        sessions: Sequence[Session],
        *,
        on_session: Callable[[Session], None] | None = None,
        on_empty: Callable[[str, int], None] | None = None,
        highlight_today: bool = True,
        **kwargs,
    ) -> None:
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("spacing", dp(0))
        super().__init__(**kwargs)
        self.service = service
        self.sessions = list(sessions)
        self.on_session = on_session
        self.on_empty = on_empty
        self.height = dp(self.HEADER_HEIGHT + self.ROW_HEIGHT * len(config.TIME_SLOTS)
                          + 1.0 * (len(config.TIME_SLOTS) + 1))

        self.bg = theme.SURFACE
        with self.canvas.before:
            self._bg_color = Color(*hx(theme.SURFACE))
            self._bg_rect = RoundedRectangle(radius=[dp(theme.RADIUS)])
            self._border_color = Color(*hx(theme.BORDER))
            self._border = Line(width=dp(1))
        self.bind(pos=self._sync, size=self._sync)

        grid = service.week_grid(self.sessions)
        dates = week_dates()
        today_name = date.today().strftime("%A") if highlight_today else ""
        self._rows: list[BoxLayout] = []

        # ---------------------------------------------------------------- header
        header = BoxLayout(size_hint_y=None, height=dp(self.HEADER_HEIGHT))
        time_head = BoxLayout(size_hint_x=None, width=dp(self.TIME_WIDTH),
                              padding=(dp(12), 0))
        time_head.add_widget(text("TIME", size=10, color=theme.FAINT, bold=True))
        header.add_widget(time_head)
        for day in config.DAYS:
            is_today = day == today_name
            cell = BoxLayout(orientation="vertical", spacing=dp(-1), padding=(dp(10), dp(6)))
            cell.add_widget(text(day.upper(),
                                 size=10, color=theme.PRIMARY if is_today else theme.MUTED,
                                 bold=True))
            cell.add_widget(text(short_date(dates[day]), size=9,
                                 color=theme.PRIMARY if is_today else theme.FAINT))
            header.add_widget(cell)
        self.add_widget(header)
        self.add_widget(Divider())

        # ------------------------------------------------------------------ rows
        for slot_index, (start, end) in enumerate(config.TIME_SLOTS):
            row = BoxLayout(size_hint_y=None, height=dp(self.ROW_HEIGHT))
            time_cell = BoxLayout(orientation="vertical", size_hint_x=None,
                                  width=dp(self.TIME_WIDTH), padding=(dp(12), dp(12), dp(6), 0),
                                  spacing=dp(1))
            time_cell.add_widget(text(format_time(start), size=10.5, color=theme.TEXT, bold=True,
                                      size_hint_y=None, height=dp(16)))
            time_cell.add_widget(text(format_time(end), size=9, color=theme.FAINT,
                                      size_hint_y=None, height=dp(14)))
            time_cell.add_widget(Widget())
            row.add_widget(time_cell)

            for day in config.DAYS:
                cell = GridCell(size_hint_x=1)
                cell.empty = not grid[day][slot_index]
                if cell.empty and self.on_empty is not None:
                    cell.add_widget(self._empty_placeholder())
                    cell.bind(on_release=lambda _inst, d=day, s=slot_index: self.on_empty(d, s))  # type: ignore[misc]
                elif not cell.empty:
                    entries = grid[day][slot_index]
                    mode = "full" if len(entries) == 1 else ("compact" if len(entries) == 2 else "micro")
                    box = BoxLayout(orientation="vertical", spacing=dp(4))
                    for session in entries:
                        box.add_widget(SessionChip(session, self.service,
                                                   on_press_session=self.on_session, mode=mode))
                    if len(entries) == 1:
                        box.add_widget(Widget())
                    cell.add_widget(box)
                row.add_widget(cell)
            self.add_widget(row)
            self.add_widget(Divider())
            self._rows.append(row)
        self._sync()

    # ------------------------------------------------------------------ helpers
    def _empty_placeholder(self) -> Widget:
        holder = BoxLayout()
        icon = Icon(name="plus", size_hint=(None, None), size=(dp(16), dp(16)),
                    color=hx(theme.FAINT), stroke=2.0, opacity=0.5)
        holder.add_widget(Widget())
        holder.add_widget(icon)
        holder.add_widget(Widget())
        return holder

    def _sync(self, *_args) -> None:
        radius = dp(theme.RADIUS)
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._bg_rect.radius = [radius]
        self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, radius)


class SlotBar(BoxLayout):
    """Six-segment day timeline used on room availability cards."""

    def __init__(self, sessions: Sequence[Session], service: RoutineService, **kwargs) -> None:
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(16))
        kwargs.setdefault("spacing", dp(3))
        super().__init__(**kwargs)
        by_slot = {service.slot_index(s.start_time): s for s in sessions}
        for index in range(len(config.TIME_SLOTS)):
            segment = BoxLayout()
            session = by_slot.get(index)
            if session:
                accent, _ = theme.SECTION_COLORS.get(session.section, (theme.PRIMARY, theme.PRIMARY_SOFT))
            else:
                accent = theme.BORDER
            with segment.canvas.before:
                Color(*hx(accent))
                rect = RoundedRectangle(radius=[dp(3)])
            segment.bind(pos=lambda inst, _v, r=rect: setattr(r, "pos", inst.pos),
                         size=lambda inst, _v, r=rect: setattr(r, "size", inst.size))
            rect.pos, rect.size = segment.pos, segment.size
            self.add_widget(segment)
