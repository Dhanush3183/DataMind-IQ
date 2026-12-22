"""Modular Platypus section builders for all 17 Business Intelligence report sections."""

from __future__ import annotations

import datetime as dt

from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import CondPageBreak, PageBreak, Paragraph, Spacer, Table

from app.services.reporting.report_charts import (
    build_anomaly_scatter,
    build_bar_chart,
    build_correlation_heatmap,
    build_forecast_chart,
    build_trend_line_chart,
)
from app.services.reporting.report_context import NormalizedReportContext
from app.services.reporting.report_styles import (
    ThemePalette,
    fmt_number,
    safe_markup,
    sanitize_pdf_text,
)
from app.services.reporting.report_tables import (
    build_callout_box,
    build_kpi_grid,
    build_styled_table,
)
from app.services.reporting.report_templates import REPORT_TYPE_LABELS


def _section_heading(label: str, eyebrow: str, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    rule = Table([[""]], colWidths=[width], rowHeights=[1.2])
    rule.setStyle([("BACKGROUND", (0, 0), (-1, -1), palette.border), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)])
    return [
        CondPageBreak(150),
        Spacer(1, 5),
        Paragraph(safe_markup(eyebrow.upper()), styles["eyebrow"]),
        Paragraph(safe_markup(label), styles["h1"]),
        rule,
        Spacer(1, 5),
    ]


def _render_markdown_lite_lines(text: str, styles: dict[str, ParagraphStyle]) -> list:
    """Convert basic Gemini Markdown commentary safely into Platypus paragraphs/bullets."""
    flowables: list = []
    for raw_line in text.replace("\r\n", "\n").split("\n"):
        line = raw_line.strip()
        if not line or line in {"---", "***"}:
            continue
        if line.startswith("#"):
            clean = line.lstrip("#").strip()
            flowables.append(Paragraph(safe_markup(clean.replace("**", ""), 200), styles["h2"]))
        elif line.startswith(("- ", "* ")):
            clean = line[2:].replace("**", "").replace("`", "")
            flowables.append(Paragraph(f"- {safe_markup(clean, 600)}", styles["bullet"]))
        else:
            clean = line.replace("**", "").replace("`", "")
            flowables.append(Paragraph(safe_markup(clean, 900), styles["body"]))
    return flowables


