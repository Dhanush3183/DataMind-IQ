"""Pure ReportLab native vector charts (zero headless browser or matplotlib bloat)."""

from __future__ import annotations

import math
from typing import Sequence

from reportlab.lib import colors
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String

from app.services.reporting.report_styles import ThemePalette, sanitize_pdf_text


def _short_label(raw: object, max_len: int = 12) -> str:
    txt = sanitize_pdf_text(raw)
    return txt if len(txt) <= max_len else f"{txt[: max_len - 2]}.."


def _fmt_axis(val: float) -> str:
    abs_v = abs(val)
    if abs_v >= 1_000_000:
        return f"{val / 1_000_000:.1f}M"
    if abs_v >= 1_000:
        return f"{val / 1_000:.1f}k"
    if abs_v >= 10:
        return f"{val:.0f}"
    return f"{val:.2f}"


def _interpolate_heatmap_color(r: float | None) -> colors.Color:
    if r is None or not math.isfinite(r):
        return colors.HexColor("#E2E8F0")
    clamped = max(-1.0, min(1.0, r))
    if clamped >= 0:
        t = clamped
        # white -> corporate blue (#1D4ED8)
        return colors.Color(1.0 - t * (1.0 - 0.114), 1.0 - t * (1.0 - 0.306), 1.0 - t * (1.0 - 0.847))
    t = -clamped
    # white -> crimson (#BE123C)
    return colors.Color(1.0 - t * (1.0 - 0.745), 1.0 - t * (1.0 - 0.071), 1.0 - t * (1.0 - 0.235))


def build_trend_line_chart(
    *,
    labels: Sequence[str],
    values: Sequence[float | None],
    title: str,
    palette: ThemePalette,
    width: float = 490,
    height: float = 175,
) -> Drawing | None:
    """Render a crisp vector line chart for historical trends."""
    try:
        valid = [(i, float(v)) for i, v in enumerate(values) if v is not None and math.isfinite(float(v))]
        if len(valid) < 2:
            return None

        d = Drawing(width, height)
        d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=palette.border, strokeWidth=0.5))
        d.add(String(12, height - 16, sanitize_pdf_text(title, 70), fontName="Helvetica-Bold", fontSize=8.5, fillColor=palette.text_dark))

        pad_l, pad_r, pad_b, pad_t = 48, 16, 30, 28
        pw = width - pad_l - pad_r
        ph = height - pad_b - pad_t
        ys = [v for _, v in valid]
        y_min, y_max = min(ys), max(ys)
        if y_min == y_max:
            y_min -= 1.0
            y_max += 1.0
        span = y_max - y_min
        y_lo = y_min - span * 0.08
        y_hi = y_max + span * 0.08

        # Grid lines + Y ticks
        for step in range(4):
            frac = step / 3.0
            gy = pad_b + frac * ph
            gval = y_lo + frac * (y_hi - y_lo)
            d.add(Line(pad_l, gy, width - pad_r, gy, strokeColor=palette.zebra, strokeWidth=0.6))
            d.add(String(pad_l - 6, gy - 3, _fmt_axis(gval), fontName="Helvetica", fontSize=6.8, fillColor=palette.text_muted, textAnchor="end"))

        n = max(2, len(labels))
        pts: list[tuple[float, float]] = []
        for idx, val in valid:
            px = pad_l + (idx / (n - 1)) * pw
            py = pad_b + ((val - y_lo) / (y_hi - y_lo)) * ph
            pts.append((px, py))

        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d.add(Line(x1, y1, x2, y2, strokeColor=palette.accent, strokeWidth=1.6))

        if len(pts) <= 36:
            for px, py in pts:
                d.add(Circle(px, py, 2.0, fillColor=palette.accent, strokeColor=colors.white, strokeWidth=0.5))

        # X ticks (up to 6 evenly spaced)
        tick_count = min(6, len(labels))
        for t_i in range(tick_count):
            idx = round(t_i * (len(labels) - 1) / max(1, tick_count - 1))
            px = pad_l + (idx / (n - 1)) * pw
            d.add(String(px, pad_b - 12, _short_label(labels[idx], 10), fontName="Helvetica", fontSize=6.6, fillColor=palette.text_muted, textAnchor="middle"))

        return d
    except Exception:
        return None


