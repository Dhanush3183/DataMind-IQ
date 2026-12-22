"""In-memory ReportLab PDF builder with cover canvas, running headers/footers, and Page X of Y."""

from __future__ import annotations

import datetime as dt
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

from app.services.reporting.report_context import NormalizedReportContext
from app.services.reporting.report_sections import assemble_report_flowables
from app.services.reporting.report_styles import (
    ThemePalette,
    build_styles,
    get_theme,
    sanitize_pdf_text,
)
from app.services.reporting.report_templates import REPORT_TYPE_LABELS


class _NumberedCanvas(pdf_canvas.Canvas):
    """Two-pass canvas rendering accurate 'Page X of Y' footers on non-cover pages."""

    def __init__(self, *args, palette: ThemePalette, title: str, page_size: tuple[float, float], **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._palette = palette
        self._title = sanitize_pdf_text(title, 65)
        self._pw, self._ph = page_size

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self._draw_chrome(self._pageNumber, total)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_num: int, total_pages: int) -> None:
        margin_x = 18 * mm
        # Header
        self.saveState()
        self.setStrokeColor(self._palette.border)
        self.setLineWidth(0.5)
        self.line(margin_x, self._ph - 15 * mm, self._pw - margin_x, self._ph - 15 * mm)
        self.setFont("Helvetica-Bold", 7.2)
        self.setFillColor(self._palette.primary)
        self.drawString(margin_x, self._ph - 12.5 * mm, "DataMind IQ")
        self.setFont("Helvetica", 7.2)
        self.setFillColor(self._palette.text_muted)
        self.drawRightString(self._pw - margin_x, self._ph - 12.5 * mm, self._title)

        # Footer
        self.line(margin_x, 14 * mm, self._pw - margin_x, 14 * mm)
        self.setFont("Helvetica", 7.0)
        self.setFillColor(self._palette.text_muted)
        self.drawString(margin_x, 9.5 * mm, "Generated in memory by DataMind IQ  |  No permanent server storage")
        self.drawRightString(self._pw - margin_x, 9.5 * mm, f"Page {page_num} of {total_pages}")
        self.restoreState()


