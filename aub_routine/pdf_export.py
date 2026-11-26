"""PDF export for class and test routines (fpdf2).

Both documents are drawn manually rather than with fpdf2's high-level table so
the layout stays predictable: fixed timetable cells for the weekly routine, and
a paginated list for the consolidated test routine.

Fonts: a Unicode-capable TrueType face is picked from the operating system when
available (Segoe UI on Windows, DejaVu/Arial elsewhere). If none is found the
PDF falls back to the built-in Helvetica, which covers ASCII only.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

from fpdf import FPDF

from . import config
from .config import DAY_SHORT, DAYS, TIME_SLOTS
from .models import ClassTest, Session
from .services import RoutineService, format_date, format_time, parse_date

# --------------------------------------------------------------------------- palette
INK = (15, 23, 42)
BODY = (30, 41, 59)
MUTED = (100, 116, 139)
FAINT = (148, 163, 184)
LINE = (226, 232, 240)
ZEBRA = (248, 250, 252)
WHITE = (255, 255, 255)
NAVY = (15, 23, 42)
BLUE = (29, 78, 216)
BLUE_SOFT = (239, 246, 255)
GREEN = (4, 120, 87)
GREEN_SOFT = (209, 250, 229)
AMBER = (180, 83, 9)
AMBER_SOFT = (254, 243, 199)
CRIMSON = (190, 18, 60)
CRIMSON_SOFT = (255, 228, 230)

TYPE_COLORS = {
    "Class Test": (BLUE, BLUE_SOFT),
    "Quiz": (AMBER, AMBER_SOFT),
    "Midterm": (CRIMSON, CRIMSON_SOFT),
}

_FONT_CANDIDATES = (
    # (regular, bold, italic)
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\segoeuii.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\ariali.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf",
     "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
     "/System/Library/Fonts/Supplemental/Arial Italic.ttf"),
)

MM = 0.352778  # 1pt in millimetres

# Segoe UI ships tables (MERG/ASCP) that fontTools cannot subset; fpdf2 reports
# those as warnings even though the PDF renders correctly.
logging.getLogger("fontTools.subset").setLevel(logging.ERROR)


# --------------------------------------------------------------------------- helpers
def safe_filename(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", text.strip())
    return cleaned.strip("_") or "routine"


@dataclass
class ExportResult:
    path: Path
    kind: str
    count: int
    pages: int

    @property
    def filename(self) -> str:
        return self.path.name


def _line_height(size: float) -> float:
    return size * MM * 1.32


def open_in_explorer(path: Path) -> None:
    """Reveal a generated file in the OS file browser (best effort)."""
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]  # noqa: S606
    elif sys.platform == "darwin":
        os.system(f'open "{path}"')  # noqa: S605
    else:
        os.system(f'xdg-open "{path}"')  # noqa: S605


class RoutinePDF(FPDF):
    def __init__(self, *, orientation: str = "landscape") -> None:
        super().__init__(orientation=orientation, unit="mm", format="A4")
        self.set_auto_page_break(False)
        self.set_margins(14, 12, 14)
        self.font_family = "Helvetica"
        self._register_fonts()
        self.set_font(self.font_family, "", 9)

    # ------------------------------------------------------------------ fonts
    def _register_fonts(self) -> None:
        for regular, bold, italic in _FONT_CANDIDATES:
            if not Path(regular).exists():
                continue
            try:
                self.add_font("UIFont", "", regular)
                self.add_font("UIFont", "B", bold if Path(bold).exists() else regular)
                self.add_font("UIFont", "I", italic if Path(italic).exists() else regular)
            except (OSError, RuntimeError, ValueError):  # pragma: no cover - font quirk
                continue
            self.font_family = "UIFont"
            return

    # ------------------------------------------------------------------ atoms
    def text_width(self, text: str) -> float:
        return self.get_string_width(text)

    def ellipsize(self, text: str, width: float) -> str:
        if width <= 0:
            return ""
        if self.text_width(text) <= width:
            return text
        ellipsis = "..."
        trimmed = text
        while trimmed and self.text_width(trimmed + ellipsis) > width:
            trimmed = trimmed[:-1]
        return (trimmed.rstrip() + ellipsis) if trimmed else ""

    def wrap(self, text: str, width: float, max_lines: int = 2) -> list[str]:
        """Greedy word wrap; the last line is ellipsized when it overflows."""
        words = text.split()
        if not words:
            return []
        lines: list[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if self.text_width(candidate) <= width:
                current = candidate
            else:
                lines.append(current)
                current = word
                if len(lines) == max_lines:
                    break
        if len(lines) < max_lines:
            lines.append(current)
        elif self.text_width(" ".join(words)) > width:
            lines[-1] = self.ellipsize(lines[-1], width)
        return lines[:max_lines]

    def write_line(
        self,
        x: float,
        y: float,
        width: float,
        text: str,
        *,
        size: float = 8.0,
        bold: bool = False,
        color: tuple[int, int, int] = BODY,
        align: str = "L",
        line: float | None = None,
    ) -> float:
        """Draw one line of text and return the next y position."""
        height = line if line is not None else _line_height(size)
        self.set_font(self.font_family, "B" if bold else "", size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        self.cell(width, height, text, align=align, border=0)
        return y + height

    # ------------------------------------------------------------------ chrome
    def draw_header(self, title: str, subtitle: str, meta_right: str,
                    department: str = "") -> float:
        dept_line = department or config.DEPARTMENT
        page_w = self.w - 28
        self.set_fill_color(*NAVY)
        self.rect(14, 12, page_w, 28, style="F", round_corners=True, corner_radius=3)

        # AUB badge
        self.set_fill_color(*BLUE)
        self.rect(20, 17, 18, 18, style="F", round_corners=True, corner_radius=2.5)
        self.set_font(self.font_family, "B", 8.5)
        self.set_text_color(*WHITE)
        self.set_xy(20, 17)
        self.cell(18, 18, "AUB", align="C")

        self.write_line(44, 17.6, 140, config.UNIVERSITY, size=12.5, bold=True, color=WHITE,
                        line=6.2)
        self.write_line(44, 24.2, 140, dept_line, size=7.6, color=(203, 213, 225),
                        line=4.2)
        self.write_line(44, 29.0, 140, "Class Routine Management System", size=6.8,
                        color=(148, 163, 184), line=3.6)

        # right-hand document title
        self.set_font(self.font_family, "B", 13)
        self.set_text_color(*WHITE)
        self.set_xy(self.w - 14 - 110, 18.5)
        self.cell(104, 6, title, align="R")
        self.set_font(self.font_family, "", 7.4)
        self.set_text_color(203, 213, 225)
        self.set_xy(self.w - 14 - 110, 24.6)
        self.cell(104, 4, subtitle, align="R")
        self.set_font(self.font_family, "", 6.8)
        self.set_text_color(148, 163, 184)
        self.set_xy(self.w - 14 - 110, 28.7)
        self.cell(104, 4, meta_right, align="R")
        return 44.0

    def draw_page_footer(self, label: str) -> None:
        self.set_draw_color(*LINE)
        self.set_line_width(0.2)
        self.line(14, self.h - 13, self.w - 14, self.h - 13)
        self.set_font(self.font_family, "", 6.6)
        self.set_text_color(*FAINT)
        self.set_xy(14, self.h - 11.5)
        dept = getattr(self, "_footer_dept", "CSE")
        self.cell(120, 4, f"AUB {dept} · {label} · generated {datetime.now():%d %b %Y, %I:%M %p}",
                  align="L")
        self.set_xy(self.w - 14 - 60, self.h - 11.5)
        self.cell(60, 4, f"Page {self.page_no()} of {{nb}}", align="R")

    def finish(self) -> None:
        if self.page_no() > 0:
            self.set_font(self.font_family, "", 6.6)
            self.set_text_color(*FAINT)


# --------------------------------------------------------------------------- exports
def _dept_scope(service: RoutineService, department_id: str | None) -> set[str] | None:
    """Course codes belonging to a department; None means all departments."""
    if not department_id:
        return None
    return {c.course_code.upper() for c in service.courses_for_department(department_id)}


def _dept_label(service: RoutineService, department_id: str | None) -> str:
    dept = service.department(department_id) if department_id else None
    if not dept:
        return ""
    return f"{dept.code} — {dept.name}"


def _dept_code(service: RoutineService, department_id: str | None) -> str:
    dept = service.department(department_id) if department_id else None
    return dept.code if dept else "CSE"


def _class_sessions(service: RoutineService, section: str,
                    department_id: str | None = None) -> list[Session]:
    scoped = _dept_scope(service, department_id)
    sessions = service.sessions_for_section(section)
    if scoped is not None:
        sessions = [s for s in sessions if s.course_code.upper() in scoped]
    return [s for s in sessions if s.day in DAYS]


def build_class_routine(
    service: RoutineService,
    *,
    section: str = "All",
    department_id: str | None = None,
    output_dir: Path | None = None,
) -> ExportResult:
    sessions = _class_sessions(service, section, department_id)
    pdf = RoutinePDF(orientation="landscape")
    pdf._footer_dept = _dept_code(service, department_id)
    pdf.alias_nb_pages()
    pdf.add_page()

    semester = service.semester()
    section_label = "All sections" if section in ("All", "", None) else f"Section {section}"
    right_meta = f"{semester} · {len(sessions)} weekly classes"
    pdf.draw_header("Class Routine", section_label, right_meta,
                    department=_dept_label(service, department_id))

    # ---------------------------------------------------------------- meta row
    y = 44.5
    pdf.write_line(14, y, 150, f"Weekly schedule · Sunday to Friday · {len(TIME_SLOTS)} slots per day",
                   size=7.6, color=MUTED, line=4.6)
    stamp = datetime.now().strftime("%d %b %Y · %I:%M %p").replace(" 0", " ")
    pdf.write_line(pdf.w - 14 - 130, y, 130, f"Generated {stamp}", size=7.6, color=MUTED,
                   align="R", line=4.6)

    # ------------------------------------------------------------------- grid
    table_x = 14.0
    table_w = pdf.w - 28
    time_w = 30.0
    day_w = (table_w - time_w) / len(DAYS)
    head_h = 9.0
    row_h = 21.0
    grid_y = 51.0

    pdf.set_font(pdf.font_family, "B", 8.2)
    pdf.set_fill_color(*NAVY)
    pdf.rect(table_x, grid_y, time_w, head_h, style="F")
    pdf.set_text_color(*WHITE)
    pdf.set_xy(table_x, grid_y)
    pdf.cell(time_w, head_h, "TIME", align="C")

    for index, day in enumerate(DAYS):
        x = table_x + time_w + index * day_w
        pdf.set_fill_color(*NAVY)
        pdf.rect(x, grid_y, day_w, head_h, style="F")
        pdf.set_font(pdf.font_family, "B", 8.4)
        pdf.set_text_color(*WHITE)
        pdf.set_xy(x, grid_y)
        pdf.cell(day_w, head_h, day.upper(), align="C")

    grid = service.week_grid([s for s in sessions if s.day in DAYS])
    for row, (start, end) in enumerate(TIME_SLOTS):
        y = grid_y + head_h + row * row_h
        band = ZEBRA if row % 2 == 0 else WHITE

        # one background for the whole band keeps the stripes continuous
        pdf.set_fill_color(*band)
        pdf.rect(table_x, y, table_w, row_h, style="F")
        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.2)
        pdf.rect(table_x, y, table_w, row_h, style="D")

        pdf.set_font(pdf.font_family, "B", 7.4)
        pdf.set_text_color(*BODY)
        pdf.set_xy(table_x + 2, y + 5.0)
        pdf.cell(time_w - 4, 3.6, format_time(start), align="L")
        pdf.set_font(pdf.font_family, "", 6.4)
        pdf.set_text_color(*FAINT)
        pdf.set_xy(table_x + 2, y + 9.0)
        pdf.cell(time_w - 4, 3.4, format_time(end), align="L")

        for col, day in enumerate(DAYS):
            x = table_x + time_w + col * day_w
            cell_sessions = grid[day].get(row, [])
            pdf.set_draw_color(*LINE)
            pdf.set_line_width(0.15)
            pdf.line(x, y, x, y + row_h)
            if not cell_sessions:
                continue
            if len(cell_sessions) == 1:
                _draw_class_cell(pdf, x, y, day_w, row_h, cell_sessions[0], service)
            else:
                share = row_h / len(cell_sessions)
                for idx, session in enumerate(cell_sessions):
                    if idx:
                        pdf.set_draw_color(*LINE)
                        pdf.set_line_width(0.12)
                        pdf.line(x + 2.0, y + idx * share, x + day_w - 2.0, y + idx * share)
                    _draw_class_cell(pdf, x, y + idx * share, day_w, share, session, service,
                                     compact=True)

    # ------------------------------------------------------------- bottom note
    note_y = grid_y + head_h + len(TIME_SLOTS) * row_h + 3.2
    pdf.set_font(pdf.font_family, "", 6.9)
    pdf.set_text_color(*MUTED)
    pdf.set_xy(14, note_y)
    pdf.cell(table_w, 4,
             "Codes in brackets show the section. Each slot is 90 minutes. "
             "Verify room changes with the department office before the semester starts.",
             align="L")
    pdf.draw_page_footer("Weekly Class Routine")

    path = _output_path(output_dir, "Class_Routine", section)
    pdf.output(str(path))
    return ExportResult(path=path, kind="Class Routine", count=len(sessions), pages=pdf.page_no())


def _draw_class_cell(
    pdf: RoutinePDF,
    x: float,
    y: float,
    w: float,
    h: float,
    session: Session,
    service: RoutineService,
    *,
    compact: bool = False,
) -> None:
    # Accent strip
    pdf.set_fill_color(*BLUE)
    pdf.rect(x, y, 1.1, h, style="F")

    pad = 3.0
    inner_w = w - pad - 2.0
    title_size = 7.6 if not compact else 7.0
    top = y + (2.6 if not compact else 1.6)

    label = f"{session.course_code} ({session.section})"
    pdf.set_font(pdf.font_family, "B", title_size)
    pdf.set_text_color(*INK)
    pdf.set_xy(x + pad, top)
    pdf.cell(inner_w, 3.4, pdf.ellipsize(label, inner_w), align="L")

    if not compact:
        pdf.set_font(pdf.font_family, "", 6.3)
        pdf.set_text_color(*MUTED)
        pdf.set_xy(x + pad, top + 3.9)
        title = pdf.ellipsize(service.course_title(session.course_code), inner_w)
        pdf.cell(inner_w, 3.1, title, align="L")

        pdf.set_font(pdf.font_family, "", 6.5)
        pdf.set_text_color(*BODY)
        pdf.set_xy(x + pad, top + 7.3)
        teacher = pdf.ellipsize(service.teacher_name(session.teacher_id), inner_w)
        pdf.cell(inner_w, 3.1, teacher, align="L")

        pdf.set_font(pdf.font_family, "B", 6.5)
        pdf.set_text_color(*BLUE)
        pdf.set_xy(x + pad, top + 10.7)
        pdf.cell(inner_w, 3.1, service.room_code(session.room_id), align="L")
    else:
        pdf.set_font(pdf.font_family, "", 5.9)
        pdf.set_text_color(*MUTED)
        pdf.set_xy(x + pad, top + 3.1)
        detail = f"{service.room_code(session.room_id)} · {service.teacher_name(session.teacher_id)}"
        pdf.cell(inner_w, 2.8, pdf.ellipsize(detail, inner_w), align="L")


def build_test_routine(
    service: RoutineService,
    *,
    section: str = "All",
    department_id: str | None = None,
    output_dir: Path | None = None,
) -> ExportResult:
    scoped = _dept_scope(service, department_id)
    tests = [t for t in service.tests
             if (section in ("All", "", None) or t.section == section)
             and (scoped is None or t.course_code.upper() in scoped)]
    pdf = RoutinePDF(orientation="portrait")
    pdf._footer_dept = _dept_code(service, department_id)
    pdf.alias_nb_pages()
    pdf.add_page()

    semester = service.semester()
    section_label = "All sections" if section in ("All", "", None) else f"Section {section}"
    pdf.draw_header("Test Routine", section_label, f"{semester} · {len(tests)} tests",
                    department=_dept_label(service, department_id))

    # summary chips
    y = 45.0
    upcoming = [t for t in tests if parse_date(t.date) >= datetime.now().date()]
    chips = [
        (f"{len(tests)} tests", INK),
        (f"{len(upcoming)} upcoming", GREEN),
        (f"Dates {_date_span(tests)}", MUTED),
    ]
    x = 14.0
    for text, color in chips:
        width = pdf.text_width(text) + 7
        pdf.set_font(pdf.font_family, "", 7.2)
        pdf.set_fill_color(*(ZEBRA if color != GREEN else GREEN_SOFT))
        pdf.rect(x, y, width, 6.4, style="F", round_corners=True, corner_radius=1.6)
        pdf.set_text_color(*color)
        pdf.set_xy(x, y)
        pdf.cell(width, 6.4, text, align="C")
        x += width + 3

    columns = [
        ("DATE", 20.0, "L"),
        ("DAY", 13.0, "L"),
        ("TIME", 26.0, "L"),
        ("COURSE", 40.0, "L"),
        ("TYPE", 24.0, "L"),
        ("SEC", 9.0, "C"),
        ("ROOM", 16.0, "L"),
        ("TEACHER", 34.0, "L"),
    ]
    table_x = 14.0
    table_y = 57.0
    header_h = 8.0
    row_h = 12.0

    def draw_table_header(at_y: float) -> None:
        pdf.set_fill_color(*NAVY)
        pdf.rect(table_x, at_y, sum(c[1] for c in columns), header_h, style="F")
        cursor = table_x
        for label, width, align in columns:
            pdf.set_font(pdf.font_family, "B", 6.7)
            pdf.set_text_color(*WHITE)
            pad = 2.5 if align == "L" else 0
            pdf.set_xy(cursor + pad, at_y)
            pdf.cell(width - pad, header_h, label, align=align)
            cursor += width

    draw_table_header(table_y)
    cursor_y = table_y + header_h

    if not tests:
        pdf.set_font(pdf.font_family, "", 8)
        pdf.set_text_color(*MUTED)
        pdf.set_xy(table_x, cursor_y + 8)
        pdf.cell(sum(c[1] for c in columns), 8, "No tests scheduled for this selection yet.",
                 align="C")

    for index, test in enumerate(tests):
        height = _test_row_height(pdf, test, service, columns, row_h)
        if cursor_y + height > pdf.h - 18:
            pdf.draw_page_footer("Consolidated Test Routine")
            pdf.add_page()
            pdf.draw_header("Test Routine", f"{section_label} · continued",
                            f"{semester} · {len(tests)} tests")
            cursor_y = 46.0
            draw_table_header(cursor_y)
            cursor_y += header_h

        if index % 2 == 1:
            pdf.set_fill_color(*ZEBRA)
            pdf.rect(table_x, cursor_y, sum(c[1] for c in columns), height, style="F")

        type_color, type_soft = TYPE_COLORS.get(test.test_type, (BLUE, BLUE_SOFT))
        # colour strip on the left edge of the row
        pdf.set_fill_color(*type_color)
        pdf.rect(table_x, cursor_y, 1.0, height, style="F")

        values = [
            format_date(test.date),
            DAY_SHORT.get(parse_date(test.date).strftime("%A"), ""),
            f"{format_time(test.start_time)} - {format_time(test.end_time)}",
            None,
            test.test_type,
            test.section,
            service.room_code(test.room_id),
            service.teacher_name(test.teacher_id),
        ]

        cursor_x = table_x
        for col_index, ((label, width, align), value) in enumerate(zip(columns, values)):
            pad = 2.5
            if col_index == 3:
                pdf.set_font(pdf.font_family, "B", 7.6)
                pdf.set_text_color(*INK)
                pdf.set_xy(cursor_x + pad, cursor_y + 2.0)
                pdf.cell(width - pad - 1, 3.6, pdf.ellipsize(test.course_code, width - pad - 1))
                pdf.set_font(pdf.font_family, "", 6.0)
                pdf.set_text_color(*MUTED)
                pdf.set_xy(cursor_x + pad, cursor_y + 5.7)
                pdf.cell(width - pad - 1, 3.4,
                         pdf.ellipsize(service.course_title(test.course_code), width - pad - 1))
            elif col_index == 4:
                chip_w = min(width - 4, pdf.text_width(test.test_type) + 4.5)
                pdf.set_fill_color(*type_soft)
                pdf.rect(cursor_x + 1.5, cursor_y + 3.1, chip_w, 5.0, style="F",
                         round_corners=True, corner_radius=1.4)
                pdf.set_font(pdf.font_family, "B", 6.2)
                pdf.set_text_color(*type_color)
                pdf.set_xy(cursor_x + 1.5, cursor_y + 3.1)
                pdf.cell(chip_w, 5.0, test.test_type, align="C")
            else:
                pdf.set_font(pdf.font_family, "B" if col_index == 0 else "", 6.8)
                pdf.set_text_color(*(INK if col_index == 0 else BODY))
                pdf.set_xy(cursor_x + (pad if align == "L" else 0), cursor_y)
                pdf.cell(width - (pad if align == "L" else 0), height,
                         pdf.ellipsize(str(value), width - pad), align=align)
            cursor_x += width

        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.15)
        pdf.line(table_x, cursor_y + height, table_x + sum(c[1] for c in columns), cursor_y + height)
        cursor_y += height

    # ------------------------------------------------------------ student notes
    total_w = sum(c[1] for c in columns)
    note_y = cursor_y + 7
    if note_y + 24 < pdf.h - 15:
        pdf.set_fill_color(*BLUE_SOFT)
        pdf.rect(table_x, note_y, total_w, 23, style="F", round_corners=True, corner_radius=2.2)
        pdf.set_fill_color(*BLUE)
        pdf.rect(table_x, note_y, 1.2, 23, style="F")
        pdf.write_line(table_x + 5, note_y + 2.8, total_w - 10, "Before the test", size=7.2,
                       bold=True, color=INK, line=3.8)
        tips = (
            "Bring your AUB student ID card and arrive at least 10 minutes before the start time.",
            "Only pen, pencil and a non-programmable calculator are allowed unless the teacher says otherwise.",
            "The department may reschedule a test with prior notice; check the noticeboard before you travel.",
        )
        tip_y = note_y + 7.2
        for tip in tips:
            pdf.set_fill_color(*BLUE)
            pdf.rect(table_x + 5, tip_y + 1.4, 1.0, 1.0, style="F")
            pdf.write_line(table_x + 8, tip_y, total_w - 14, tip, size=6.5, color=BODY, line=3.9)
            tip_y += 3.9
    pdf.draw_page_footer("Consolidated Test Routine")

    path = _output_path(output_dir, "Test_Routine", section)
    pdf.output(str(path))
    return ExportResult(path=path, kind="Test Routine", count=len(tests), pages=pdf.page_no())


def _test_row_height(
    pdf: RoutinePDF,
    test: ClassTest,
    service: RoutineService,
    columns: Sequence[tuple[str, float, str]],
    minimum: float,
) -> float:
    width = columns[7][1] - 2.5
    pdf.set_font(pdf.font_family, "", 6.8)
    teacher_lines = pdf.wrap(service.teacher_name(test.teacher_id), width, 2)
    return max(minimum, 6.8 + len(teacher_lines) * 3.4)


def _date_span(tests: Iterable[ClassTest]) -> str:
    dates = sorted(parse_date(t.date) for t in tests)
    if not dates:
        return "—"
    if dates[0] == dates[-1]:
        return dates[0].strftime("%d %b %Y")
    return f"{dates[0].strftime('%d %b')} - {dates[-1].strftime('%d %b %Y')}"


def _output_path(output_dir: Path | None, kind: str, section: str) -> Path:
    directory = Path(output_dir) if output_dir else config.export_dir()
    directory.mkdir(parents=True, exist_ok=True)
    label = "All" if section in ("All", "", None) else f"Section_{section}"
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    candidate = directory / f"AUB_{kind}_{label}_{stamp}.pdf"
    counter = 2
    while candidate.exists():
        candidate = directory / f"AUB_{kind}_{label}_{stamp}_{counter}.pdf"
        counter += 1
    return candidate


def build_all(service: RoutineService, *, section: str = "All",
              department_id: str | None = None,
              output_dir: Path | None = None) -> list[ExportResult]:
    """Generate both documents (used by the student's "download both" action)."""
    return [
        build_class_routine(service, section=section, department_id=department_id,
                            output_dir=output_dir),
        build_test_routine(service, section=section, department_id=department_id,
                           output_dir=output_dir),
    ]