def build_forecast_chart(
    *,
    hist_labels: Sequence[str],
    hist_values: Sequence[float],
    fc_labels: Sequence[str],
    fc_values: Sequence[float],
    lower_80: Sequence[float | None],
    upper_80: Sequence[float | None],
    title: str,
    palette: ThemePalette,
    width: float = 490,
    height: float = 190,
) -> Drawing | None:
    """Render actual history (solid) vs forecast (dashed) with 80% empirical band."""
    try:
        if not hist_values or not fc_values:
            return None
        tail_n = min(35, len(hist_values))
        h_lbl = list(hist_labels[-tail_n:])
        h_val = [float(v) for v in hist_values[-tail_n:]]
        f_lbl = list(fc_labels)
        f_val = [float(v) for v in fc_values]

        all_y = list(h_val) + list(f_val)
        for v in list(lower_80) + list(upper_80):
            if v is not None and math.isfinite(float(v)):
                all_y.append(float(v))
        y_min, y_max = min(all_y), max(all_y)
        if y_min == y_max:
            y_min -= 1.0
            y_max += 1.0
        span = y_max - y_min
        y_lo, y_hi = y_min - span * 0.08, y_max + span * 0.08

        d = Drawing(width, height)
        d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=palette.border, strokeWidth=0.5))
        d.add(String(12, height - 16, sanitize_pdf_text(title, 70), fontName="Helvetica-Bold", fontSize=8.5, fillColor=palette.text_dark))

        pad_l, pad_r, pad_b, pad_t = 48, 16, 36, 28
        pw = width - pad_l - pad_r
        ph = height - pad_b - pad_t
        total_n = len(h_val) + len(f_val)

        def to_xy(idx: int, val: float) -> tuple[float, float]:
            return (
                pad_l + (idx / max(1, total_n - 1)) * pw,
                pad_b + ((val - y_lo) / (y_hi - y_lo)) * ph,
            )

        for step in range(4):
            frac = step / 3.0
            gy = pad_b + frac * ph
            d.add(Line(pad_l, gy, width - pad_r, gy, strokeColor=palette.zebra, strokeWidth=0.6))
            d.add(String(pad_l - 6, gy - 3, _fmt_axis(y_lo + frac * (y_hi - y_lo)), fontName="Helvetica", fontSize=6.8, fillColor=palette.text_muted, textAnchor="end"))

        # Shaded 80% empirical band polygon
        band_upper: list[tuple[float, float]] = []
        band_lower: list[tuple[float, float]] = []
        for i, (lo, hi) in enumerate(zip(lower_80, upper_80)):
            if lo is not None and hi is not None and math.isfinite(float(lo)) and math.isfinite(float(hi)):
                gi = len(h_val) + i
                band_upper.append(to_xy(gi, float(hi)))
                band_lower.append(to_xy(gi, float(lo)))
        if len(band_upper) >= 2:
            poly_coords: list[float] = []
            for px, py in band_upper + list(reversed(band_lower)):
                poly_coords.extend([px, py])
            d.add(Polygon(poly_coords, fillColor=colors.HexColor("#DBEAFE"), strokeColor=None))

        # Split divider
        split_x = pad_l + ((len(h_val) - 0.5) / max(1, total_n - 1)) * pw
        d.add(Line(split_x, pad_b, split_x, height - pad_t, strokeColor=palette.border, strokeWidth=0.8, strokeDashArray=[3, 3]))

        # Actual solid line
        h_pts = [to_xy(i, v) for i, v in enumerate(h_val)]
        for (x1, y1), (x2, y2) in zip(h_pts, h_pts[1:]):
            d.add(Line(x1, y1, x2, y2, strokeColor=palette.primary, strokeWidth=1.5))

        # Forecast dashed line connected to last actual
        f_pts = [h_pts[-1]] + [to_xy(len(h_val) + i, v) for i, v in enumerate(f_val)]
        fc_color = colors.HexColor("#0F766E")
        for (x1, y1), (x2, y2) in zip(f_pts, f_pts[1:]):
            d.add(Line(x1, y1, x2, y2, strokeColor=fc_color, strokeWidth=1.7, strokeDashArray=[4, 2]))
        for px, py in f_pts[1:]:
            d.add(Circle(px, py, 2.0, fillColor=fc_color, strokeColor=colors.white, strokeWidth=0.4))

        all_lbl = h_lbl + f_lbl
        tick_count = min(6, len(all_lbl))
        for t_i in range(tick_count):
            idx = round(t_i * (len(all_lbl) - 1) / max(1, tick_count - 1))
            px = pad_l + (idx / max(1, total_n - 1)) * pw
            d.add(String(px, pad_b - 12, _short_label(all_lbl[idx], 10), fontName="Helvetica", fontSize=6.5, fillColor=palette.text_muted, textAnchor="middle"))

        # Compact legend
        d.add(Line(pad_l, 10, pad_l + 14, 10, strokeColor=palette.primary, strokeWidth=1.6))
        d.add(String(pad_l + 18, 7.5, "Historical Actual", fontName="Helvetica", fontSize=6.5, fillColor=palette.text_dark))
        d.add(Line(pad_l + 96, 10, pad_l + 110, 10, strokeColor=fc_color, strokeWidth=1.6, strokeDashArray=[3, 2]))
        d.add(String(pad_l + 114, 7.5, "Forecast", fontName="Helvetica", fontSize=6.5, fillColor=palette.text_dark))
        if len(band_upper) >= 2:
            d.add(Rect(pad_l + 160, 7, 10, 6, fillColor=colors.HexColor("#DBEAFE"), strokeColor=palette.border, strokeWidth=0.3))
            d.add(String(pad_l + 174, 7.5, "80% Empirical Band (historical residuals)", fontName="Helvetica", fontSize=6.5, fillColor=palette.text_muted))
        return d
    except Exception:
        return None


