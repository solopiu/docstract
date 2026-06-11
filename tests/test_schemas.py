import pytest
from pydantic import ValidationError

from docstract.schemas import Receipt, get_schema
from docstract.validate import validate_record


def test_registry():
    assert get_schema("receipt") is Receipt
    with pytest.raises(KeyError):
        get_schema("passport")


def _base_record():
    return {
        "merchant_name": "GREEN VALLEY MARKET",
        "date": "14/05/2026",  # non-ISO on purpose: must be normalized
        "currency": "EUR",
        "items": [
            {"description": "Milk 1L", "total_price": 2.40},
            {"description": "Bread", "total_price": 2.10},
        ],
        "subtotal": 4.50,
        "tax": 0.45,
        "total": "4,95",  # string + EU decimal on purpose
    }


def test_validate_record_normalizes_and_passes():
    result = validate_record(_base_record(), Receipt, "receipt", extractor="test", attempts=1)
    assert result.record["date"] == "2026-05-14"
    assert result.record["total"] == 4.95
    assert result.warnings == []


def test_validate_record_flags_inconsistent_items():
    record = _base_record()
    record["items"][0]["total_price"] = 99.0
    result = validate_record(record, Receipt, "receipt", extractor="test", attempts=1)
    assert any("Line items sum" in w for w in result.warnings)


def test_validate_record_rejects_schema_violations():
    record = _base_record()
    del record["merchant_name"]  # required field
    with pytest.raises(ValidationError):
        validate_record(record, Receipt, "receipt", extractor="test", attempts=1)
