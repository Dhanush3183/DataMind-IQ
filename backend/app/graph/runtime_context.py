"""Request-scoped immutable runtime context passed to LangGraph nodes (no globals)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

from app.config import Settings
from app.services.copilot.context_builder import CopilotDatasetContext


@dataclass
class GraphRuntimeContext:
    """Ephemeral execution context scoped strictly to ONE graph invocation."""

    copilot_ctx: CopilotDatasetContext
    settings: Settings
    gemini_client: Any | None = None
    started_at: float = field(default_factory=time.perf_counter)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _gemini_calls_used: int = field(default=0, init=False, repr=False)
    _tool_calls_used: int = field(default=0, init=False, repr=False)
    _executed_tool_keys: set[str] = field(default_factory=set, init=False, repr=False)

    def try_consume_gemini_call(self) -> bool:
        with self._lock:
            if self._gemini_calls_used >= self.settings.langgraph_max_gemini_calls:
                return False
            self._gemini_calls_used += 1
            return True

    def try_consume_tool_call(self, dedup_key: str | None = None) -> tuple[bool, str | None]:
        with self._lock:
            if dedup_key and dedup_key in self._executed_tool_keys:
                return False, "duplicate_tool_call"
            if self._tool_calls_used >= self.settings.langgraph_max_tool_calls:
                return False, "tool_budget_exceeded"
            self._tool_calls_used += 1
            if dedup_key:
                self._executed_tool_keys.add(dedup_key)
            return True, None

    @property
    def gemini_calls_used(self) -> int:
        with self._lock:
            return self._gemini_calls_used

    @property
    def tool_calls_used(self) -> int:
        with self._lock:
            return self._tool_calls_used

    def elapsed_ms(self) -> int:
        return max(1, int((time.perf_counter() - self.started_at) * 1000))
