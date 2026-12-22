"""Secure manual tool dispatcher validating Gemini calls against COPILOT_TOOLS."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.schemas.copilot import CopilotEvidenceItem, CopilotVisualization
from app.services.copilot.context_builder import CopilotDatasetContext
from app.services.copilot.privacy_filter import cap_tool_payload, scrub_secrets
from app.services.copilot.response_validator import validate_visualization
from app.services.copilot.tool_registry import COPILOT_TOOLS


@dataclass
class DispatchResult:
    """Validated result of one manually dispatched tool call."""

    tool_name: str
    ok: bool
    response_payload: dict[str, Any]
    evidence: CopilotEvidenceItem | None = None
    visualization: CopilotVisualization | None = None


def dispatch_tool_call(
    *,
    ctx: CopilotDatasetContext,
    tool_name: str,
    raw_args: dict[str, Any] | None,
    max_output_chars: int = 12000,
    configured_api_key: str | None = None,
) -> DispatchResult:
    """Inspect, validate, and execute an allowlisted analytical tool safely."""
    safe_name = (tool_name or "").strip()
    spec = COPILOT_TOOLS.get(safe_name)
    if spec is None:
        return DispatchResult(
            tool_name=safe_name[:80],
            ok=False,
            response_payload={
                "ok": False,
                "error": (
                    f"Tool '{safe_name[:80]}' is not permitted. "
                    "Use only approved DataMind analytical tools."
                ),
            },
        )

    args_dict = raw_args if isinstance(raw_args, dict) else {}
    try:
        validated_args = spec.args_model.model_validate(args_dict)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {}
        field_loc = ".".join(str(p) for p in first_err.get("loc", []))
        msg = first_err.get("msg", "invalid argument")
        return DispatchResult(
            tool_name=safe_name,
            ok=False,
            response_payload={
                "ok": False,
                "error": (
                    f"Invalid arguments for '{safe_name}'"
                    + (f" ({field_loc})" if field_loc else "")
                    + f": {msg}."
                ),
            },
        )

    try:
        output = spec.handler(ctx, validated_args)
    except Exception as exc:
        safe_msg = scrub_secrets(
            f"Tool '{safe_name}' could not complete due to {type(exc).__name__}.",
            configured_api_key=configured_api_key,
        )
        return DispatchResult(
            tool_name=safe_name,
            ok=False,
            response_payload={"ok": False, "error": safe_msg},
        )

    capped = cap_tool_payload(output.payload, max_chars=max_output_chars)
    viz = validate_visualization(output.visualization)
    return DispatchResult(
        tool_name=safe_name,
        ok=bool(output.payload.get("ok", True)),
        response_payload=capped,
        evidence=output.evidence,
        visualization=viz,
    )
