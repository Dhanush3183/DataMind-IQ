"""Pure state reducers for safely merging concurrent LangGraph specialist outputs."""

from __future__ import annotations

from typing import Any


def add_int(current: int | None, update: int | None) -> int:
    return (current or 0) + (update or 0)


def merge_unique_strings(current: list[str] | None, update: list[str] | None) -> list[str]:
    merged = list(current or [])
    for item in update or []:
        if item and item not in merged:
            merged.append(item)
    return merged


def merge_append_dicts(
    current: list[dict[str, Any]] | None,
    update: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Append dict payloads while deduplicating visualization specs by title."""
    merged = list(current or [])
    seen_titles = {str(item.get("title")) for item in merged if item.get("title")}
    for item in update or []:
        title = item.get("title")
        if title:
            if str(title) in seen_titles:
                continue
            seen_titles.add(str(title))
        merged.append(item)
    return merged


def merge_agent_results(
    current: list[dict[str, Any]] | None,
    update: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Merge specialist outputs while avoiding duplicate identical agent+objective records."""
    merged = list(current or [])
    seen = {(r.get("agent"), r.get("objective"), r.get("phase")) for r in merged}
    for rec in update or []:
        key = (rec.get("agent"), rec.get("objective"), rec.get("phase"))
        if key not in seen:
            seen.add(key)
            merged.append(rec)
    return merged


def merge_agent_activity(
    current: list[dict[str, Any]] | None,
    update: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Merge high-level agent activity items (updating status in place if agent repeats)."""
    merged = list(current or [])
    idx_by_key = {(item.get("agent"), item.get("phase", "primary")): i for i, item in enumerate(merged)}
    for item in update or []:
        key = (item.get("agent"), item.get("phase", "primary"))
        if key in idx_by_key:
            merged[idx_by_key[key]] = item
        else:
            idx_by_key[key] = len(merged)
            merged.append(item)
    return merged
