"""JSON-safe value conversion utilities for Pandas, NumPy, and Python scalars."""

from __future__ import annotations

import datetime as dt
import decimal
import math
from typing import Any

import numpy as np
import pandas as pd

JsonScalar = str | int | float | bool | None

MAX_DISPLAY_STRING_LENGTH = 500


def is_null_value(value: Any) -> bool:
    """Return True if value represents a true null/missing scalar."""
    if value is None:
        return True
    if isinstance(value, (bool, np.bool_)):
        return False
    if isinstance(value, (float, np.floating)):
        return bool(math.isnan(float(value)) or math.isinf(float(value)))
    if value is pd.NA or value is pd.NaT:
        return True
    try:
        result = pd.isna(value)
        if isinstance(result, (bool, np.bool_)):
            return bool(result)
    except (TypeError, ValueError):
        return False
    return False


def is_missing_cell(value: Any) -> bool:
    """Return True for null, empty string, or whitespace-only string cells."""
    if is_null_value(value):
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def classify_missing_cell(value: Any) -> str | None:
    """Classify a missing cell as 'null', 'empty_string', 'whitespace_only', or None."""
    if is_null_value(value):
        return "null"
    if isinstance(value, str):
        if value == "":
            return "empty_string"
        if value.strip() == "":
            return "whitespace_only"
    return None


def round_safe(value: float | int | np.floating[Any] | None, digits: int = 2) -> float | None:
    """Round a finite float safely; convert NaN/Inf/None to None."""
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    return round(num, digits)


def to_json_scalar(value: Any, max_str_length: int = MAX_DISPLAY_STRING_LENGTH) -> JsonScalar:
    """Convert any Pandas/NumPy/datetime/Python cell value into a strict JSON scalar."""
    if is_null_value(value):
        return None

    # Check bool BEFORE int because bool subclasses int in Python.
    if isinstance(value, (bool, np.bool_)):
        return bool(value)

    if isinstance(value, (int, np.integer)):
        return int(value)

    if isinstance(value, (float, np.floating)):
        num = float(value)
        if not math.isfinite(num):
            return None
        return num

    if isinstance(value, decimal.Decimal):
        num = float(value)
        if not math.isfinite(num):
            return None
        return num

    if isinstance(value, pd.Timestamp):
        if pd.isna(value):
            return None
        return value.isoformat()

    if isinstance(value, dt.datetime):
        return value.isoformat()

    if isinstance(value, dt.date):
        return value.isoformat()

    if isinstance(value, dt.time):
        return value.isoformat()

    if isinstance(value, (bytes, bytearray)):
        text = bytes(value).decode("utf-8", errors="replace")
    elif isinstance(value, str):
        text = value
    else:
        text = str(value)

    if max_str_length > 0 and len(text) > max_str_length:
        return f"{text[:max_str_length]}..."
    return text
