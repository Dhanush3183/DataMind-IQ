"""PDF byte integrity validation ensuring every response is a valid non-empty PDF."""

from __future__ import annotations

import re

_PAGE_OBJ_RE = re.compile(rb"/Type\s*/Page(?![A-Za-z])")
MAX_PDF_BYTES = 20 * 1024 * 1024  # 20 MB defensive ceiling.


def validate_pdf_bytes(pdf_bytes: bytes) -> int:
    """Validate PDF magic header, EOF marker, size bounds, and return page count."""
    if not pdf_bytes or len(pdf_bytes) < 200:
        raise ValueError("Generated PDF buffer was empty or unexpectedly small.")
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise ValueError("Generated PDF exceeds the maximum allowed report size.")
    if not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("Generated output did not start with a valid PDF header.")
    if b"%%EOF" not in pdf_bytes[-2048:]:
        raise ValueError("Generated PDF is missing its trailing EOF marker.")
    page_count = len(_PAGE_OBJ_RE.findall(pdf_bytes))
    if page_count < 1:
        raise ValueError("Generated PDF contains zero pages.")
    return page_count
