import pytest

from docstract.validate import (
    extract_first_json,
    infer_currency,
    normalize_amount,
    normalize_date,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-05-14", "2026-05-14"),
        ("14/05/2026", "2026-05-14"),
        ("14.05.2026", "2026-05-14"),
        ("14-05-2026", "2026-05-14"),
        ("14/05/26", "2026-05-14"),
        ("04/25/2026", "2026-04-25"),  # US fallback when day-first is impossible
        ("not a date", None),
        (None, None),
    ],
)
def test_normalize_date(raw, expected):
    assert normalize_date(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("12,50", 12.50),
        ("12.50", 12.50),
        ("1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        ("€ 24,09", 24.09),
        (24.09, 24.09),
        (7, 7.0),
        ("", None),
        (None, None),
    ],
)
def test_normalize_amount(raw, expected):
    assert normalize_amount(raw) == expected


def test_infer_currency():
    assert infer_currency("TOTALE € 13,64") == "EUR"
    assert infer_currency("TOTAL $9.99") == "USD"
    assert infer_currency("total 12 EUR") == "EUR"
    assert infer_currency("no currency here") is None


def test_extract_first_json_plain():
    assert extract_first_json('{"a": 1}') == {"a": 1}


def test_extract_first_json_with_prose_and_fences():
    raw = 'Sure! Here is the JSON:\n```json\n{"a": {"b": "x}"}, "c": 2}\n```\ntrailing'
    assert extract_first_json(raw) == {"a": {"b": "x}"}, "c": 2}


def test_extract_first_json_failures():
    with pytest.raises(ValueError):
        extract_first_json("no json here")
    with pytest.raises(ValueError):
        extract_first_json('{"unbalanced": ')