def build_bar_chart(
    *,
    labels: Sequence[str],
    values: Sequence[float],
    title: str,
    palette: ThemePalette,
    bar_color: colors.Color | None = None,
    width: float = 490,
    height: float = 170,
) -> Drawing | None:
    """Render a clean vertical vector bar chart (auto-handles zero/negative baselines)."""
    try:
        if not labels or not values:
            return None
        items = list(zip(labels[:10], [float(v) for v in values[:10]]))
        y_vals = [v for _, v in items] + [0.0]
        y_lo, y_hi = min(y_vals), max(y_vals)
        if y_lo == y_hi:
            y_hi = y_lo + 1.0
        span = y_hi - y_lo
        y_hi += span * 0.14
        if y_lo < 0:
            y_lo -= span * 0.1

        d = Drawing(width, height)
        d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=palette.border, strokeWidth=0.5))
        d.add(String(12, height - 16, sanitize_pdf_text(title, 70), fontName="Helvetica-Bold", fontSize=8.5, fillColor=palette.text_dark))

        pad_l, pad_r, pad_b, pad_t = 48, 16, 34, 28
        pw = width - pad_l - pad_r
        ph = height - pad_b - pad_t
        zero_y = pad_b + ((0.0 - y_lo) / (y_hi - y_lo)) * ph
        d.add(Line(pad_l, zero_y, width - pad_r, zero_y, strokeColor=palette.border, strokeWidth=0.8))

        for step in range(4):
            frac = step / 3.0
            gy = pad_b + frac * ph
            d.add(Line(pad_l, gy, width - pad_r, gy, strokeColor=palette.zebra, strokeWidth=0.5))
            d.add(String(pad_l - 6, gy - 3, _fmt_axis(y_lo + frac * (y_hi - y_lo)), fontName="Helvetica", fontSize=6.6, fillColor=palette.text_muted, textAnchor="end"))

        slot_w = pw / len(items)
        bar_w = min(44, slot_w * 0.62)
        fill = bar_color or palette.accent

        label_cap = 20 if len(items) <= 4 else 11
        for idx, (lbl, val) in enumerate(items):
            cx = pad_l + (idx + 0.5) * slot_w
            vy = pad_b + ((val - y_lo) / (y_hi - y_lo)) * ph
            rect_y = min(zero_y, vy)
            rect_h = max(0.8, abs(vy - zero_y))
            d.add(Rect(cx - bar_w / 2, rect_y, bar_w, rect_h, fillColor=fill, strokeColor=None))
            txt_y = vy + 3 if val >= 0 else vy - 8
            d.add(String(cx, txt_y, _fmt_axis(val), fontName="Helvetica-Bold", fontSize=6.2, fillColor=palette.text_dark, textAnchor="middle"))
            d.add(String(cx, pad_b - 12, _short_label(lbl, label_cap), fontName="Helvetica", fontSize=6.4, fillColor=palette.text_muted, textAnchor="middle"))
        return d
    except Exception:
        return None


