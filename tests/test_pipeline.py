from pathlib import Path

import pytest

from docstract.extractor import HeuristicExtractor, build_prompt, make_extractor
from docstract.pipeline import run
from docstract.schemas import Receipt

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_pipeline_heuristic_on_english_sample():
    result = run(SAMPLES / "receipt_en.txt", "receipt", HeuristicExtractor())
    assert result.record["merchant_name"] == "GREEN VALLEY MARKET"
    assert result.record["date"] == "2026-05-14"
    assert result.record["time"] == "18:42"
    assert result.record["currency"] == "EUR"
    assert result.record["total"] == 24.09
    assert result.record["payment_method"] == "card"


def test_pipeline_heuristic_on_italian_sample():
    result = run(SAMPLES / "scontrino_it.txt", "receipt", HeuristicExtractor())
    assert result.record["merchant_name"] == "SUPERMERCATO ROSSI"
    assert result.record["date"] == "2026-05-14"
    assert result.record["total"] == 13.64
    assert result.record["payment_method"] == "cash"


def test_unsupported_input_type(tmp_path):
    bogus = tmp_path / "doc.docx"
    bogus.write_text("x")
    with pytest.raises(ValueError):
        run(bogus, "receipt", HeuristicExtractor())


def test_build_prompt_contains_schema_and_document():
    system, user = build_prompt("SOME RECEIPT TEXT", Receipt)
    assert "JSON" in system
    assert "merchant_name" in user
    assert "SOME RECEIPT TEXT" in user


def test_make_extractor():
    assert make_extractor("heuristic").name == "heuristic"
    with pytest.raises(ValueError):
        make_extractor("nope")


@pytest.mark.mlx
def test_pipeline_mlx_on_english_sample():
    """Runs only on Apple Silicon with the mlx extra: `uv run pytest -m mlx`."""
    extractor = make_extractor("mlx")
    result = run(SAMPLES / "receipt_en.txt", "receipt", extractor)
    assert result.record["merchant_name"].upper().startswith("GREEN VALLEY")
    assert result.record["total"] == 24.09
