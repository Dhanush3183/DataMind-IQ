"""Privacy filtering, sensitive-column detection, and untrusted-data safeguards."""

from __future__ import annotations

import json
import re
from typing import Any

# Token patterns matching columns that commonly hold PII, credentials, or account numbers.
_SENSITIVE_TOKEN_EXACT = {
    "email",
    "phone",
    "mobile",
    "tel",
    "telephone",
    "fax",
    "address",
    "street",
    "ssn",
    "aadhaar",
    "aadhar",
    "pan",
    "passport",
    "password",
    "passwd",
    "secret",
    "token",
    "apikey",
    "iban",
    "cvv",
    "dob",
    "birthdate",
    "zipcode",
    "postcode",
    "postal",
}

_SENSITIVE_SUBSTRINGS = (
    "e_mail",
    "email_address",
    "phone_number",
    "mobile_number",
    "home_address",
    "billing_address",
    "shipping_address",
    "street_address",
    "postal_code",
    "zip_code",
    "password",
    "api_key",
    "access_token",
    "auth_token",
    "account_number",
    "account_no",
    "bank_account",
    "card_number",
    "credit_card",
    "customer_name",
    "client_name",
    "employee_name",
    "full_name",
    "first_name",
    "last_name",
    "person_name",
    "contact_name",
    "date_of_birth",
    "birth_date",
    "social_security",
    "ip_address",
    "national_id",
    "tax_id",
    "license_no",
    "license_number",
)

# Simple control-character scrubber (keeps newline/tab).
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Pattern guarding against accidental echo of Google API key-like tokens.
_SECRET_KEY_RE = re.compile(r"AIza[0-9A-Za-z\-_]{20,}")

REDACTED_PLACEHOLDER = "[redacted — sensitive column]"


def _normalize_col(name: str) -> tuple[str, set[str]]:
    lower = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    parts = {p for p in lower.split("_") if p}
    return lower, parts


def is_sensitive_column(column_name: str) -> bool:
    """Return True if column name suggests PII, credentials, or private identifiers."""
    lower, parts = _normalize_col(column_name)
    if not lower:
        return False
    if parts & _SENSITIVE_TOKEN_EXACT:
        return True
    return any(sub in lower for sub in _SENSITIVE_SUBSTRINGS)


def sanitize_untrusted_text(text: str, max_length: int = 300) -> str:
    """Strip control characters and truncate untrusted dataset text safely."""
    cleaned = _CONTROL_CHARS_RE.sub("", text).replace("\r\n", " ").replace("\r", " ")
    cleaned = _SECRET_KEY_RE.sub("[redacted-key]", cleaned)
    if len(cleaned) > max_length:
        return f"{cleaned[:max_length]}..."
    return cleaned


def redact_if_sensitive(column_name: str, values: list[Any]) -> tuple[list[Any], bool]:
    """Redact raw sample values whenever a column appears privacy-sensitive."""
    if is_sensitive_column(column_name):
        return ([REDACTED_PLACEHOLDER] if values else []), True
    sanitized: list[Any] = []
    for val in values[:5]:
        if isinstance(val, str):
            sanitized.append(sanitize_untrusted_text(val, max_length=100))
        else:
            sanitized.append(val)
    return sanitized, False


def scrub_secrets(text: str, configured_api_key: str | None = None) -> str:
    """Ensure API keys or key-like tokens never appear in outputs or logs."""
    cleaned = _SECRET_KEY_RE.sub("[redacted-key]", text)
    if configured_api_key and len(configured_api_key) >= 8:
        cleaned = cleaned.replace(configured_api_key, "[redacted-key]")
    return cleaned


def cap_tool_payload(payload: dict[str, Any], max_chars: int) -> dict[str, Any]:
    """Ensure serialized tool output stays within a strict character budget."""
    serialized = json.dumps(payload, default=str, ensure_ascii=False)
    if len(serialized) <= max_chars:
        return payload

    # Trim list fields cleanly while keeping summary keys intact.
    trimmed: dict[str, Any] = {}
    for key, val in payload.items():
        if isinstance(val, list) and len(val) > 5:
            trimmed[key] = val[:5]
            trimmed[f"{key}_truncated"] = True
            trimmed[f"{key}_original_count"] = len(val)
        else:
            trimmed[key] = val

    trimmed_json = json.dumps(trimmed, default=str, ensure_ascii=False)
    if len(trimmed_json) <= max_chars:
        return trimmed

    # Hard fallback preserving core status and message summary only.
    return {
        "ok": payload.get("ok", True),
        "truncated": True,
        "summary": str(payload.get("summary") or "Result truncated to stay within Copilot output limits.")[: max_chars // 2],
        "note": "Additional rows/details were omitted to keep the tool response compact.",
    }