def build_correlation_heatmap(
    *,
    columns: Sequence[str],
    matrix: Sequence[Sequence[float | None]],
    title: str,
    palette: ThemePalette,
    width: float = 490,
    height: float = 210,
) -> Drawing | None:
    """Render a compact color-coded correlation heatmap with numeric coefficients."""
    try:
        cols = list(columns[:8])
        n = len(cols)
        if n < 2:
            return None
        d = Drawing(width, height)
        d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=palette.border, strokeWidth=0.5))
        d.add(String(12, height - 16, sanitize_pdf_text(title, 70), fontName="Helvetica-Bold", fontSize=8.5, fillColor=palette.text_dark))

        pad_l, pad_r, pad_b, pad_t = 76, 20, 42, 26
        gw = width - pad_l - pad_r
        gh = height - pad_b - pad_t
        cw = gw / n
        ch = gh / n

        for r_idx in range(n):
            y = height - pad_t - (r_idx + 1) * ch
            d.add(String(pad_l - 6, y + ch / 2 - 2.5, _short_label(cols[r_idx], 12), fontName="Helvetica", fontSize=6.4, fillColor=palette.text_dark, textAnchor="end"))
            for c_idx in range(n):
                x = pad_l + c_idx * cw
                val = matrix[r_idx][c_idx] if r_idx < len(matrix) and c_idx < len(matrix[r_idx]) else None
                d.add(Rect(x, y, cw, ch, fillColor=_interpolate_heatmap_color(val), strokeColor=colors.white, strokeWidth=0.8))
                if val is not None:
                    tc = colors.white if abs(val) >= 0.58 else palette.text_dark
                    d.add(String(x + cw / 2, y + ch / 2 - 2.5, f"{val:.2f}", fontName="Helvetica-Bold", fontSize=6.3, fillColor=tc, textAnchor="middle"))

        for c_idx in range(n):
            x = pad_l + (c_idx + 0.5) * cw
            d.add(String(x, pad_b - 12, _short_label(cols[c_idx], 10), fontName="Helvetica", fontSize=6.2, fillColor=palette.text_dark, textAnchor="middle"))
        return d
    except Exception:
        return None


def build_anomaly_scatter(
    *,
    column: str,
    sampled_values: Sequence[float],
    outlier_values_high: Sequence[float],
    outlier_values_low: Sequence[float],
    lower_bound: float | None,
    upper_bound: float | None,
    title: str,
    palette: ThemePalette,
    width: float = 490,
    height: float = 165,
) -> Drawing | None:
    """Render a vector strip/scatter chart highlighting statistical outlier bounds."""
    try:
        all_vals = list(sampled_values[:120])
        if len(all_vals) < 4:
            return None
        bounds = [float(b) for b in (lower_bound, upper_bound) if b is not None]
        y_lo = min(all_vals + bounds)
        y_hi = max(all_vals + bounds)
        if y_lo == y_hi:
            y_hi = y_lo + 1.0
        span = y_hi - y_lo
        y_lo -= span * 0.08
        y_hi += span * 0.08

        d = Drawing(width, height)
        d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=palette.border, strokeWidth=0.5))
        d.add(String(12, height - 16, sanitize_pdf_text(title, 70), fontName="Helvetica-Bold", fontSize=8.5, fillColor=palette.text_dark))

        pad_l, pad_r, pad_b, pad_t = 48, 16, 24, 28
        pw = width - pad_l - pad_r
        ph = height - pad_b - pad_t

        def py(v: float) -> float:
            return pad_b + ((v - y_lo) / (y_hi - y_lo)) * ph

        if lower_bound is not None:
            ly = py(lower_bound)
            d.add(Line(pad_l, ly, width - pad_r, ly, strokeColor=palette.danger, strokeWidth=0.8, strokeDashArray=[3, 2]))
        if upper_bound is not None:
            uy = py(upper_bound)
            d.add(Line(pad_l, uy, width - pad_r, uy, strokeColor=palette.danger, strokeWidth=0.8, strokeDashArray=[3, 2]))

        for step in range(4):
            frac = step / 3.0
            gy = pad_b + frac * ph
            d.add(String(pad_l - 6, gy - 3, _fmt_axis(y_lo + frac * (y_hi - y_lo)), fontName="Helvetica", fontSize=6.6, fillColor=palette.text_muted, textAnchor="end"))

        high_set = {round(float(x), 4) for x in outlier_values_high}
        low_set = {round(float(x), 4) for x in outlier_values_low}
        for i, v in enumerate(all_vals):
            px = pad_l + (i / max(1, len(all_vals) - 1)) * pw
            is_out = (round(float(v), 4) in high_set) or (round(float(v), 4) in low_set)
            d.add(
                Circle(
                    px,
                    py(float(v)),
                    2.6 if is_out else 1.7,
                    fillColor=palette.danger if is_out else palette.accent,
                    strokeColor=None,
                )
            )
        d.add(String(pad_l, 8, f"Column: {sanitize_pdf_text(column, 28)} | Blue = typical | Red = outside fence", fontName="Helvetica", fontSize=6.4, fillColor=palette.text_muted))
        return d
    except Exception:
        return None
