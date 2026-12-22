"""Shared, permission-enforced specialist tool execution helper."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from app.agents.permissions import AGENT_DISPLAY_NAMES, is_tool_allowed_for_agent
from app.graph.runtime_context import GraphRuntimeContext
from app.services.copilot.tool_dispatcher import dispatch_tool_call


def _run_specialist_tools_sync(
    *,
    agent_name: str,
    task: dict[str, Any],
    runtime: GraphRuntimeContext,
    injected_args_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    display_name = AGENT_DISPLAY_NAMES.get(agent_name, agent_name)
    objective = str(task.get("objective") or "Analyze dataset")
    phase = str(task.get("phase") or "primary")
    planned_tools = task.get("required_tools") or []

    findings: list[dict[str, Any]] = []
    evidence_items: list[dict[str, Any]] = []
    visualizations: list[dict[str, Any]] = []
    tool_calls_log: list[dict[str, Any]] = []
    used_tools: list[str] = []
    warnings: list[str] = []
    limitations: list[str] = []

    if not planned_tools:
        elapsed = max(1, int((time.perf_counter() - started) * 1000))
        return {
            "agent_results": [
                {
                    "agent": agent_name,
                    "display_name": display_name,
                    "phase": phase,
                    "objective": objective,
                    "status": "skipped",
                    "task_summary": "No approved tools were assigned for this task.",
                    "findings": [],
                    "evidence_items": [],
                    "tool_calls": [],
                    "limitations": [],
                    "warnings": [],
                    "duration_ms": elapsed,
                }
            ],
            "agent_activity": [
                {
                    "agent": agent_name,
                    "display_name": display_name,
                    "phase": phase,
                    "status": "skipped",
                    "summary": "No tools assigned.",
                    "tool_calls_count": 0,
                    "duration_ms": elapsed,
                }
            ],
            "graph_steps": 1,
        }

    ok_count = 0
    fail_count = 0

    for tc in planned_tools:
        tool_name = str(tc.get("name") or "").strip()
        raw_args = dict(tc.get("arguments") or {}) if isinstance(tc.get("arguments"), dict) else {}

        # Apply validated sequential dependency injections (e.g. top-N products into run_forecast).
        if injected_args_override and tool_name == "run_forecast":
            for k, v in injected_args_override.items():
                if v is not None:
                    raw_args[k] = v

        # Hard permission check — independent of Supervisor planner.
        if not is_tool_allowed_for_agent(agent_name, tool_name):
            warnings.append(
                f"{display_name} blocked unauthorized tool request '{tool_name[:60]}'."
            )
            fail_count += 1
            continue

        dedup_key = f"{tool_name}:{json.dumps(raw_args, sort_keys=True, default=str)}"
        allowed_budget, reason = runtime.try_consume_tool_call(dedup_key=dedup_key)
        if not allowed_budget:
            if reason == "duplicate_tool_call":
                continue
            warnings.append(
                f"Tool budget ({runtime.settings.langgraph_max_tool_calls}) reached; skipped remaining tool '{tool_name}'."
            )
            break

        dispatch_res = dispatch_tool_call(
            ctx=runtime.copilot_ctx,
            tool_name=tool_name,
            raw_args=raw_args,
            max_output_chars=runtime.settings.copilot_max_tool_output_chars,
            configured_api_key=runtime.settings.gemini_api_key,
        )

        used_tools.append(dispatch_res.tool_name)
        tool_calls_log.append(
            {
                "tool": dispatch_res.tool_name,
                "arguments": raw_args,
                "ok": dispatch_res.ok,
            }
        )

        if dispatch_res.ok:
            ok_count += 1
            findings.append(
                {
                    "tool": dispatch_res.tool_name,
                    "payload": dispatch_res.response_payload,
                }
            )
            if dispatch_res.evidence is not None:
                ev_dict = dispatch_res.evidence.model_dump()
                ev_dict["source_agent"] = agent_name
                ev_dict["verified_result"] = dispatch_res.response_payload
                ev_dict["limitations"] = []
                caveat = dispatch_res.response_payload.get("caveat")
                if isinstance(caveat, str) and caveat:
                    ev_dict["limitations"].append(caveat)
                    limitations.append(caveat)
                evidence_items.append(ev_dict)
            if dispatch_res.visualization is not None:
                visualizations.append(dispatch_res.visualization.model_dump())
        else:
            fail_count += 1
            err_text = str(dispatch_res.response_payload.get("error") or "Tool execution failed.")
            limitations.append(f"{dispatch_res.tool_name}: {err_text}")
            warnings.append(f"{display_name} ({dispatch_res.tool_name}): {err_text}")

    elapsed = max(1, int((time.perf_counter() - started) * 1000))
    if ok_count > 0:
        status = "completed"
        summary = f"Completed {ok_count} verified tool call(s)" + (
            f" ({fail_count} unavailable/failed)." if fail_count else "."
        )
    elif fail_count > 0:
        status = "failed"
        summary = f"Could not complete task ({fail_count} tool call(s) failed or unavailable)."
    else:
        status = "skipped"
        summary = "Skipped duplicate or over-budget tool call(s)."

    return {
        "agent_results": [
            {
                "agent": agent_name,
                "display_name": display_name,
                "phase": phase,
                "objective": objective,
                "status": status,
                "task_summary": summary,
                "findings": findings,
                "evidence_items": evidence_items,
                "tool_calls": tool_calls_log,
                "limitations": list(dict.fromkeys(limitations)),
                "warnings": list(dict.fromkeys(warnings)),
                "duration_ms": elapsed,
            }
        ],
        "agent_activity": [
            {
                "agent": agent_name,
                "display_name": display_name,
                "phase": phase,
                "status": status,
                "summary": summary,
                "tool_calls_count": ok_count + fail_count,
                "duration_ms": elapsed,
            }
        ],
        "visualization_specs": visualizations,
        "used_tools": list(dict.fromkeys(used_tools)),
        "warnings": list(dict.fromkeys(warnings)),
        "tool_calls_count": ok_count + fail_count,
        "graph_steps": 1,
    }


async def execute_specialist_task(
    *,
    agent_name: str,
    task: dict[str, Any],
    runtime: GraphRuntimeContext,
    injected_args_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute one specialist agent's validated tool calls off the event loop safely."""
    return await asyncio.to_thread(
        _run_specialist_tools_sync,
        agent_name=agent_name,
        task=task,
        runtime=runtime,
        injected_args_override=injected_args_override,
    )
