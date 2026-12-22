"""Reusable ReportLab Platypus table, KPI card strip, and callout box builders."""

from __future__ import annotations

from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from app.services.reporting.report_styles import ThemePalette, safe_markup


def build_styled_table(
    *,
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
    col_widths: Sequence[float] | None,
    styles: dict[str, ParagraphStyle],
    palette: ThemePalette,
    numeric_cols: set[int] | None = None,
    max_rows: int = 50,
) -> Table:
    """Create a wrapping, multi-page-safe table with repeated headers and zebra striping."""
    num_set = numeric_cols or set()
    header_cells = [Paragraph(safe_markup(h), styles["table_header"]) for h in headers]
    data: list[list[Paragraph]] = [header_cells]

    for row in rows[:max_rows]:
        cells: list[Paragraph] = []
        for idx, val in enumerate(row):
            st = styles["table_cell_num"] if idx in num_set else styles["table_cell"]
            cells.append(Paragraph(safe_markup(val, max_length=240), st))
        data.append(cells)

    tbl = Table(
        data,
        colWidths=list(col_widths) if col_widths else None,
        repeatRows=1,
        splitByRow=1,
        hAlign="LEFT",
    )
    tbl_style = [
        ("BACKGROUND", (0, 0), (-1, 0), palette.primary),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 1), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, palette.accent),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, palette.border),
    ]
    for r_idx in range(1, len(data)):
        if r_idx % 2 == 0:
            tbl_style.append(("BACKGROUND", (0, r_idx), (-1, r_idx), palette.zebra))
    tbl.setStyle(TableStyle(tbl_style))
    return tbl


def build_kpi_grid(
    *,
    items: Sequence[tuple[str, str, str]],
    available_width: float,
    styles: dict[str, ParagraphStyle],
    palette: ThemePalette,
    columns: int = 3,
) -> list:
    """Render compact, balanced KPI summary cards in rows of ``columns``."""
    if not items:
        return []
    gap = 8
    card_w = (available_width - gap * (columns - 1)) / columns
    flowables: list = []

    for start in range(0, len(items), columns):
        chunk = list(items[start : start + columns])
        while len(chunk) < columns:
            chunk.append(("", "", ""))
        row_cells = []
        col_widths = []
        for idx, (label, value, sub) in enumerate(chunk):
            if label:
                inner = Table(
                    [
                        [Paragraph(safe_markup(label.upper(), max_length=48), styles["kpi_label"])],
                        [Paragraph(safe_markup(value, max_length=32), styles["kpi_value"])],
                        [Paragraph(safe_markup(sub, max_length=72), styles["kpi_sub"])],
                    ],
                    colWidths=[card_w - 14],
                )
                inner.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), palette.surface),
                            ("BOX", (0, 0), (-1, -1), 0.6, palette.border),
                            ("LINEBEFORE", (0, 0), (0, -1), 2.5, palette.accent),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                            ("TOPPADDING", (0, 0), (-1, 0), 6),
                            ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
                            ("TOPPADDING", (0, 1), (-1, -1), 1),
                            ("BOTTOMPADDING", (0, 0), (-1, -2), 1),
                        ]
                    )
                )
                row_cells.append(inner)
            else:
                row_cells.append("")
            col_widths.append(card_w)
            if idx < columns - 1:
                row_cells.append("")
                col_widths.append(gap)

        outer = Table([row_cells], colWidths=col_widths, hAlign="LEFT")
        outer.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        flowables.append(outer)
        flowables.append(Spacer(1, 7))
    return flowables


def build_callout_box(
    *,
    title: str,
    body: str,
    available_width: float,
    styles: dict[str, ParagraphStyle],
    palette: ThemePalette,
    accent_color: colors.Color | None = None,
) -> Table:
    """Create a subtle left-accented callout box for key notes, warnings, or caveats."""
    bar = accent_color or palette.accent
    content = Paragraph(
        f"<b>{safe_markup(title)}:</b> {safe_markup(body, max_length=900)}",
        styles["callout"],
    )
    tbl = Table([[content]], colWidths=[available_width], hAlign="LEFT")
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), palette.accent_soft if accent_color is None else palette.surface),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, bar),
                ("BOX", (0, 0), (-1, -1), 0.4, palette.border),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tbl
