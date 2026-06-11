"""Run an extractor over the synthetic dataset and report per-field accuracy."""

from __future__ import annotations

import time

from rich.console import Console
from rich.table import Table

from ..extractor import Extractor
from ..pipeline import run_on_text
from .generator import generate_dataset
from .metrics import aggregate, score_record


def run_eval(extractor: Extractor, n: int = 25, seed: int = 42, console: Console | None = None):
    console = console or Console()
    dataset = generate_dataset(n, seed=seed)
    scores = []
    failures = 0
    started = time.perf_counter()
    for i, (text, ground_truth) in enumerate(dataset, 1):
        try:
            result = run_on_text(text, "receipt", extractor)
            scores.append(score_record(ground_truth, result.record))
        except Exception as e:  # noqa: BLE001 - eval must survive bad outputs
            failures += 1
            console.print(f"[red]receipt {i} failed:[/red] {e}")
    elapsed = time.perf_counter() - started

    report = aggregate(scores)
    table = Table(title=f"docstract eval — extractor={extractor.name}, n={n}, seed={seed}")
    table.add_column("Field")
    table.add_column("Accuracy", justify="right")
    for field, value in sorted(report.items(), key=lambda kv: (kv[0] == "OVERALL", kv[0])):
        style = "bold" if field == "OVERALL" else ""
        table.add_row(field, f"{value:.0%}", style=style)
    console.print(table)
    console.print(
        f"Scored {len(scores)}/{n} receipts "
        f"({failures} hard failures) in {elapsed:.1f}s "
        f"({elapsed / max(n, 1):.2f}s/doc)."
    )
    return report
