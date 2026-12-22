"""Final response validation and safety cleanup for Copilot outputs."""

from __future__ import annotations

from app.schemas.copilot import CopilotVisualization
from app.services.copilot.privacy_filter import scrub_secrets

MAX_RESPONSE_CHARS = 12000
MAX_FOLLOWUPS = 3


def validate_assistant_text(raw_text: str, configured_api_key: str | None = None) -> str:
    """Clean, scrub secrets, and bound assistant text before returning to client."""
    cleaned = scrub_secrets((raw_text or "").strip(), configured_api_key=configured_api_key)
    if not cleaned:
        return (
            "I could not generate a complete explanation from the available tool outputs. "
            "Please try rephrasing your question or verify the selected columns."
        )
    if len(cleaned) > MAX_RESPONSE_CHARS:
        return f"{cleaned[:MAX_RESPONSE_CHARS]}\n\n*(Response trimmed for length.)*"
    return cleaned


def validate_followups(items: list[str], configured_api_key: str | None = None) -> list[str]:
    result: list[str] = []
    for item in items:
        text = scrub_secrets(str(item).strip(), configured_api_key=configured_api_key)
        if not text:
            continue
        if len(text) > 160:
            text = f"{text[:157]}..."
        if text not in result:
            result.append(text)
        if len(result) >= MAX_FOLLOWUPS:
            break
    return result


def validate_visualization(viz: CopilotVisualization | None) -> CopilotVisualization | None:
    """Ensure visualization payload contains non-empty bounded Plotly-ready data."""
    if viz is None:
        return None
    if viz.chart_type == "heatmap":
        if not viz.heatmap or not viz.heatmap.x_labels or not viz.heatmap.z:
            return None
        return viz
    if not viz.series or all(len(s.x) == 0 for s in viz.series):
        return None
    # Guard against oversized series payloads.
    for s in viz.series:
        if len(s.x) > 250 or len(s.y) > 250:
            s.x = s.x[:250]
            s.y = s.y[:250]
    return viz
