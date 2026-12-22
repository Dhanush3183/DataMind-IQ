"""Business Insights Agent generating structured evidence-grounded recommendations."""

from __future__ import annotations

import time
from typing import Any

from langgraph.runtime import Runtime

from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState


async def business_insights_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    _ = runtime
    """Synthesize prioritized, non-causal recommendations strictly citing verified evidence IDs."""
    started = time.perf_counter()
    evidence = state.get("evidence_registry") or []
    recommendations: list[dict[str, Any]] = []

    for ev in evidence:
        ev_id = str(ev.get("evidence_id") or "")
        tool = ev.get("tool")
        res = ev.get("verified_result") or {}
        if not ev_id or not isinstance(res, dict) or not res.get("ok"):
            continue

        if tool == "compare_periods":
            pct = res.get("percentage_change")
            if isinstance(pct, (int, float)) and pct < -5.0:
                curr_p = res.get("current_period")
                prev_p = res.get("previous_period")
                metric = res.get("metric") or "metric"
                recommendations.append(
                    {
                        "title": f"Investigate period decline in {metric} ({curr_p} vs {prev_p})",
                        "finding": f"Measured {metric} changed by {pct:+.2f}% compared to {prev_p}.",
                        "importance": "high" if pct <= -15.0 else "medium",
                        "evidence_ids": [ev_id],
                        "suggested_action": (
                            f"Review top products, regions, pricing, and availability driving the shift in {curr_p}."
                            + (" Note that the latest period is partial." if res.get("is_partial") else "")
                        ),
                        "metric_to_monitor": f"Period-over-period {metric}",
                        "assumptions": ["Historical comparison assumes consistent reporting across both periods."],
                        "limitations": ["Period change alone does not identify the root business cause."],
                    }
                )

        elif tool == "compare_groups":
            rows = res.get("results") or []
            if rows and res.get("sort") == "descending":
                leader = rows[0]
                share = leader.get("contribution_pct")
                if isinstance(share, (int, float)) and share >= 40.0:
                    grp_col = res.get("group_by") or "group"
                    metric = res.get("metric") or "metric"
                    recommendations.append(
                        {
                            "title": f"Monitor concentration in top {grp_col}: {leader.get('group')}",
                            "finding": f"'{leader.get('group')}' represents {share:.1f}% of {metric} among compared records.",
                            "importance": "medium",
                            "evidence_ids": [ev_id],
                            "suggested_action": f"Assess supply continuity, pricing resilience, and growth opportunities across lower-ranked {grp_col} segments.",
                            "metric_to_monitor": f"{grp_col} contribution share (%)",
                            "assumptions": ["Share reflects the filtered, non-missing grouped records."],
                            "limitations": ["High concentration indicates exposure, not confirmed operational risk."],
                        }
                    )

        elif tool == "inspect_anomalies":
            cnt = res.get("outlier_count") or 0
            if cnt > 0:
                col = res.get("column") or "metric"
                recommendations.append(
                    {
                        "title": f"Review {cnt} statistical outlier(s) in {col}",
                        "finding": f"{str(res.get('method', 'iqr')).upper()} flagged {cnt} observation(s) ({res.get('outlier_percentage')}%) outside [{res.get('lower_bound')}, {res.get('upper_bound')}].",
                        "importance": "medium",
                        "evidence_ids": [ev_id],
                        "suggested_action": f"Inspect source records to confirm whether extreme {col} entries reflect valid events (e.g., promotions, bulk orders) or data-entry errors.",
                        "metric_to_monitor": f"Outlier count and distribution of {col}",
                        "assumptions": ["Statistical fences measure unusual magnitude relative to historical spread."],
                        "limitations": ["Outliers are not confirmed errors or fraud."],
                    }
                )

        elif tool == "run_forecast":
            sm = res.get("selected_model") or {}
            wape = (sm.get("metrics") or {}).get("wape")
            if isinstance(wape, (int, float)) and wape >= 20.0:
                recommendations.append(
                    {
                        "title": f"Account for higher forecast error on {res.get('target_column')}",
                        "finding": f"Selected model ({sm.get('name')}) recorded {wape:.1f}% validation WAPE across historical folds.",
                        "importance": "medium",
                        "evidence_ids": [ev_id],
                        "suggested_action": "Use wider planning buffers and monitor actual outcomes closely as new periods arrive.",
                        "metric_to_monitor": "Rolling forecast WAPE and actual-vs-forecast variance",
                        "assumptions": ["Future uncertainty may exceed historical validation error."],
                        "limitations": ["Empirical error metrics reflect past folds only and do not guarantee future accuracy."],
                    }
                )

        elif tool == "analyze_inventory":
            items = res.get("items") or []
            urgent = [i for i in items if i.get("status") in {"below_lead_time_demand", "below_reorder_point"}]
            if urgent:
                names = ", ".join(str(i.get("group")) for i in urgent[:3])
                recommendations.append(
                    {
                        "title": f"Review replenishment for {len(urgent)} item(s)",
                        "finding": f"{names} fall below reorder point or expected lead-time demand based on supplied stock and lead-time assumptions.",
                        "importance": "high",
                        "evidence_ids": [ev_id],
                        "suggested_action": "Verify live physical stock, pending purchase orders, and supplier lead times before placing replenishment orders.",
                        "metric_to_monitor": "Stock coverage periods and available vs reorder point",
                        "assumptions": ["Calculations rely directly on user- or dataset-supplied stock and lead-time values."],
                        "limitations": ["Sales history alone cannot verify real-time warehouse availability."],
                    }
                )

        elif tool == "get_dataset_overview":
            qsum = res.get("quality_summary") or {}
            if qsum.get("completeness_status") in {"warning", "needs_review"} or (qsum.get("duplicate_rows") or 0) > 0:
                recommendations.append(
                    {
                        "title": "Address dataset quality warnings before executive reporting",
                        "finding": f"Detected {res.get('dataset', {}).get('missing_cells', 0)} missing cells and {res.get('dataset', {}).get('duplicate_rows', 0)} duplicate row(s).",
                        "importance": "medium",
                        "evidence_ids": [ev_id],
                        "suggested_action": "Review missing values, duplicate rows, and column role mappings in the Data Analysis workspace.",
                        "metric_to_monitor": "Dataset completeness (%) and duplicate row count",
                        "assumptions": ["Duplicates are detected using exact row matching without mutating source data."],
                        "limitations": ["Some repeated rows may represent legitimate identical transactions."],
                    }
                )

    # Deduplicate by title and keep highest-priority recommendations (cap at 4).
    prio = {"high": 0, "medium": 1, "low": 2}
    recommendations.sort(key=lambda r: prio.get(r["importance"], 2))
    deduped: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for rec in recommendations:
        if rec["title"] not in seen_titles:
            seen_titles.add(rec["title"])
            deduped.append(rec)
        if len(deduped) >= 4:
            break

    elapsed = max(1, int((time.perf_counter() - started) * 1000))
    summary = (
        f"Prepared {len(deduped)} evidence-backed recommendation(s)."
        if deduped
        else "No additional risk/action recommendations warranted beyond factual summary."
    )
    return {
        "business_insights": deduped,
        "active_agents": ["business_insights"] if deduped else [],
        "agent_activity": [
            {
                "agent": "business_insights",
                "display_name": "Business Insights Agent",
                "phase": "post",
                "status": "completed",
                "summary": summary,
                "tool_calls_count": 0,
                "duration_ms": elapsed,
            }
        ],
        "graph_steps": 1,
    }
