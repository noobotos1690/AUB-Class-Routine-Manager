"""Vector icon set drawn with Kivy canvas primitives.

No image assets or emoji are used: every glyph is a stroked path on a 24x24
design grid, so icons stay crisp at any DPI and inherit the theme colour.
"""

from __future__ import annotations

from math import cos, radians, sin

from kivy.graphics import Color, Ellipse, Line
from kivy.properties import ColorProperty, NumericProperty, StringProperty
from kivy.uix.widget import Widget

from . import theme


class Icon(Widget):
    name = StringProperty("grid")
    color = ColorProperty(theme.MUTED)
    stroke = NumericProperty(2.1)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw, name=self._redraw, color=self._redraw)
        self._redraw()

    # ------------------------------------------------------------------ helpers
    def _redraw(self, *_args) -> None:
        self.canvas.clear()
        if self.width <= 1 or self.height <= 1:
            return
        side = min(self.width, self.height) * 0.74
        self._ox = self.center_x - side / 2
        self._oy = self.center_y - side / 2
        self._u = side / 24.0
        self._w = max(1.0, self.stroke * self._u)

        drawer = getattr(self, f"_draw_{self.name}", None)
        if drawer is None:
            drawer = self._draw_grid
        with self.canvas:
            Color(*self.color)
            drawer()

    def _point(self, x: float, y: float) -> tuple[float, float]:
        return self._ox + x * self._u, self._oy + (24 - y) * self._u

    def _line(self, *coords: float, close: bool = False) -> None:
        points: list[float] = []
        for index in range(0, len(coords), 2):
            points.extend(self._point(coords[index], coords[index + 1]))
        Line(points=points, width=self._w, close=close, joint="round")

    def _circle(self, cx: float, cy: float, radius: float, *, filled: bool = False) -> None:
        x, y = self._point(cx, cy)
        size = radius * self._u * 2
        if filled:
            Ellipse(pos=(x - size / 2, y - size / 2), size=(size, size))
        else:
            Line(circle=(x, y, radius * self._u), width=self._w)

    def _dot(self, cx: float, cy: float, radius: float = 0.9) -> None:
        x, y = self._point(cx, cy)
        size = radius * self._u * 2
        Ellipse(pos=(x - size / 2, y - size / 2), size=(size, size))

    def _rect(self, x: float, y: float, w: float, h: float, radius: float = 1.6) -> None:
        left, top = self._point(x, y)
        Line(
            rounded_rectangle=(left, top - h * self._u, w * self._u, h * self._u, radius * self._u),
            width=self._w,
        )

    def _arc(self, cx: float, cy: float, radius: float, start: float, end: float) -> None:
        steps = 20
        coords: list[float] = []
        for index in range(steps + 1):
            angle = radians(start + (end - start) * index / steps)
            coords.extend([cx + radius * cos(angle), cy + radius * sin(angle)])
        self._line(*coords)

    # -------------------------------------------------------------------- glyphs
    def _draw_grid(self) -> None:
        for x, y in ((4, 4), (13.5, 4), (4, 13.5), (13.5, 13.5)):
            self._rect(x, y, 6.5, 6.5, 1.4)

    def _draw_users(self) -> None:
        self._circle(9, 8.2, 3.1)
        self._arc(9, 16.8, 5.2, 200, 340)
        self._circle(17.2, 9.8, 2.3)
        self._arc(17.4, 16.4, 3.6, 210, 330)

    def _draw_door(self) -> None:
        self._rect(5, 3.2, 13.6, 17.6, 1.4)
        self._dot(14.4, 12.6, 0.95)

    def _draw_calendar(self) -> None:
        self._rect(3.6, 5.6, 16.8, 15.0, 2.0)
        self._line(8, 3.2, 8, 7.6)
        self._line(16, 3.2, 16, 7.6)
        self._line(4.2, 10.2, 19.8, 10.2)
        for x in (8.2, 12.0, 15.8):
            self._dot(x, 14.0, 0.85)
        for x in (8.2, 12.0):
            self._dot(x, 17.0, 0.85)

    def _draw_activity(self) -> None:
        self._line(3.5, 12.8, 8.0, 12.8, 10.8, 7.2, 14.0, 17.4, 16.8, 11.4, 20.5, 11.4)

    def _draw_book(self) -> None:
        self._line(12, 6.4, 7.0, 4.4, 3.6, 5.4, 3.6, 18.4, 7.0, 17.4, 12, 19.4)
        self._line(12, 6.4, 17.0, 4.4, 20.4, 5.4, 20.4, 18.4, 17.0, 17.4, 12, 19.4)

    def _draw_plus(self) -> None:
        self._line(12, 5.2, 12, 18.8)
        self._line(5.2, 12, 18.8, 12)

    def _draw_download(self) -> None:
        self._line(12, 3.6, 12, 14.6)
        self._line(7.4, 10.4, 12, 15.0, 16.6, 10.4)
        self._line(4.2, 19.6, 19.8, 19.6)

    def _draw_edit(self) -> None:
        self._line(4.4, 19.6, 8.0, 18.8, 19.2, 7.6, 15.8, 4.2, 4.6, 15.0, 4.4, 19.6, close=True)

    def _draw_trash(self) -> None:
        self._line(4.4, 6.8, 19.6, 6.8)
        self._line(9.2, 6.4, 9.6, 4.0, 14.4, 4.0, 14.8, 6.4)
        self._line(6.4, 6.8, 7.6, 20.0, 16.4, 20.0, 17.6, 6.8)
        self._line(10.4, 10.2, 10.8, 16.6)
        self._line(13.6, 10.2, 13.2, 16.6)

    def _draw_refresh(self) -> None:
        self._arc(12, 12, 6.6, 40, 330)
        self._line(15.0, 4.6, 18.4, 6.2, 17.4, 9.9)

    def _draw_search(self) -> None:
        self._circle(10.4, 10.4, 5.6)
        self._line(14.6, 14.6, 20.0, 20.0)

    def _draw_close(self) -> None:
        self._line(6, 6, 18, 18)
        self._line(18, 6, 6, 18)

    def _draw_chevron_down(self) -> None:
        self._line(6.4, 9.4, 12, 15.2, 17.6, 9.4)

    def _draw_check(self) -> None:
        self._line(4.8, 12.6, 9.8, 17.4, 19.2, 6.8)

    def _draw_switch(self) -> None:
        self._line(4.2, 8.4, 18.6, 8.4)
        self._line(15.2, 5.0, 18.8, 8.4, 15.2, 11.8)
        self._line(19.8, 15.6, 5.4, 15.6)
        self._line(8.8, 12.2, 5.2, 15.6, 8.8, 19.0)

    def _draw_clock(self) -> None:
        self._circle(12, 12, 8.0)
        self._line(12, 7.2, 12, 12.4, 15.6, 14.6)

    def _draw_file(self) -> None:
        self._line(6, 3.4, 14.6, 3.4, 19, 8.0, 19, 20.6, 6, 20.6, 6, 3.4, close=True)
        self._line(14.4, 3.4, 14.4, 8.2, 19, 8.2)

    def _draw_arrow_left(self) -> None:
        self._line(20, 12, 4.6, 12)
        self._line(10.2, 5.6, 4.2, 12, 10.2, 18.4)

    def _draw_graduation(self) -> None:
        self._line(2.8, 9.0, 12, 4.2, 21.2, 9.0, 12, 13.8, 2.8, 9.0, close=True)
        self._line(6.4, 11.2, 6.4, 16.8, 12, 19.6, 17.6, 16.8, 17.6, 11.2)
        self._line(21.0, 9.6, 21.0, 15.2)
