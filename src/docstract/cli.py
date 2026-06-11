"""docstract CLI."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

from .extractor import DEFAULT_MODEL, make_extractor
from .schemas import SCHEMAS

app = typer.Typer(help="Offline structured extraction: documents in, typed JSON out.")
console = Console()


@app.command()
def extract(
    file: Path = typer.Argument(..., help="Input file: .txt/.md anywhere; images on macOS"),
    schema: str = typer.Option("receipt", help=f"Document schema: {', '.join(SCHEMAS)}"),
    extractor: str = typer.Option(
        "mlx", help="'mlx' (local LLM, Apple Silicon) or 'heuristic' (baseline, anywhere)"
    ),
    model: str = typer.Option(DEFAULT_MODEL, help="Hugging Face MLX model id"),
    strategy: str = typer.Option(
        "prompted", help="'prompted' (default, retry loop) or 'constrained' (experimental)"
    ),
    json_out: Path | None = typer.Option(None, "--json-out", help="Write result JSON here"),
):
    """Extract a structured record from FILE."""
    from .pipeline import run

    ex = make_extractor(extractor, model_id=model, strategy=strategy)
    result = run(file, schema, ex)

    payload = json.dumps(result.record, indent=2, ensure_ascii=False)
    console.print(
        Panel(
            Syntax(payload, "json", background_color="default"),
            title=f"{schema} — {result.extractor} — attempt(s): {result.attempts}",
        )
    )
    for warning in result.warnings:
        console.print(f"[yellow]warning:[/yellow] {warning}")
    if json_out:
        json_out.write_text(json.dumps(result.model_dump(), indent=2, ensure_ascii=False))
        console.print(f"Wrote {json_out}")


@app.command()
def schemas():
    """List available document schemas and their fields."""
    for name, model in SCHEMAS.items():
        fields = ", ".join(model.model_fields)
        console.print(f"[bold]{name}[/bold]: {fields}")


@app.command("eval")
def eval_cmd(
    n: int = typer.Option(25, help="Number of synthetic receipts"),
    seed: int = typer.Option(42, help="Dataset seed (reproducible runs)"),
    extractor: str = typer.Option("heuristic", help="'heuristic' or 'mlx'"),
    model: str = typer.Option(DEFAULT_MODEL, help="Hugging Face MLX model id"),
    strategy: str = typer.Option("prompted", help="'prompted' or 'constrained'"),
):
    """Run the synthetic evaluation and print per-field accuracy."""
    from .eval.runner import run_eval

    ex = make_extractor(extractor, model_id=model, strategy=strategy)
    run_eval(ex, n=n, seed=seed, console=console)


if __name__ == "__main__":
    app()
