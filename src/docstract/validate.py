"""Normalization, JSON repair, and post-extraction validation.

This module is pure logic: it runs on any machine and is fully covered by tests.
It is also the part most worth porting 1:1 to Swift in the iOS phase.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ValidationError

# --------------------------------------------------------------------------- dates

# Day-first is preferred for ambiguous dates (EU convention). Documented in README.
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d/%m/%y",
    "%m/%d/%Y",  # only matches when day-first parsing fails (e.g. 04/25/2026)
    "%d %B %Y",
    "%d %b %Y",
)


def normalize_date(value: str | None) -> str | None:
    """Best-effort parse of a date string into ISO YYYY-MM-DD. Returns None if unparseable."""
    if not value:
        return None
    value = value.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None


# ------------------------------------------------------------------------- amounts

_AMOUNT_RE = re.compile(r"-?\d{1,3}(?:[.,\s]\d{3})*(?:[.,]\d{1,2})?|-?\d+(?:[.,]\d{1,2})?")


def normalize_amount(value: str | float | int | None) -> float | None:
    """Parse a monetary amount, handling both European ('1.234,56') and
    US ('1,234.56') conventions. Returns None if unparseable."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    s = value.strip().replace("\u00a0", " ")
    s = re.sub(r"[^\d.,\-\s]", "", s).strip()
    if not s:
        return None
    # Decide which separator is the decimal one: the *last* of '.' or ','.
    last_dot, last_comma = s.rfind("."), s.rfind(",")
    if last_dot == -1 and last_comma == -1:
        try:
            return round(float(s.replace(" ", "")), 2)
        except ValueError:
            return None
    decimal_sep = "." if last_dot > last_comma else ","
    thousand_sep = "," if decimal_sep == "." else "."
    s = s.replace(" ", "").replace(thousand_sep, "")
    s = s.replace(decimal_sep, ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


_CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "£": "GBP", "¥": "JPY", "CHF": "CHF"}


def infer_currency(text: str) -> str | None:
    for symbol, code in _CURRENCY_SYMBOLS.items():
        if symbol in text:
            return code
    m = re.search(r"\b(EUR|USD|GBP|CHF|JPY)\b", text, re.IGNORECASE)
    return m.group(1).upper() if m else None


# --------------------------------------------------------------------- JSON repair


def extract_first_json(text: str) -> dict[str, Any]:
    """Extract the first balanced JSON object from model output.

    Handles markdown code fences and leading/trailing prose. Raises ValueError
    if no parseable object is found.
    """
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found in model output")
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                candidate = text[start : i + 1]
                return json.loads(candidate)
    raise ValueError("Unbalanced JSON object in model output")


# ----------------------------------------------------------------------- validation


class ExtractionResult(BaseModel):
    """A validated record plus everything needed to audit how it was produced."""

    record: dict[str, Any]
    schema_name: str
    warnings: list[str] = []
    attempts: int = 1
    extractor: str = "unknown"


def _normalize_record_dates_amounts(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize known date/amount fields in-place-ish (returns a new dict)."""
    out = dict(data)
    for key in ("date", "issue_date", "due_date"):
        if key in out and isinstance(out[key], str):
            normalized = normalize_date(out[key])
            if normalized:
                out[key] = normalized
    for key in ("subtotal", "tax", "total"):
        if key in out:
            out[key] = normalize_amount(out[key])
    return out


def validate_record(
    data: dict[str, Any], schema: type[BaseModel], schema_name: str, extractor: str, attempts: int
) -> ExtractionResult:
    """Normalize, validate against the pydantic schema, and run cross-field checks.

    Raises pydantic.ValidationError if the record does not fit the schema —
    callers (the retry loop) use that error message as feedback to the model.
    """
    data = _normalize_record_dates_amounts(data)
    model = schema.model_validate(data)
    record = model.model_dump()

    warnings: list[str] = []
    items = record.get("items") or record.get("lines") or []
    total = record.get("total")
    line_totals = [
        it.get("total_price") if "total_price" in it else it.get("amount") for it in items
    ]
    if total is not None and items and all(v is not None for v in line_totals):
        items_sum = round(sum(line_totals), 2)
        reference = record.get("subtotal") if record.get("subtotal") is not None else total
        if abs(items_sum - reference) > 0.02:
            warnings.append(
                f"Line items sum to {items_sum:.2f} but "
                f"{'subtotal' if record.get('subtotal') is not None else 'total'} "
                f"is {reference:.2f} — check item extraction."
            )
    if total is None:
        warnings.append("No total extracted.")

    return ExtractionResult(
        record=record,
        schema_name=schema_name,
        warnings=warnings,
        attempts=attempts,
        extractor=extractor,
    )


__all__ = [
    "normalize_date",
    "normalize_amount",
    "infer_currency",
    "extract_first_json",
    "validate_record",
    "ExtractionResult",
    "ValidationError",
]
