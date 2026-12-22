"""ReportLab visual themes, typography, Unicode-safe escaping, and filename sanitizers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.styles import ParagraphStyle

from app.schemas.report import ReportTheme

_UNICODE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("₹", "INR "),
    ("€", "EUR "),
    ("£", "GBP "),
    ("¥", "JPY "),
    ("→", "->"),
    ("←", "<-"),
    ("↔", "<->"),
    ("Δ", "Delta "),
    ("−", "-"),
    ("–", "-"),
    ("—", " - "),
    ("×", "x"),
    ("÷", "/"),
    ("≥", ">="),
    ("≤", "<="),
    ("≠", "!="),
    ("±", "+/-"),
    ("…", "..."),
    ("•", "-"),
    ("“", '"'),
    ("”", '"'),
    ("‘", "'"),
    ("’", "'"),
    ("\u00a0", " "),
)

_NON_PRINTABLE_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9_-]+")


def sanitize_pdf_text(value: object, max_length: int | None = None) -> str:
    """Convert arbitrary values into clean Helvetica-safe ASCII/Latin-1 text."""
    text = "" if value is None else str(value)
    text = _NON_PRINTABLE_RE.sub("", text).replace("\r\n", " ").replace("\r", " ")
    for src, dst in _UNICODE_REPLACEMENTS:
        text = text.replace(src, dst)
    # Replace remaining characters outside basic Latin-1 so built-in Helvetica never renders boxes.
    cleaned = text.encode("latin-1", errors="replace").decode("latin-1")
    if max_length and len(cleaned) > max_length:
        cleaned = f"{cleaned[: max_length - 3]}..."
    return cleaned


def safe_markup(value: object, max_length: int | None = None) -> str:
    """Escape text safely for ReportLab Paragraph XML markup."""
    return xml_escape(sanitize_pdf_text(value, max_length=max_length))


def sanitize_download_filename(title: str, report_type: str) -> str:
    """Generate a safe PDF attachment filename with zero path separators or injection risk."""
    base = _SAFE_FILENAME_RE.sub("_", sanitize_pdf_text(title, max_length=60)).strip("_")
    if not base:
        base = f"DataMind_IQ_{report_type}_Report"
    if len(base) > 64:
        base = base[:64].rstrip("_")
    return f"{base}.pdf"


def fmt_number(value: float | int | None, currency: str | None = None, decimals: int = 2) -> str:
    """Format numeric scalars cleanly using ASCII-safe currency codes."""
    if value is None:
        return "N/A"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    try:
        num = float(value)
    except (TypeError, ValueError):
        return sanitize_pdf_text(value)
    if num == int(num) and decimals == 0:
        formatted = f"{int(num):,}"
    else:
        formatted = f"{num:,.{decimals}f}"
        if formatted.endswith(".00"):
            formatted = formatted[:-3]
    if currency:
        if currency == "%":
            return f"{formatted}%"
        return f"{sanitize_pdf_text(currency)} {formatted}"
    return formatted


@dataclass(frozen=True)
class ThemePalette:
    name: str
    cover_bg: colors.Color
    cover_text: colors.Color
    cover_muted: colors.Color
    cover_accent: colors.Color
    primary: colors.Color
    accent: colors.Color
    accent_soft: colors.Color
    text_dark: colors.Color
    text_muted: colors.Color
    border: colors.Color
    surface: colors.Color
    zebra: colors.Color
    chart_palette: tuple[colors.Color, ...]
    positive: colors.Color
    warning: colors.Color
    danger: colors.Color


THEMES: dict[ReportTheme, ThemePalette] = {
    "corporate_blue": ThemePalette(
        name="Corporate Blue",
        cover_bg=colors.HexColor("#0F172A"),
        cover_text=colors.white,
        cover_muted=colors.HexColor("#CBD5E1"),
        cover_accent=colors.HexColor("#3B82F6"),
        primary=colors.HexColor("#1E3A8A"),
        accent=colors.HexColor("#2563EB"),
        accent_soft=colors.HexColor("#EFF6FF"),
        text_dark=colors.HexColor("#0F172A"),
        text_muted=colors.HexColor("#475569"),
        border=colors.HexColor("#CBD5E1"),
        surface=colors.HexColor("#F8FAFC"),
        zebra=colors.HexColor("#F1F5F9"),
        chart_palette=(
            colors.HexColor("#1D4ED8"),
            colors.HexColor("#0F766E"),
            colors.HexColor("#D97706"),
            colors.HexColor("#6D28D9"),
            colors.HexColor("#BE123C"),
        ),
        positive=colors.HexColor("#047857"),
        warning=colors.HexColor("#B45309"),
        danger=colors.HexColor("#B91C1C"),
    ),
    "minimal_professional": ThemePalette(
        name="Minimal Professional",
        cover_bg=colors.HexColor("#FFFFFF"),
        cover_text=colors.HexColor("#0F172A"),
        cover_muted=colors.HexColor("#475569"),
        cover_accent=colors.HexColor("#0F172A"),
        primary=colors.HexColor("#0F172A"),
        accent=colors.HexColor("#334155"),
        accent_soft=colors.HexColor("#F8FAFC"),
        text_dark=colors.HexColor("#0F172A"),
        text_muted=colors.HexColor("#64748B"),
        border=colors.HexColor("#E2E8F0"),
        surface=colors.HexColor("#F8FAFC"),
        zebra=colors.HexColor("#F8FAFC"),
        chart_palette=(
            colors.HexColor("#0F172A"),
            colors.HexColor("#475569"),
            colors.HexColor("#0D9488"),
            colors.HexColor("#94A3B8"),
            colors.HexColor("#B45309"),
        ),
        positive=colors.HexColor("#0F766E"),
        warning=colors.HexColor("#A16207"),
        danger=colors.HexColor("#991B1B"),
    ),
    "dark_executive": ThemePalette(
        name="Dark Executive",
        cover_bg=colors.HexColor("#111827"),
        cover_text=colors.HexColor("#F9FAFB"),
        cover_muted=colors.HexColor("#9CA3AF"),
        cover_accent=colors.HexColor("#10B981"),
        primary=colors.HexColor("#111827"),
        accent=colors.HexColor("#059669"),
        accent_soft=colors.HexColor("#ECFDF5"),
        text_dark=colors.HexColor("#111827"),
        text_muted=colors.HexColor("#4B5563"),
        border=colors.HexColor("#D1D5DB"),
        surface=colors.HexColor("#F9FAFB"),
        zebra=colors.HexColor("#F3F4F6"),
        chart_palette=(
            colors.HexColor("#111827"),
            colors.HexColor("#059669"),
            colors.HexColor("#2563EB"),
            colors.HexColor("#D97706"),
            colors.HexColor("#DC2626"),
        ),
        positive=colors.HexColor("#047857"),
        warning=colors.HexColor("#B45309"),
        danger=colors.HexColor("#B91C1C"),
    ),
}


def get_theme(theme_name: ReportTheme) -> ThemePalette:
    return THEMES.get(theme_name, THEMES["corporate_blue"])


def build_styles(palette: ThemePalette) -> dict[str, ParagraphStyle]:
    """Create a cohesive Platypus typography hierarchy for built-in Helvetica fonts."""
    return {
        "eyebrow": ParagraphStyle(
            "Eyebrow",
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=palette.accent,
            spaceAfter=4,
            alignment=TA_LEFT,
        ),
        "h1": ParagraphStyle(
            "SectionH1",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=palette.primary,
            spaceBefore=12,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "SectionH2",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=palette.text_dark,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName="Helvetica",
            fontSize=9.2,
            leading=13.5,
            textColor=palette.text_dark,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "Muted",
            fontName="Helvetica",
            fontSize=8.0,
            leading=11.0,
            textColor=palette.text_muted,
            spaceAfter=4,
        ),
        "caption": ParagraphStyle(
            "Caption",
            fontName="Helvetica-Oblique",
            fontSize=7.6,
            leading=10,
            textColor=palette.text_muted,
            spaceBefore=3,
            spaceAfter=8,
            alignment=TA_CENTER,
        ),
        "bullet": ParagraphStyle(
            "Bullet",
            fontName="Helvetica",
            fontSize=9.0,
            leading=13.0,
            leftIndent=12,
            firstLineIndent=-7,
            textColor=palette.text_dark,
            spaceAfter=3,
        ),
        "kpi_label": ParagraphStyle(
            "KpiLabel",
            fontName="Helvetica-Bold",
            fontSize=7.2,
            leading=9.5,
            textColor=palette.text_muted,
        ),
        "kpi_value": ParagraphStyle(
            "KpiValue",
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=15,
            textColor=palette.primary,
        ),
        "kpi_sub": ParagraphStyle(
            "KpiSub",
            fontName="Helvetica",
            fontSize=6.8,
            leading=9,
            textColor=palette.text_muted,
        ),
        "table_header": ParagraphStyle(
            "TableHeader",
            fontName="Helvetica-Bold",
            fontSize=7.6,
            leading=9.5,
            textColor=colors.white,
        ),
        "table_cell": ParagraphStyle(
            "TableCell",
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.8,
            textColor=palette.text_dark,
        ),
        "table_cell_num": ParagraphStyle(
            "TableCellNum",
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.8,
            textColor=palette.text_dark,
            alignment=TA_RIGHT,
        ),
        "callout": ParagraphStyle(
            "Callout",
            fontName="Helvetica",
            fontSize=8.6,
            leading=12.5,
            textColor=palette.text_dark,
        ),
    }
