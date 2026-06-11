"""Pipeline: file -> text -> extractor -> normalized, validated ExtractionResult."""

from __future__ import annotations

from pathlib import Path

from .extractor import Extractor
from .inputs import read_input
from .schemas import get_schema
from .validate import ExtractionResult, validate_record


def run(path: str | Path, schema_name: str, extractor: Extractor) -> ExtractionResult:
    text = read_input(path)
    return run_on_text(text, schema_name, extractor)


def run_on_text(text: str, schema_name: str, extractor: Extractor) -> ExtractionResult:
    schema = get_schema(schema_name)
    data, attempts = extractor.extract(text, schema)
    return validate_record(
        data, schema, schema_name=schema_name, extractor=extractor.name, attempts=attempts
    )
