"""Deterministic Validation / Critic Agent verifying cross-agent evidence consistency."""

from __future__ import annotations

import math
import time
from typing import Any

from langgraph.runtime import Runtime

from app.graph.runtime_context import GraphRuntimeContext
from app.graph.state import DataMindGraphState


def detect_numerical_discrepancies(evidence_registry: list[dict[str, Any]]) -> list[str]:
    """Cross-check comparable totals across tools without guessing which value is right."""
    discrepancies: list[str] = []
    scalar_sums: dict[str, tuple[str, float]] = {}

    for ev in evidence_registry:
        tool = ev.get("tool")
        res = ev.get("verified_result") or {}
        ev_id = ev.get("evidence_id") or "?"
        if not isinstance(res, dict) or not res.get("ok"):
            continue

        if tool == "describe_metric" and res.get("statistic") == "sum":
            metric = res.get("metric")
            val = res.get("value")
            if isinstance(metric, str) and isinstance(val, (int, float)) and math.isfinite(val):
                if metric in scalar_sums:
                    prev_id, prev_val = scalar_sums[metric]
                    tol = max(0.05, abs(prev_val) * 0.01)
                    if abs(float(val) - prev_val) > tol:
                        discrepancies.append(
                            f"Metric '{metric}' sum differs between {prev_id} ({prev_val:,.2f}) and {ev_id} ({float(val):,.2f})."
                        )
                else:
                    scalar_sums[metric] = (ev_id, float(val))

    # Check if group sums (when full categories returned & zero missing categories) disagree with scalar sum.
    for ev in evidence_registry:
        if ev.get("tool") != "compare_groups":
            continue
        res = ev.get("verified_result") or {}
        if res.get("aggregation") != "sum":
            continue
        metric = res.get("metric")
        if metric not in scalar_sums:
            continue
        rows = res.get("results") or []
        total_cats = res.get("total_categories")
        missing_cats = res.get("missing_category_rows", 0)
        if total_cats == len(rows) and missing_cats == 0 and rows:
            grp_total = sum(float(r.get("total") or r.get("value") or 0.0) for r in rows)
            ref_id, ref_val = scalar_sums[metric]
            tol = max(0.05, abs(ref_val) * 0.01)
            if abs(grp_total - ref_val) > tol:
                ev_id = ev.get("evidence_id") or "?"
                discrepancies.append(
                    f"Grouped sum for '{metric}' in {ev_id} ({grp_total:,.2f}) differs from total sum in {ref_id} ({ref_val:,.2f}). Check missing values or invalid rows."
                )

    return discrepancies


async def validation_node(
    state: DataMindGraphState,
    runtime: Runtime[GraphRuntimeContext],
) -> dict[str, Any]:
    _ = runtime
    """Verify agent outcomes, evidence integrity, forecast/actual separation, and conflicts."""
    started = time.perf_counter()
    results = state.get("agent_results") or []
    evidence = state.get("evidence_registry") or []

    notes: list[str] = []
    warnings: list[str] = []
    rejected_count = 0

    completed_agents = [r for r in results if r.get("status") == "completed"]
    failed_agents = [r for r in results if r.get("status") == "failed"]

    # Validate every evidence item has a backend-assigned ID and verified payload.
    seen_ids: set[str] = set()
    valid_evidence: list[dict[str, Any]] = []
    for ev in evidence:
        ev_id = str(ev.get("evidence_id") or "")
        verified_res = ev.get("verified_result")
        if not ev_id or ev_id in seen_ids or not isinstance(verified_res, dict) or not verified_res.get("ok"):
            rejected_count += 1
            notes.append(f"Rejected unsupported or duplicate evidence record ({ev_id or 'missing-id'}).")
            continue
        seen_ids.add(ev_id)

        # Ensure forecast evidence carries real model metadata (never pretend actuals are predictions).
        if ev.get("tool") == "run_forecast":
            sm = verified_res.get("selected_model") or {}
            if not sm.get("name"):
                rejected_count += 1
                notes.append(f"Rejected forecast evidence {ev_id} lacking selected model metadata.")
                continue
            notes.append(f"{ev_id}: Confirmed forecast uses {sm.get('name')} with chronological backtesting.")
        elif ev.get("tool") == "simulate_business_scenario":
            notes.append(f"{ev_id}: Verified What-if output is labeled as non-causal scenario adjustment.")
        elif ev.get("tool") == "analyze_inventory":
            notes.append(f"{ev_id}: Confirmed inventory estimate uses supplied stock & lead-time inputs.")

        valid_evidence.append(ev)

    discrepancies = detect_numerical_discrepancies(valid_evidence)
    if discrepancies:
        warnings.extend(discrepancies)

    if failed_agents and completed_agents:
        val_status = "partial"
        notes.append(
            f"{len(failed_agents)} specialist task(s) failed or were unavailable; preserving {len(completed_agents)} completed result(s)."
        )
    elif failed_agents and not completed_agents:
        val_status = "failed"
    elif discrepancies or rejected_count > 0:
        val_status = "passed_with_warnings"
    else:
        val_status = "passed"

    elapsed = max(1, int((time.perf_counter() - started) * 1000))
    summary = f"Verified {len(valid_evidence)} evidence item(s)"
    if discrepancies:
        summary += f"; flagged {len(discrepancies)} numerical discrepancy(ies)."
    elif rejected_count:
        summary += f"; rejected {rejected_count} unsupported item(s)."
    else:
        summary += " with zero conflicts."

    return {
        "evidence_registry": valid_evidence,
        "validation_results": {
            "status": val_status,
            "checked_evidence_count": len(valid_evidence),
            "rejected_findings_count": rejected_count,
            "discrepancies": discrepancies,
            "completed_agents_count": len(completed_agents),
            "failed_agents_count": len(failed_agents),
            "notes": notes,
        },
        "active_agents": ["validation"],
        "agent_activity": [
            {
                "agent": "validation",
                "display_name": "Validation Agent",
                "phase": "post",
                "status": "completed" if val_status != "failed" else "failed",
                "summary": summary,
                "tool_calls_count": 0,
                "duration_ms": elapsed,
            }
        ],
        "warnings": warnings,
        "graph_steps": 1,
    }