def build_executive_summary(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Executive Summary", "Overview", styles, palette, width)
    ds = ctx.profile.dataset
    ov = ctx.profile.overview

    lead = (
        f"This report synthesizes verified analytics from <b>{safe_markup(ds.filename)}</b>"
        + (f" (worksheet: <b>{safe_markup(ds.selected_sheet)}</b>)" if ds.selected_sheet else "")
        + f", covering <b>{ds.row_count:,}</b> records across <b>{ds.column_count}</b> columns "
        f"with <b>{fmt_number(ov.completeness_percentage)}%</b> cell completeness."
    )
    out.append(Paragraph(lead, styles["body"]))

    # Top KPI strip (up to 6)
    kpi_items = [
        (k.name, fmt_number(k.value, k.unit) if isinstance(k.value, (int, float)) else str(k.value or "N/A"), k.data_coverage or "")
        for k in ctx.analysis.overview.kpis[:6]
    ]
    out.extend(build_kpi_grid(items=kpi_items, available_width=width, styles=styles, palette=palette, columns=3))

    if ctx.ai_commentary:
        out.append(Spacer(1, 4))
        out.append(
            build_callout_box(
                title="AI-Assisted Executive Narrative (Evidence-Grounded)",
                body="Generated via DataMind IQ's LangGraph + Gemini workflow strictly from verified analytical summaries. All figures are sourced from Python calculations.",
                available_width=width,
                styles=styles,
                palette=palette,
            )
        )
        out.append(Spacer(1, 4))
        out.extend(_render_markdown_lite_lines(ctx.ai_commentary, styles))
    else:
        out.append(Paragraph("Key Deterministic Findings", styles["h2"]))
        highlights = ctx.analysis.overview.insights[:5]
        if highlights:
            for ins in highlights:
                out.append(Paragraph(f"- <b>{safe_markup(ins.title)}:</b> {safe_markup(ins.description, 320)}", styles["bullet"]))
        else:
            out.append(Paragraph(f"Dataset contains {ds.row_count:,} rows, {ov.missing_cells:,} missing cells, and {ov.duplicate_row_count:,} duplicate row(s).", styles["body"]))

    if ctx.forecast and ctx.forecast.status == "success" and ctx.forecast.selected_model and ctx.forecast.forecast:
        sm = ctx.forecast.selected_model
        fc = ctx.forecast.forecast
        meta = ctx.forecast.forecast_metadata
        out.append(Spacer(1, 5))
        out.append(
            build_callout_box(
                title="Forecast Outlook (PredictIQ)",
                body=(
                    f"Target '{meta.target_column}' ({meta.horizon} {meta.frequency} periods, "
                    f"{meta.forecast_start} to {meta.forecast_end}) projected using {sm.display_name} "
                    f"(validation WAPE: {fmt_number(sm.metrics.wape)}%). "
                    + (f"Predicted total: {fmt_number(fc.total_predicted)}. " if fc.total_predicted is not None else "")
                    + "Historical validation does not guarantee future performance."
                ),
                available_width=width,
                styles=styles,
                palette=palette,
                accent_color=palette.positive,
            )
        )
    return out


def build_dataset_overview(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Dataset Overview", "Data Profile", styles, palette, width)
    ds = ctx.profile.dataset
    ov = ctx.profile.overview
    meta_rows = [
        ["Filename", ds.filename, "File Format", ds.file_type.upper()],
        ["Worksheet", ds.selected_sheet or "N/A", "Row Count", f"{ds.row_count:,}"],
        ["Column Count", f"{ds.column_count}", "Missing Cells", f"{ov.missing_cells:,}"],
        ["Duplicate Rows", f"{ov.duplicate_row_count:,}", "Completeness", f"{fmt_number(ov.completeness_percentage)}%"],
    ]
    out.append(
        build_styled_table(
            headers=["Attribute", "Value", "Attribute", "Value"],
            rows=meta_rows,
            col_widths=[width * 0.22, width * 0.28, width * 0.22, width * 0.28],
            styles=styles,
            palette=palette,
        )
    )
    out.append(Spacer(1, 8))
    out.append(Paragraph("Column Schema & Roles", styles["h2"]))
    col_rows = [
        [
            c.name,
            c.inferred_type,
            c.suggested_role,
            f"{c.missing_count:,} ({fmt_number(c.missing_percentage)}%)",
            f"{c.unique_count:,}",
            "Redacted (PII)" if c.name in ctx.sensitive_columns else c.status,
        ]
        for c in ctx.profile.columns[:30]
    ]
    out.append(
        build_styled_table(
            headers=["Column", "Type", "Role", "Missing", "Unique", "Status"],
            rows=col_rows,
            col_widths=[width * 0.26, width * 0.14, width * 0.14, width * 0.18, width * 0.12, width * 0.16],
            styles=styles,
            palette=palette,
            numeric_cols={4},
        )
    )
    return out


def build_data_quality(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Data Quality Analysis", "Diagnostics", styles, palette, width)
    q = ctx.profile.quality
    summary_rows = [
        ["Completeness Status", q.completeness_status, "Empty Rows", f"{q.empty_row_count:,}"],
        ["Duplicate Status", q.duplicate_status, "Empty Columns", f"{q.empty_column_count:,}"],
        ["Type Consistency Issues", f"{len(q.type_issues)}", "Text Inconsistencies", f"{len(q.text_inconsistencies)}"],
    ]
    out.append(
        build_styled_table(
            headers=["Check", "Status / Count", "Check", "Status / Count"],
            rows=summary_rows,
            col_widths=[width * 0.27, width * 0.23, width * 0.27, width * 0.23],
            styles=styles,
            palette=palette,
        )
    )
    out.append(Spacer(1, 6))
    missing_flagged = [m for m in q.missing_values if m.missing_count > 0]
    if missing_flagged:
        out.append(Paragraph("Missing Values by Column", styles["h2"]))
        m_rows = [
            [m.column, f"{m.missing_count:,}", f"{fmt_number(m.missing_percentage)}%", m.status]
            for m in missing_flagged[:15]
        ]
        out.append(
            build_styled_table(
                headers=["Column", "Missing Count", "Missing %", "Status"],
                rows=m_rows,
                col_widths=[width * 0.40, width * 0.20, width * 0.20, width * 0.20],
                styles=styles,
                palette=palette,
                numeric_cols={1, 2},
            )
        )
        out.append(Spacer(1, 5))

    if q.recommendations:
        out.append(Paragraph("Data-Cleaning Recommendations (Advisory)", styles["h2"]))
        for rec in q.recommendations[:6]:
            out.append(Paragraph(f"- <b>[{rec.severity.upper()}] {safe_markup(rec.title)}:</b> {safe_markup(rec.message, 280)}", styles["bullet"]))

    out.append(Spacer(1, 4))
    out.append(
        build_callout_box(
            title="Source Data Integrity",
            body="DataMind IQ analyzes uploaded datasets in memory without modifying or deleting source records. All diagnostics above are advisory.",
            available_width=width,
            styles=styles,
            palette=palette,
            accent_color=palette.warning,
        )
    )
    return out


def build_kpi_analysis(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Business KPI Analysis", "Performance", styles, palette, width)
    kpi_rows = [
        [
            k.name,
            fmt_number(k.value, k.unit) if isinstance(k.value, (int, float)) else str(k.value or "N/A"),
            k.category,
            k.data_coverage or "Full valid rows",
            k.explanation,
        ]
        for k in ctx.analysis.overview.kpis
    ]
    out.append(
        build_styled_table(
            headers=["KPI", "Value", "Type", "Coverage", "Definition"],
            rows=kpi_rows,
            col_widths=[width * 0.22, width * 0.14, width * 0.10, width * 0.20, width * 0.34],
            styles=styles,
            palette=palette,
            numeric_cols={1},
        )
    )
    return out


def _render_dimension_block(title: str, block, currency: str | None, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = [Paragraph(safe_markup(title), styles["h2"])]
    rows = [
        [
            item.label,
            fmt_number(item.value, currency),
            f"{item.count:,}",
            fmt_number(item.average, currency),
            f"{fmt_number(item.contribution_percentage)}%" if item.contribution_percentage is not None else "N/A",
        ]
        for item in block.top_items[:10]
    ]
    out.append(
        build_styled_table(
            headers=[block.dimension, block.metric, "Rows", "Average", "Share %"],
            rows=rows,
            col_widths=[width * 0.32, width * 0.19, width * 0.11, width * 0.19, width * 0.19],
            styles=styles,
            palette=palette,
            numeric_cols={1, 2, 3, 4},
        )
    )
    chart = build_bar_chart(
        labels=[item.label for item in block.top_items[:8]],
        values=[float(item.value) for item in block.top_items[:8]],
        title=f"{block.metric} by {block.dimension} (Top {min(8, len(block.top_items))})",
        palette=palette,
        width=width,
    )
    if chart is not None:
        out.append(Spacer(1, 7))
        out.append(chart)
        out.append(Paragraph(f"Figure: Verified {safe_markup(block.metric)} distribution across {safe_markup(block.dimension)}.", styles["caption"]))
    if block.note:
        out.append(Paragraph(safe_markup(block.note), styles["muted"]))
    return out


def build_business_performance(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Business Performance & Period Comparison", "Performance", styles, palette, width)
    curr = ctx.analysis.analysis_metadata.currency
    pc = ctx.analysis.business_analysis.period_comparison
    if pc and pc.enabled:
        rows = [
            [
                pc.granularity or "period",
                pc.previous_period or "N/A",
                fmt_number(pc.previous_value, curr),
                pc.current_period or "N/A",
                fmt_number(pc.current_value, curr),
                f"{fmt_number(pc.percentage_change)}%" if pc.percentage_change is not None else "N/A",
            ]
        ]
        out.append(
            build_styled_table(
                headers=["Granularity", "Previous Period", "Prev Value", "Current Period", "Curr Value", "Change %"],
                rows=rows,
                col_widths=[width * 0.14, width * 0.18, width * 0.17, width * 0.18, width * 0.17, width * 0.16],
                styles=styles,
                palette=palette,
                numeric_cols={2, 4, 5},
            )
        )
        if pc.note:
            out.append(Spacer(1, 4))
            out.append(build_callout_box(title="Period Note", body=pc.note, available_width=width, styles=styles, palette=palette, accent_color=palette.warning))
    else:
        out.append(Paragraph("Period-over-period comparison is not available for the current date span.", styles["body"]))

    num_stats = ctx.analysis.overview.descriptive_statistics.numeric[:8]
    if num_stats:
        out.append(Paragraph("Descriptive Statistics (Numeric Columns)", styles["h2"]))
        s_rows = [
            [
                ns.column,
                f"{ns.count:,}",
                fmt_number(ns.mean),
                fmt_number(ns.median),
                fmt_number(ns.std_dev),
                fmt_number(ns.minimum),
                fmt_number(ns.maximum),
            ]
            for ns in num_stats
        ]
        out.append(
            build_styled_table(
                headers=["Column", "Count", "Mean", "Median", "Std Dev", "Min", "Max"],
                rows=s_rows,
                col_widths=[width * 0.24, width * 0.10, width * 0.13, width * 0.13, width * 0.14, width * 0.13, width * 0.13],
                styles=styles,
                palette=palette,
                numeric_cols={1, 2, 3, 4, 5, 6},
            )
        )
    return out


def build_product_analysis(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    block = ctx.analysis.business_analysis.product_performance
    if not block:
        return []
    out = _section_heading("Product Performance Analysis", "Dimensions", styles, palette, width)
    out.extend(_render_dimension_block("Top Products", block, ctx.analysis.analysis_metadata.currency, styles, palette, width))
    return out


def build_regional_analysis(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    block = ctx.analysis.business_analysis.regional_performance
    if not block:
        return []
    out = _section_heading("Regional Performance Analysis", "Dimensions", styles, palette, width)
    out.extend(_render_dimension_block("Performance by Region", block, ctx.analysis.analysis_metadata.currency, styles, palette, width))
    return out


def build_historical_trends(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    tr = ctx.analysis.trends
    if not tr.enabled or not tr.summary:
        return []
    out = _section_heading("Historical Trend Analysis", "Time Series", styles, palette, width)
    s = tr.summary
    curr = ctx.analysis.analysis_metadata.currency
    kpi_items = [
        ("Trend Direction", s.trend_direction.replace("_", " ").title(), f"{s.valid_period_count} observed periods"),
        ("Peak Period", str(s.highest_period or "N/A"), fmt_number(s.highest_value, curr)),
        ("Lowest Period", str(s.lowest_period or "N/A"), fmt_number(s.lowest_value, curr)),
    ]
    out.extend(build_kpi_grid(items=kpi_items, available_width=width, styles=styles, palette=palette, columns=3))

    chart = build_trend_line_chart(
        labels=[p.period for p in tr.data],
        values=[p.value for p in tr.data],
        title=f"Historical {tr.metric or 'Count'} ({tr.granularity}, {tr.aggregation})",
        palette=palette,
        width=width,
        height=152,
    )
    if chart is not None:
        out.append(chart)
        out.append(Paragraph("Figure: Verified historical observations sorted chronologically (missing periods shown cleanly).", styles["caption"]))
    if tr.ambiguity_warning:
        out.append(build_callout_box(title="Date Parsing Note", body=tr.ambiguity_warning, available_width=width, styles=styles, palette=palette, accent_color=palette.warning))
    return out


def build_correlation_analysis(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    corr = ctx.analysis.correlations
    if not corr.enabled:
        return []
    out = _section_heading("Correlation Analysis", "Statistical Relationships", styles, palette, width)
    hm = build_correlation_heatmap(
        columns=corr.columns,
        matrix=corr.matrix,
        title=f"{corr.method.title()} Correlation Matrix (Pairwise Valid)",
        palette=palette,
        width=width,
        height=175,
    )
    if hm is not None:
        out.append(hm)
        out.append(Paragraph("Figure: Blue indicates positive association; red indicates negative association.", styles["caption"]))
    if corr.pairs:
        p_rows = [
            [p.column_a, p.column_b, f"{p.coefficient:.4f}", p.strength.replace("_", " ").title(), f"{p.pair_count:,}"]
            for p in corr.pairs[:10]
        ]
        out.append(
            build_styled_table(
                headers=["Variable A", "Variable B", "Coefficient", "Strength", "Paired Rows"],
                rows=p_rows,
                col_widths=[width * 0.25, width * 0.25, width * 0.16, width * 0.18, width * 0.16],
                styles=styles,
                palette=palette,
                numeric_cols={2, 4},
            )
        )
    out.append(Spacer(1, 4))
    out.append(
        build_callout_box(
            title="Statistical Caveat",
            body="Correlation measures statistical association only and does not establish causation between business variables.",
            available_width=width,
            styles=styles,
            palette=palette,
        )
    )
    return out


def build_anomaly_detection(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    anom = ctx.analysis.anomalies
    if not anom.enabled:
        return []
    target = next(
        (r for r in anom.results if r.enabled and r.outlier_count > 0),
        next((r for r in anom.results if r.enabled), None),
    )
    if not target:
        return []
    out = _section_heading("Statistical Anomaly Detection", "Outliers", styles, palette, width)
    out.append(Paragraph(safe_markup(target.method_note or ""), styles["body"]))
    chart = build_anomaly_scatter(
        column=target.column,
        sampled_values=target.sampled_values,
        outlier_values_high=target.outlier_values_high,
        outlier_values_low=target.outlier_values_low,
        lower_bound=target.lower_bound,
        upper_bound=target.upper_bound,
        title=f"Outlier Distribution: {target.column} ({target.method.upper()})",
        palette=palette,
        width=width,
        height=140,
    )
    if chart is not None:
        out.append(chart)
        out.append(Paragraph("Figure: Dashed horizontal lines indicate statistical fences.", styles["caption"]))
    summary_rows = [
        [r.column, r.method.upper(), f"{r.observations_examined:,}", f"{r.outlier_count:,}", f"{fmt_number(r.outlier_percentage)}%", f"[{fmt_number(r.lower_bound)}, {fmt_number(r.upper_bound)}]"]
        for r in anom.results if r.enabled
    ]
    out.append(
        build_styled_table(
            headers=["Column", "Method", "Examined", "Outliers", "Rate %", "Bounds"],
            rows=summary_rows,
            col_widths=[width * 0.24, width * 0.10, width * 0.13, width * 0.13, width * 0.12, width * 0.28],
            styles=styles,
            palette=palette,
            numeric_cols={2, 3, 4},
        )
    )
    out.append(Spacer(1, 4))
    out.append(
        build_callout_box(
            title="Interpretation Note",
            body="Statistical outliers highlight unusual magnitudes relative to historical spread. They are not confirmed data errors or fraud without source investigation.",
            available_width=width,
            styles=styles,
            palette=palette,
            accent_color=palette.warning,
        )
    )
    return out


def build_forecasting(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    fc_resp = ctx.forecast
    if not fc_resp or fc_resp.status != "success" or not fc_resp.forecast or not fc_resp.selected_model:
        return []
    fc = fc_resp.forecast
    sm = fc_resp.selected_model
    meta = fc_resp.forecast_metadata
    out = _section_heading("Predictive Intelligence & Forecast Results", "PredictIQ Engine", styles, palette, width)
    kpi_items = [
        ("Selected Model", sm.display_name, f"WAPE: {fmt_number(sm.metrics.wape)}%"),
        ("Forecast Horizon", f"{meta.horizon} {meta.frequency}", f"{meta.forecast_start} to {meta.forecast_end}"),
        ("Predicted Total" if fc.total_predicted is not None else "Average Forecast", fmt_number(fc.total_predicted if fc.total_predicted is not None else fc.average_predicted), f"Peak: {fc.peak_period} ({fmt_number(fc.peak_value)})"),
    ]
    out.extend(build_kpi_grid(items=kpi_items, available_width=width, styles=styles, palette=palette, columns=3))

    chart = build_forecast_chart(
        hist_labels=[h.timestamp for h in fc_resp.history],
        hist_values=[h.value for h in fc_resp.history],
        fc_labels=fc.timestamps,
        fc_values=fc.predictions,
        lower_80=fc.lower_80,
        upper_80=fc.upper_80,
        title=f"Actual vs Forecast: {meta.target_column} ({meta.frequency})",
        palette=palette,
        width=width,
    )
    if chart is not None:
        out.append(chart)
        out.append(Paragraph("Figure: Dashed segment projects future periods; shaded band represents empirical 80% historical residual range.", styles["caption"]))

    pred_rows = [
        [
            t,
            fmt_number(p),
            f"{fmt_number(l8)} - {fmt_number(u8)}" if l8 is not None and u8 is not None else "N/A",
            f"{fmt_number(l95)} - {fmt_number(u95)}" if l95 is not None and u95 is not None else "N/A",
        ]
        for t, p, l8, u8, l95, u95 in zip(
            fc.timestamps[:24], fc.predictions[:24], fc.lower_80[:24], fc.upper_80[:24], fc.lower_95[:24], fc.upper_95[:24]
        )
    ]
    out.append(
        build_styled_table(
            headers=["Period", "Predicted Value", "80% Empirical Band", "95% Empirical Band"],
            rows=pred_rows,
            col_widths=[width * 0.24, width * 0.22, width * 0.27, width * 0.27],
            styles=styles,
            palette=palette,
            numeric_cols={1},
        )
    )
    out.append(Spacer(1, 4))
    out.append(build_callout_box(title="Uncertainty Note", body=fc.interval_note, available_width=width, styles=styles, palette=palette))
    return out


def build_model_comparison(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    fc_resp = ctx.forecast
    if not fc_resp or not fc_resp.model_comparison:
        return []
    out = _section_heading("Forecast Model Comparison & Validation", "PredictIQ Engine", styles, palette, width)
    meta = fc_resp.forecast_metadata
    out.append(Paragraph(f"Validation strategy: <b>{safe_markup(meta.validation_strategy)}</b> across <b>{meta.validation_folds}</b> chronological expanding-window fold(s) with zero random shuffling.", styles["body"]))
    rows = [
        [
            m.display_name + (" (Selected)" if m.selected else ""),
            m.model_type.upper() if m.model_type == "ml" else m.model_type.title(),
            m.status.title(),
            fmt_number(m.metrics.mae) if m.metrics else "-",
            fmt_number(m.metrics.rmse) if m.metrics else "-",
            f"{fmt_number(m.metrics.wape)}%" if (m.metrics and m.metrics.wape is not None) else "-",
            f"{fmt_number(m.metrics.smape)}%" if (m.metrics and m.metrics.smape is not None) else "-",
        ]
        for m in fc_resp.model_comparison
    ]
    out.append(
        build_styled_table(
            headers=["Model", "Type", "Status", "MAE", "RMSE", "WAPE", "sMAPE"],
            rows=rows,
            col_widths=[width * 0.30, width * 0.12, width * 0.12, width * 0.11, width * 0.11, width * 0.12, width * 0.12],
            styles=styles,
            palette=palette,
            numeric_cols={3, 4, 5, 6},
        )
    )
    if fc_resp.explainability:
        out.append(Spacer(1, 5))
        out.append(Paragraph(f"<b>Selected Model Summary:</b> {safe_markup(fc_resp.explainability.summary)}", styles["body"]))
    return out


def build_demand_intelligence(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    fc_resp = ctx.forecast
    if not fc_resp or fc_resp.status != "success":
        return []
    out = _section_heading("Demand Intelligence", "PredictIQ Engine", styles, palette, width)
    gf = fc_resp.grouped_forecasts
    if gf and gf.enabled and gf.groups:
        rows = [
            [
                g.group,
                "Eligible" if g.eligible else "Skipped",
                fmt_number(g.forecast_aggregate) if g.eligible else "-",
                g.selected_model_name or "-",
                f"{fmt_number(g.validation_wape)}%" if g.validation_wape is not None else "-",
                g.trend_direction if g.eligible else (g.reason or "Insufficient data"),
            ]
            for g in gf.groups[:12]
        ]
        out.append(
            build_styled_table(
                headers=["Group", "Status", "Forecast Total", "Model", "WAPE", "Trend / Note"],
                rows=rows,
                col_widths=[width * 0.19, width * 0.11, width * 0.16, width * 0.21, width * 0.10, width * 0.23],
                styles=styles,
                palette=palette,
                numeric_cols={2, 4},
            )
        )
    di = fc_resp.demand_intelligence
    if di and di.enabled and di.findings:
        out.append(Spacer(1, 6))
        for f in di.findings[:5]:
            out.append(Paragraph(f"- <b>{safe_markup(f.title)}:</b> {safe_markup(f.detail, 260)}", styles["bullet"]))
    return out


def build_what_if_scenarios(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    sim = ctx.simulation
    if not sim or sim.status != "success":
        return []
    out = _section_heading("What-if Business Scenarios", "Simulations", styles, palette, width)
    rows = [
        [
            sc.label,
            f"{sc.adjustment_percentage:+.1f}%",
            fmt_number(sc.total),
            f"{fmt_number(sc.difference_from_baseline)}",
        ]
        for sc in sim.scenarios
    ]
    out.append(
        build_styled_table(
            headers=["Scenario", "Adjustment", "Total Projected", "Delta vs Baseline"],
            rows=rows,
            col_widths=[width * 0.34, width * 0.18, width * 0.24, width * 0.24],
            styles=styles,
            palette=palette,
            numeric_cols={1, 2, 3},
        )
    )
    chart = build_bar_chart(
        labels=[sc.label for sc in sim.scenarios],
        values=[float(sc.total or 0.0) for sc in sim.scenarios],
        title=f"Scenario Comparison Totals ({sim.target_column})",
        palette=palette,
        width=width,
        bar_color=palette.positive,
    )
    if chart is not None:
        out.append(Spacer(1, 7))
        out.append(chart)
        out.append(Paragraph("Figure: User-defined arithmetic multipliers applied to baseline forecast.", styles["caption"]))
    out.append(build_callout_box(title="Scenario Assumption Caveat", body=sim.caveat, available_width=width, styles=styles, palette=palette, accent_color=palette.warning))
    return out


def build_inventory_intelligence(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    inv = ctx.inventory
    if not inv or inv.status != "success":
        return []
    out = _section_heading("Inventory Intelligence", "Operations", styles, palette, width)
    rows = [
        [
            i.group,
            fmt_number(i.available_stock),
            fmt_number(i.lead_time_demand),
            fmt_number(i.reorder_point),
            fmt_number(i.suggested_replenishment_qty),
            i.status.replace("_", " ").title(),
        ]
        for i in inv.items[:20]
    ]
    out.append(
        build_styled_table(
            headers=["Item / Group", "Available", "LT Demand", "Reorder Pt", "Replenish Qty", "Status"],
            rows=rows,
            col_widths=[width * 0.22, width * 0.13, width * 0.14, width * 0.14, width * 0.15, width * 0.22],
            styles=styles,
            palette=palette,
            numeric_cols={1, 2, 3, 4},
        )
    )
    out.append(Spacer(1, 4))
    out.append(build_callout_box(title="Inventory Basis", body=" ".join(inv.assumptions), available_width=width, styles=styles, palette=palette))
    return out


def build_recommendations(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Business Recommendations", "Action Plan", styles, palette, width)
    if not ctx.recommendations:
        out.append(Paragraph("No high-priority risk or action alerts were triggered beyond the factual metrics presented.", styles["body"]))
        return out
    rows = [
        [
            f"{r.title}\n({', '.join(r.evidence_ids)})",
            r.importance.upper(),
            r.finding,
            r.suggested_action,
            r.metric_to_monitor,
        ]
        for r in ctx.recommendations
    ]
    out.append(
        build_styled_table(
            headers=["Recommendation", "Priority", "Supporting Finding", "Suggested Action", "Metric to Monitor"],
            rows=rows,
            col_widths=[width * 0.22, width * 0.10, width * 0.24, width * 0.26, width * 0.18],
            styles=styles,
            palette=palette,
        )
    )
    out.append(Spacer(1, 4))
    out.append(Paragraph("Recommendations distinguish measured facts from advisory actions and do not guarantee revenue or demand outcomes.", styles["muted"]))
    return out


def build_methodology_and_conclusion(ctx: NormalizedReportContext, styles: dict[str, ParagraphStyle], palette: ThemePalette, width: float) -> list:
    out = _section_heading("Methodology, Limitations & Conclusion", "Appendix", styles, palette, width)
    items = [
        ("Data Preparation", "Uploaded CSV/XLSX files are parsed in memory using Pandas/OpenPyXL without modifying original records or saving files to disk."),
        ("KPI & BI Engine", "KPIs, category shares, period comparisons, and Pearson/Spearman correlations use missing-value-aware Python/NumPy calculations."),
        ("Outlier Detection", "Statistical anomalies use IQR ([Q1 - 1.5*IQR, Q3 + 1.5*IQR]) or Modified MAD z-score (|0.6745*(x-median)/MAD| > 3.5)."),
        ("Forecasting & Validation", "PredictIQ compares eligible models (Naive, Seasonal Naive, Moving Average, Holt-Winters, Ridge, HistGradientBoosting) using strict chronological expanding-window backtesting (MAE, RMSE, WAPE, sMAPE) with zero random shuffling."),
        ("Uncertainty Bands", "80% and 95% bands reflect empirical out-of-sample residual quantiles with modest horizon widening; they are NOT guaranteed future confidence intervals."),
        ("AI Commentary & Privacy", f"{ctx.ai_note} Uploaded files are processed in memory on the backend; compact summaries are sent to Google Gemini only when AI insights or Copilot are invoked. DataMind IQ has no database or permanent report storage."),
    ]
    for title, body in items:
        out.append(Paragraph(f"- <b>{safe_markup(title)}:</b> {safe_markup(body)}", styles["bullet"]))

    out.append(Spacer(1, 10))
    out.append(Paragraph("Known Limitations", styles["h2"]))
    limitations = list(dict.fromkeys([*ctx.analysis.analysis_metadata.limitations[:4], *ctx.warnings[:4]]))
    if limitations:
        for lim in limitations:
            out.append(Paragraph(f"- {safe_markup(lim, 300)}", styles["bullet"]))
    else:
        out.append(Paragraph("- Statistical associations and historical patterns do not guarantee future performance or prove causation.", styles["bullet"]))

    out.append(Spacer(1, 12))
    out.append(
        build_callout_box(
            title="Report Conclusion",
            body=(
                f"Prepared by DataMind IQ ({REPORT_TYPE_LABELS[ctx.report_config.report_type]}) on "
                f"{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}. "
                "Generated entirely in memory and streamed directly to the user."
            ),
            available_width=width,
            styles=styles,
            palette=palette,
            accent_color=palette.primary,
        )
    )
    return out


SECTION_BUILDERS = {
    "executive_summary": build_executive_summary,
    "dataset_overview": build_dataset_overview,
    "data_quality": build_data_quality,
    "kpi_analysis": build_kpi_analysis,
    "business_performance": build_business_performance,
    "product_analysis": build_product_analysis,
    "regional_analysis": build_regional_analysis,
    "historical_trends": build_historical_trends,
    "correlation_analysis": build_correlation_analysis,
    "anomaly_detection": build_anomaly_detection,
    "forecasting": build_forecasting,
    "model_comparison": build_model_comparison,
    "demand_intelligence": build_demand_intelligence,
    "what_if_scenarios": build_what_if_scenarios,
    "inventory_intelligence": build_inventory_intelligence,
    "recommendations": build_recommendations,
    "methodology_limitations": build_methodology_and_conclusion,
}


def assemble_report_flowables(
    ctx: NormalizedReportContext,
    styles: dict[str, ParagraphStyle],
    palette: ThemePalette,
    content_width: float,
) -> list:
    """Assemble selected non-empty sections after the cover page."""
    # Spacer + PageBreak transitions immediately off the custom-painted cover page template.
    story: list = [Spacer(1, 1), PageBreak()]
    rendered_any = False
    # Also keep Data Overview + Data Quality cleanly grouped; avoid excess forced breaks on small reports.
    for sec_id in ctx.enabled_sections:
        builder = SECTION_BUILDERS.get(sec_id)
        if builder is None:
            continue
        block = builder(ctx, styles, palette, content_width)
        if not block:
            continue
        if rendered_any and sec_id in {"forecasting", "methodology_limitations"}:
            story.append(PageBreak())
        story.extend(block)
        story.append(Spacer(1, 6))
        rendered_any = True
    if not rendered_any:
        story.extend(build_executive_summary(ctx, styles, palette, content_width))
    return story
