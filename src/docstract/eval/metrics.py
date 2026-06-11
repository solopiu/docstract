"""Field-level accuracy metrics.

Scalar fields are compared with type-aware normalization (amounts with a 1-cent
tolerance, strings case/whitespace-insensitive). Line items are scored as count
accuracy plus a per-item match on description+total. Per-field accuracy makes
failures diagnosable: 'date parsing is broken' instead of 'accuracy dropped'.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

SCALAR_FIELDS = [
    "merchant_name",
    "merchant_address",
    "date",
    "time",
    "currency",
    "subtotal",
    "tax",
    "total",
    "payment_method",
]


def _match(expected: Any, predicted: Any) -> bool:
    if expected is None and predicted is None:
        return True
    if expected is None or predicted is None:
        return False
    if isinstance(expected, (int, float)) and isinstance(predicted, (int, float)):
        return abs(float(expected) - float(predicted)) <= 0.01
    return str(expected).strip().casefold() == str(predicted).strip().casefold()


def _items_score(expected: list[dict], predicted: list[dict]) -> dict[str, float]:
    count_ok = 1.0 if len(expected) == len(predicted) else 0.0
    if not expected:
        return {"items_count": count_ok, "items_match": 1.0 if not predicted else 0.0}
    matched = 0
    remaining = list(predicted)
    for exp in expected:
        for i, pred in enumerate(remaining):
            if _match(exp.get("description"), pred.get("description")) and _match(
                exp.get("total_price"), pred.get("total_price")
            ):
                matched += 1
                remaining.pop(i)
                break
    return {"items_count": count_ok, "items_match": matched / len(expected)}


def score_record(expected: dict[str, Any], predicted: dict[str, Any]) -> dict[str, float]:
    scores: dict[str, float] = {}
    for field in SCALAR_FIELDS:
        scores[field] = 1.0 if _match(expected.get(field), predicted.get(field)) else 0.0
    scores.update(_items_score(expected.get("items", []), predicted.get("items", [])))
    return scores


def aggregate(per_record_scores: list[dict[str, float]]) -> dict[str, float]:
    sums: dict[str, float] = defaultdict(float)
    for scores in per_record_scores:
        for field, value in scores.items():
            sums[field] += value
    n = max(len(per_record_scores), 1)
    result = {field: total / n for field, total in sums.items()}
    result["OVERALL"] = sum(result.values()) / len(result) if result else 0.0
    return result