def _draw_cover_page(
    c: pdf_canvas.Canvas,
    doc: BaseDocTemplate,
    ctx: NormalizedReportContext,
    palette: ThemePalette,
) -> None:
    pw, ph = doc.pagesize
    meta = ctx.report_config.metadata
    c.saveState()

    # Background cover block
    c.setFillColor(palette.cover_bg)
    c.rect(0, 0, pw, ph, stroke=0, fill=1)

    # Top accent bar & geometric motif
    c.setFillColor(palette.cover_accent)
    c.rect(0, ph - 10 * mm, pw, 10 * mm, stroke=0, fill=1)
    c.setFillColor(colors.Color(1, 1, 1, alpha=0.05))
    c.circle(pw - 25 * mm, ph * 0.28, 70 * mm, stroke=0, fill=1)

    margin_x = 24 * mm
    # Brand wordmark
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(palette.cover_text)
    c.drawString(margin_x, ph - 36 * mm, "DataMind IQ")
    c.setFont("Helvetica", 9)
    c.setFillColor(palette.cover_muted)
    c.drawString(margin_x, ph - 42.5 * mm, "AI-Powered Business Intelligence & Predictive Analytics")

    # Report type pill label
    type_label = REPORT_TYPE_LABELS[ctx.report_config.report_type].upper()
    c.setFillColor(palette.cover_accent)
    c.roundRect(margin_x, ph * 0.62, max(165, len(type_label) * 5.2 + 20), 20, 4, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(colors.white)
    c.drawString(margin_x + 10, ph * 0.62 + 6.5, type_label)

    # Main title (wrapped cleanly)
    title_text = sanitize_pdf_text(meta.title, 120)
    c.setFont("Helvetica-Bold", 24)
    c.setFillColor(palette.cover_text)
    y_cursor = ph * 0.56
    words = title_text.split()
    line = ""
    for w in words:
        test = f"{line} {w}".strip()
        if c.stringWidth(test, "Helvetica-Bold", 24) > (pw - 2 * margin_x):
            c.drawString(margin_x, y_cursor, line)
            y_cursor -= 28
            line = w
        else:
            line = test
    if line:
        c.drawString(margin_x, y_cursor, line)
        y_cursor -= 24

    if meta.subtitle:
        c.setFont("Helvetica", 12)
        c.setFillColor(palette.cover_muted)
        c.drawString(margin_x, y_cursor - 4, sanitize_pdf_text(meta.subtitle, 90))
        y_cursor -= 24

    # Horizontal divider
    c.setStrokeColor(palette.cover_accent)
    c.setLineWidth(1.8)
    c.line(margin_x, ph * 0.30, margin_x + 65 * mm, ph * 0.30)

    # Cover metadata table (strictly factual, no assumed confidentiality label!)
    info_rows: list[tuple[str, str]] = [
        ("Dataset", sanitize_pdf_text(ctx.loaded.filename, 65)),
        ("Rows x Columns", f"{len(ctx.loaded.dataframe):,} x {len(ctx.loaded.headers)}"),
        ("Generated (UTC)", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")),
        ("Theme", palette.name),
    ]
    if meta.organization:
        info_rows.insert(0, ("Organization", sanitize_pdf_text(meta.organization, 60)))
    if meta.prepared_by:
        info_rows.append(("Prepared By", sanitize_pdf_text(meta.prepared_by, 60)))
    if meta.reporting_period:
        info_rows.append(("Reporting Period", sanitize_pdf_text(meta.reporting_period, 60)))
    if meta.confidentiality_label:
        info_rows.append(("Classification", sanitize_pdf_text(meta.confidentiality_label, 40)))

    meta_y = ph * 0.255
    for k, v in info_rows[:7]:
        c.setFont("Helvetica-Bold", 8.5)
        c.setFillColor(palette.cover_accent)
        c.drawString(margin_x, meta_y, k.upper())
        c.setFont("Helvetica", 9.5)
        c.setFillColor(palette.cover_text)
        c.drawString(margin_x + 42 * mm, meta_y, v)
        meta_y -= 15

    # Bottom footer disclaimer
    c.setFont("Helvetica", 7.8)
    c.setFillColor(palette.cover_muted)
    c.drawString(
        margin_x,
        18 * mm,
        "Your AI Data Scientist. Understand Your Data. Predict What's Next.",
    )
    c.restoreState()


def build_pdf_bytes(ctx: NormalizedReportContext) -> bytes:
    """Compile the full multi-page PDF strictly inside an in-memory BytesIO buffer."""
    palette = get_theme(ctx.report_config.theme)
    styles = build_styles(palette)
    page_size = LETTER if ctx.report_config.page_size == "letter" else A4
    pw, ph = page_size

    margin_x = 18 * mm
    margin_top = 20 * mm
    margin_bottom = 19 * mm
    content_width = pw - 2 * margin_x
    content_height = ph - margin_top - margin_bottom

    buffer = io.BytesIO()
    doc = BaseDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_top,
        bottomMargin=margin_bottom,
        title=sanitize_pdf_text(ctx.report_config.metadata.title, 120),
        author=sanitize_pdf_text(ctx.report_config.metadata.prepared_by or "DataMind IQ", 80),
        subject=REPORT_TYPE_LABELS[ctx.report_config.report_type],
    )

    cover_frame = Frame(0, 0, pw, ph, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="cover_frame")
    body_frame = Frame(margin_x, margin_bottom, content_width, content_height, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="body_frame")

    doc.addPageTemplates(
        [
            PageTemplate(id="cover", frames=[cover_frame], onPage=lambda c, d: _draw_cover_page(c, d, ctx, palette)),
            PageTemplate(id="content", frames=[body_frame]),
        ]
    )

    # First PageBreak uses the 'content' template cleanly after cover page.
    from reportlab.platypus import NextPageTemplate

    flowables = [NextPageTemplate("content")] + assemble_report_flowables(ctx, styles, palette, content_width)
    doc.build(
        flowables,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(
            *args,
            palette=palette,
            title=ctx.report_config.metadata.title,
            page_size=page_size,
            **kwargs,
        ),
    )

    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
