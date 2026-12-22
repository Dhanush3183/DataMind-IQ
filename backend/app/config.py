"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

BACKEND_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BACKEND_ROOT / ".env", override=False)

# Strictly prevent external LangSmith/LangChain tracing of user prompts or metadata.
os.environ.setdefault("LANGSMITH_TRACING", "false")
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")

DEFAULT_ALLOWED_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def parse_allowed_origins(raw_value: str | None) -> list[str]:
    """Parse a comma-separated ALLOWED_ORIGINS string into normalized origins."""
    if raw_value is None:
        return list(DEFAULT_ALLOWED_ORIGINS)

    origins: list[str] = []
    for item in raw_value.split(","):
        cleaned = item.strip().rstrip("/")
        if cleaned:
            origins.append(cleaned)
    return origins


def _parse_positive_int(env_name: str, default: int) -> int:
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{env_name} must be a valid integer.") from exc
    if value <= 0:
        raise ValueError(f"{env_name} must be greater than zero.")
    return value


def _parse_float_range(env_name: str, default: float, min_val: float, max_val: float) -> float:
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{env_name} must be a valid number.") from exc
    if value < min_val or value > max_val:
        raise ValueError(f"{env_name} must be between {min_val} and {max_val}.")
    return value


class Settings(BaseModel):
    """Validated runtime settings for the DataMind IQ API."""

    app_name: str = "DataMind IQ API"
    service_name: str = "datamind-iq-api"
    version: str = "0.1.0"
    environment: str = Field(default="development")
    allowed_origins: list[str] = Field(
        default_factory=lambda: list(DEFAULT_ALLOWED_ORIGINS)
    )
    api_v1_prefix: str = "/api/v1"

    # Phase 2 upload & profiling limits.
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    max_dataset_rows: int = Field(default=50000, ge=1, le=500000)
    max_dataset_columns: int = Field(default=30, ge=1, le=200)
    max_preview_rows: int = Field(default=100, ge=1, le=500)

    # XLSX archive safety limits (zip-bomb mitigation).
    max_xlsx_uncompressed_mb: int = Field(default=50, ge=1, le=250)
    max_xlsx_zip_entries: int = Field(default=500, ge=10, le=5000)
    max_xlsx_compression_ratio: float = Field(default=100.0, ge=5.0, le=1000.0)

    # Phase 5 Gemini AI Copilot settings (API key strictly server-side, omitted from repr).
    gemini_api_key: str | None = Field(default=None, repr=False, exclude=True)
    gemini_model: str = Field(default="gemini-4-hydrogen", min_length=1, max_length=100)
    gemini_temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    gemini_request_timeout_seconds: int = Field(default=35, ge=5, le=120)
    gemini_max_output_tokens: int = Field(default=2048, ge=128, le=8192)
    gemini_max_tool_rounds: int = Field(default=3, ge=1, le=5)
    copilot_max_history_turns: int = Field(default=10, ge=1, le=25)
    copilot_max_question_length: int = Field(default=2000, ge=50, le=8000)
    copilot_rate_limit_per_minute: int = Field(default=5, ge=1, le=120)
    copilot_max_active_requests: int = Field(default=4, ge=1, le=32)
    copilot_max_tool_output_chars: int = Field(default=12000, ge=1000, le=50000)

    # Phase 6 LangGraph multi-agent orchestration limits (stateless, no checkpointer).
    langgraph_max_specialist_agents: int = Field(default=3, ge=1, le=5)
    langgraph_max_tool_calls: int = Field(default=8, ge=1, le=20)
    langgraph_max_graph_steps: int = Field(default=12, ge=4, le=30)
    langgraph_max_replans: int = Field(default=1, ge=0, le=2)
    langgraph_max_gemini_calls: int = Field(default=3, ge=1, le=6)
    langgraph_request_timeout_seconds: int = Field(default=45, ge=10, le=120)
    langgraph_max_parallel_agents: int = Field(default=3, ge=1, le=5)

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_xlsx_uncompressed_bytes(self) -> int:
        return self.max_xlsx_uncompressed_mb * 1024 * 1024

    @field_validator("environment")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        return normalized or "development"

    @field_validator("allowed_origins")
    @classmethod
    def validate_allowed_origins(cls, origins: list[str]) -> list[str]:
        if not origins:
            raise ValueError("ALLOWED_ORIGINS must contain at least one valid origin.")

        normalized: list[str] = []
        for origin in origins:
            cleaned = origin.strip().rstrip("/")
            if cleaned == "*":
                raise ValueError(
                    "Wildcard '*' is not permitted in ALLOWED_ORIGINS. "
                    "Specify explicit frontend origins instead."
                )

            parsed = urlparse(cleaned)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(
                    f"Invalid origin '{origin}'. Origins must include http:// or https:// and a host."
                )
            if parsed.path or parsed.params or parsed.query or parsed.fragment:
                raise ValueError(
                    f"Invalid origin '{origin}'. Origins must not contain paths, query strings, or fragments."
                )
            if cleaned not in normalized:
                normalized.append(cleaned)

        return normalized


