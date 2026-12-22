"""Single-pass normalized report context reusing Phases 2–6 services."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from app.config import Settings
from app.graph.workflow import run_multi_agent_copilot
from app.schemas.analysis import AnalysisConfigRequest, AnalysisRunResponse
from app.schemas.copilot import BusinessRecommendation, ChatHistoryMessage
from app.schemas.dataset import ColumnRole, DatasetProfileResponse
from app.schemas.forecast import (
    ForecastConfigRequest,
    ForecastRunResponse,
    InventoryConfigRequest,
    InventoryRunResponse,
    ScenarioConfigRequest,
    SimulationRunResponse,
)
from app.schemas.report import ReportConfigRequest, ReportSectionId, SectionAvailabilityItem
from app.services.analytics.analysis_engine import run_analysis
from app.services.copilot.context_builder import build_copilot_context
from app.services.copilot.privacy_filter import is_sensitive_column
from app.services.data_profiler import profile_dataset
from app.services.dataset_types import LoadedDataset
from app.services.forecasting.forecast_engine import run_forecast
from app.services.forecasting.inventory_analysis import run_inventory_analysis
from app.services.forecasting.simulation_engine import run_simulation
from app.services.reporting.report_templates import REPORT_TYPE_DEFAULTS, SECTION_META


@dataclass
class NormalizedReportContext:
    """In-memory report bundle constructed independently per HTTP request."""

    loaded: LoadedDataset
    report_config: ReportConfigRequest
    profile: DatasetProfileResponse
    analysis: AnalysisRunResponse
    forecast: ForecastRunResponse | None
    simulation: SimulationRunResponse | None
    inventory: InventoryRunResponse | None
    sensitive_columns: set[str]
    ai_commentary: str | None = None
    ai_used: bool = False
    ai_note: str = "AI commentary disabled."
    recommendations: list[BusinessRecommendation] = field(default_factory=list)
    available_sections: list[SectionAvailabilityItem] = field(default_factory=list)
    enabled_sections: list[ReportSectionId] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _build_deterministic_recommendations(
    profile: DatasetProfileResponse,
    analysis: AnalysisRunResponse,
    forecast: ForecastRunResponse | None,
    inventory: InventoryRunResponse | None,
) -> list[BusinessRecommendation]:
    """Derive factual, non-causal recommendations directly from verified Phase 2–4 results."""
    recs: list[BusinessRecommendation] = []
    if profile.overview.missing_cells > 0 or profile.overview.duplicate_row_count > 0:
        recs.append(
            BusinessRecommendation(
                title="Review Data Quality Warnings",
                finding=(
                    f"Dataset contains {profile.overview.missing_cells:,} missing cell(s) and "
                    f"{profile.overview.duplicate_row_count:,} duplicate row(s)."
                ),
                importance="high" if (profile.overview.completeness_percentage or 100) < 85 else "medium",
                evidence_ids=["Phase 2 Profile"],
                suggested_action="Verify missing records and duplicate entries in source files before executive sign-off.",
                metric_to_monitor="Dataset completeness (%) and duplicate row count",
                assumptions=["No source records were silently altered or deleted."],
                limitations=["Some duplicate rows may represent valid identical transactions."],
            )
        )
    pc = analysis.business_analysis.period_comparison
    if pc and pc.enabled and pc.percentage_change is not None and pc.percentage_change < -5.0:
        recs.append(
            BusinessRecommendation(
                title=f"Investigate Period Decline ({pc.current_period} vs {pc.previous_period})",
                finding=f"Primary metric changed by {pc.percentage_change:+.2f}% compared to {pc.previous_period}.",
                importance="high" if pc.percentage_change <= -15 else "medium",
                evidence_ids=["Phase 3 Comparison"],
                suggested_action=(
                    "Break down the change by product, region, pricing, and availability."
                    + (" Note that the latest period is partial." if pc.is_partial else "")
                ),
                metric_to_monitor="Period-over-period revenue / target metric",
                assumptions=["Historical periods use consistent reporting boundaries."],
                limitations=["Period comparisons do not prove causal business drivers."],
            )
        )
    if analysis.anomalies.enabled:
        flagged = next((r for r in analysis.anomalies.results if r.enabled and r.outlier_count > 0), None)
        if flagged:
            recs.append(
                BusinessRecommendation(
                    title=f"Inspect {flagged.outlier_count} Statistical Outlier(s) in {flagged.column}",
                    finding=f"{flagged.method.upper()} flagged {flagged.outlier_percentage}% of observations outside [{flagged.lower_bound}, {flagged.upper_bound}].",
                    importance="medium",
                    evidence_ids=["Phase 3 Anomalies"],
                    suggested_action="Confirm whether flagged records reflect legitimate peaks/events or data-entry mistakes.",
                    metric_to_monitor=f"Outlier frequency in {flagged.column}",
                    assumptions=["Fences reflect historical distribution spread."],
                    limitations=["Statistical outliers are not confirmed errors or fraud."],
                )
            )
    if forecast and forecast.status == "success" and forecast.selected_model:
        wape = forecast.selected_model.metrics.wape
        if wape is not None and wape >= 15.0:
            recs.append(
                BusinessRecommendation(
                    title="Plan Buffers for Forecast Uncertainty",
                    finding=f"Selected model ({forecast.selected_model.display_name}) recorded {wape:.1f}% validation WAPE.",
                    importance="medium",
                    evidence_ids=["Phase 4 PredictIQ"],
                    suggested_action="Apply conservative planning margins and track actual-vs-forecast variance as new data arrives.",
                    metric_to_monitor="Rolling WAPE and forecast bias",
                    assumptions=["Empirical error bands are derived from past validation folds."],
                    limitations=["Past validation errors do not guarantee future accuracy."],
                )
            )
    if inventory and inventory.status == "success":
        urgent = [i for i in inventory.items if i.status in {"below_lead_time_demand", "below_reorder_point"}]
        if urgent:
            recs.append(
                BusinessRecommendation(
                    title=f"Prioritize Replenishment Review ({len(urgent)} Item(s))",
                    finding=f"{len(urgent)} item(s) sit below reorder point or lead-time demand based on supplied stock inputs.",
                    importance="high",
                    evidence_ids=["Phase 4 Inventory"],
                    suggested_action="Confirm live warehouse stock, open POs, and supplier lead times before ordering.",
                    metric_to_monitor="Stock coverage periods vs reorder point",
                    assumptions=["Uses supplied stock and lead-time assumptions only."],
                    limitations=["Sales history alone cannot verify real-time stockouts."],
                )
            )
    return recs[:5]


def evaluate_section_availability(
    *,
    report_type: str,
    profile: DatasetProfileResponse,
    analysis: AnalysisRunResponse,
    forecast: ForecastRunResponse | None,
    simulation: SimulationRunResponse | None,
    inventory: InventoryRunResponse | None,
) -> list[SectionAvailabilityItem]:
    defaults = set(REPORT_TYPE_DEFAULTS.get(report_type, []))  # type: ignore[arg-type]
    fc_ok = bool(forecast and forecast.status == "success" and forecast.forecast is not None)
    fc_reason = None if fc_ok else (forecast.suitability.reason if forecast else "Forecasting requires a valid date column, numeric target, and sufficient history.")
    inv_ok = bool(inventory and inventory.status == "success")
    inv_reason = None if inv_ok else (inventory.reason if inventory else "Current stock and lead-time columns or assumptions are missing.")
    sim_ok = bool(simulation and simulation.status == "success")
    sim_reason = None if sim_ok else (simulation.reason if simulation else "Baseline forecast unavailable for scenario simulation.")

    checks: dict[ReportSectionId, tuple[bool, str | None]] = {
        "executive_summary": (True, None),
        "dataset_overview": (True, None),
        "data_quality": (True, None),
        "kpi_analysis": (bool(analysis.overview.kpis), "No KPIs available."),
        "business_performance": (
            bool(analysis.business_analysis.enabled),
            analysis.business_analysis.reason or "No business comparisons available.",
        ),
        "product_analysis": (
            bool(analysis.business_analysis.product_performance),
            "No product column detected in this dataset.",
        ),
        "regional_analysis": (
            bool(analysis.business_analysis.regional_performance),
            "No region or geographic column detected in this dataset.",
        ),
        "historical_trends": (
            bool(analysis.trends.enabled),
            analysis.trends.reason or "No valid date column available for trend analysis.",
        ),
        "correlation_analysis": (
            bool(analysis.correlations.enabled),
            analysis.correlations.reason or "At least two non-constant numeric columns are required.",
        ),
        "anomaly_detection": (
            bool(analysis.anomalies.enabled),
            analysis.anomalies.reason or "No eligible numeric columns for outlier detection.",
        ),
        "forecasting": (fc_ok, fc_reason),
        "model_comparison": (
            bool(forecast and forecast.model_comparison),
            fc_reason,
        ),
        "demand_intelligence": (
            bool(
                forecast
                and forecast.status == "success"
                and (
                    (forecast.grouped_forecasts and forecast.grouped_forecasts.enabled)
                    or (forecast.demand_intelligence and forecast.demand_intelligence.enabled)
                )
            ),
            fc_reason,
        ),
        "what_if_scenarios": (sim_ok, sim_reason),
        "inventory_intelligence": (inv_ok, inv_reason),
        "recommendations": (True, None),
        "methodology_limitations": (True, None),
    }

    items: list[SectionAvailabilityItem] = []
    for sec_id, (label, desc) in SECTION_META.items():
        avail, reason = checks[sec_id]
        items.append(
            SectionAvailabilityItem(
                id=sec_id,
                label=label,
                description=desc,
                available=avail,
                default_enabled=(sec_id in defaults and avail),
                reason=None if avail else reason,
            )
        )
    return items


async def build_report_context(
    *,
    loaded: LoadedDataset,
    role_overrides: dict[str, ColumnRole],
    report_config: ReportConfigRequest,
    analysis_config: AnalysisConfigRequest,
    forecast_config: ForecastConfigRequest,
    inventory_config: InventoryConfigRequest,
    settings: Settings,
    run_ai: bool = False,
) -> NormalizedReportContext:
    """Build complete report bundle from one parsed LoadedDataset without persisting anything."""
    profile = profile_dataset(loaded, preview_limit=5)
    analysis = run_analysis(loaded=loaded, role_overrides=role_overrides, config=analysis_config)
    sensitive_cols = {h.display_name for h in loaded.headers if is_sensitive_column(h.display_name)}
    warnings: list[str] = []

    forecast: ForecastRunResponse | None = None
    simulation: SimulationRunResponse | None = None
    inventory: InventoryRunResponse | None = None

    try:
        forecast = run_forecast(
            loaded=loaded,
            role_overrides=role_overrides,
            config=forecast_config,
            include_grouped=bool(forecast_config.group_by or profile.columns),
        )
    except Exception as exc:
        warnings.append(f"Forecasting skipped ({type(exc).__name__}).")

    if forecast and forecast.status == "success":
        try:
            simulation = run_simulation(
                loaded=loaded,
                role_overrides=role_overrides,
                forecast_config=forecast_config,
                scenario_config=ScenarioConfigRequest(
                    adjustment_percentage=report_config.scenario_adjustment_pct,
                ),
            )
        except Exception as exc:
            warnings.append(f"Scenario simulation skipped ({type(exc).__name__}).")

    try:
        inventory = run_inventory_analysis(
            loaded=loaded,
            role_overrides=role_overrides,
            forecast_config=forecast_config,
            inventory_config=inventory_config,
        )
    except Exception:
        inventory = None

    availability = evaluate_section_availability(
        report_type=report_config.report_type,
        profile=profile,
        analysis=analysis,
        forecast=forecast,
        simulation=simulation,
        inventory=inventory,
    )
    avail_map = {item.id: item.available for item in availability}
    requested = report_config.sections if report_config.sections is not None else REPORT_TYPE_DEFAULTS[report_config.report_type]
    enabled: list[ReportSectionId] = [s for s in requested if avail_map.get(s, False)]
    if not enabled:
        enabled = [item.id for item in availability if item.available][:4]

    recs = _build_deterministic_recommendations(profile, analysis, forecast, inventory)
    ai_commentary: str | None = None
    ai_used = False
    ai_note = (
        "AI commentary is available via Gemini / LangGraph."
        if settings.is_gemini_configured
        else "AI commentary unavailable (GEMINI_API_KEY not configured on backend)."
    )

    if run_ai and report_config.include_ai_insights:
        if not settings.is_gemini_configured:
            ai_note = "AI commentary skipped because GEMINI_API_KEY is not configured; deterministic summary used."
            warnings.append(ai_note)
        else:
            try:
                copilot_ctx = build_copilot_context(
                    loaded=loaded,
                    role_overrides=role_overrides,
                    analysis_config=analysis_config,
                    forecast_config=forecast_config,
                )
                # Bounded multi-agent synthesis reusing Phase 6 graph directly (no duplicate agent system).
                ai_settings = settings.model_copy(
                    update={"langgraph_max_gemini_calls": 2, "langgraph_max_specialist_agents": 2}
                )
                ai_resp = await asyncio.wait_for(
                    run_multi_agent_copilot(
                        copilot_ctx=copilot_ctx,
                        question=(
                            "Provide a concise executive narrative summarizing the key business "
                            "performance findings, notable risks, and forecast outlook for an executive PDF report."
                        ),
                        conversation_history=[ChatHistoryMessage(role="user", content="Prepare executive commentary.")],
                        conversation_id="pdf-report-ai",
                        settings=ai_settings,
                    ),
                    timeout=35.0,
                )
                if ai_resp.status == "success" and ai_resp.message.content.strip():
                    ai_commentary = ai_resp.message.content.strip()
                    ai_used = True
                    ai_note = f"AI executive commentary generated via LangGraph + {settings.gemini_model}."
                    # Merge any additional unique evidence-backed recommendations from Phase 6.
                    seen_titles = {r.title for r in recs}
                    for r in ai_resp.recommendations:
                        if r.title not in seen_titles and len(recs) < 6:
                            recs.append(r)
                            seen_titles.add(r.title)
                else:
                    ai_note = "AI commentary returned empty; deterministic findings included instead."
                    warnings.append(ai_note)
            except Exception as exc:
                ai_note = f"AI commentary unavailable ({type(exc).__name__}); report generated using deterministic verified results."
                warnings.append(ai_note)

    return NormalizedReportContext(
        loaded=loaded,
        report_config=report_config,
        profile=profile,
        analysis=analysis,
        forecast=forecast,
        simulation=simulation,
        inventory=inventory,
        sensitive_columns=sensitive_cols,
        ai_commentary=ai_commentary,
        ai_used=ai_used,
        ai_note=ai_note,
        recommendations=recs,
        available_sections=availability,
        enabled_sections=enabled,
        warnings=list(dict.fromkeys(warnings)),
    )
