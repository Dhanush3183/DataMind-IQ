"""Domain exceptions mapped cleanly to structured HTTP error responses."""

from __future__ import annotations


class DatasetProcessingError(Exception):
    """Expected validation or parsing error raised during dataset ingestion."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class CopilotServiceError(Exception):
    """Safe, user-facing error raised by the Gemini Copilot service layer."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