def get_settings() -> Settings:
    """Build a Settings instance from the current environment."""
    raw_gemini_key = os.getenv("GEMINI_API_KEY")
    cleaned_key = raw_gemini_key.strip() if raw_gemini_key and raw_gemini_key.strip() else None
    raw_model = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"

    return Settings(
        environment=os.getenv("ENVIRONMENT", "development"),
        allowed_origins=parse_allowed_origins(os.getenv("ALLOWED_ORIGINS")),
        max_upload_size_mb=_parse_positive_int("MAX_UPLOAD_SIZE_MB", 10),
        max_dataset_rows=_parse_positive_int("MAX_DATASET_ROWS", 50000),
        max_dataset_columns=_parse_positive_int("MAX_DATASET_COLUMNS", 30),
        max_preview_rows=_parse_positive_int("MAX_PREVIEW_ROWS", 100),
        max_xlsx_uncompressed_mb=_parse_positive_int("MAX_XLSX_UNCOMPRESSED_MB", 50),
        gemini_api_key=cleaned_key,
        gemini_model=raw_model,
        gemini_temperature=_parse_float_range("GEMINI_TEMPERATURE", 0.1, 0.0, 1.0),
        gemini_request_timeout_seconds=_parse_positive_int("GEMINI_REQUEST_TIMEOUT_SECONDS", 35),
        gemini_max_output_tokens=_parse_positive_int("GEMINI_MAX_OUTPUT_TOKENS", 2048),
        gemini_max_tool_rounds=_parse_positive_int("GEMINI_MAX_TOOL_ROUNDS", 3),
        copilot_max_history_turns=_parse_positive_int("COPILOT_MAX_HISTORY_TURNS", 10),
        copilot_max_question_length=_parse_positive_int("COPILOT_MAX_QUESTION_LENGTH", 2000),
        copilot_rate_limit_per_minute=_parse_positive_int("COPILOT_RATE_LIMIT_PER_MINUTE", 5),
        copilot_max_active_requests=_parse_positive_int("COPILOT_MAX_ACTIVE_REQUESTS", 4),
        copilot_max_tool_output_chars=_parse_positive_int("COPILOT_MAX_TOOL_OUTPUT_CHARS", 12000),
        langgraph_max_specialist_agents=_parse_positive_int("LANGGRAPH_MAX_SPECIALIST_AGENTS", 3),
        langgraph_max_tool_calls=_parse_positive_int("LANGGRAPH_MAX_TOOL_CALLS", 8),
        langgraph_max_graph_steps=_parse_positive_int("LANGGRAPH_MAX_GRAPH_STEPS", 12),
        langgraph_max_replans=_parse_positive_int("LANGGRAPH_MAX_REPLANS", 1),
        langgraph_max_gemini_calls=_parse_positive_int("LANGGRAPH_MAX_GEMINI_CALLS", 3),
        langgraph_request_timeout_seconds=_parse_positive_int("LANGGRAPH_REQUEST_TIMEOUT_SECONDS", 45),
        langgraph_max_parallel_agents=_parse_positive_int("LANGGRAPH_MAX_PARALLEL_AGENTS", 3),
    )
