"""
DocForge Command-Line Interface.
"""
from __future__ import annotations

import json
from pathlib import Path

import click

from docforge.converters.fhir_omop import to_fhir_bundle, to_omop_cdm_tables
from docforge.eval.run_benchmark import run_benchmark
from docforge.extractors.cascade import ExtractionCascade
from docforge.manifest.cost_tracker import verify_manifest


@click.group()
def cli() -> None:
    """DocForge Clinical Document Intelligence CLI."""


@cli.command()
@click.argument("text", required=False)
@click.option("--file", "file_path", type=click.Path(exists=True, dir_okay=False), help="Read note from file.")
@click.option("--format", "fmt", type=click.Choice(["summary", "json", "fhir", "omop"]), default="summary")
@click.option("--patient-id", default="p-cli", show_default=True)
def extract(text: str | None, file_path: str | None, fmt: str, patient_id: str) -> None:
    """Extract clinical entities from TEXT (or --file) using the deterministic-first cascade."""
    if file_path:
        text = Path(file_path).read_text(encoding="utf-8")
    if not text:
        raise click.UsageError("Provide TEXT or --file.")

    result = ExtractionCascade().extract_document(raw_text=text, document_id="cli-doc")
    entities = list(result.entities)

    if fmt == "json":
        click.echo(json.dumps([e.model_dump(mode="json") for e in entities], indent=2))
    elif fmt == "fhir":
        click.echo(json.dumps(to_fhir_bundle(patient_id, entities), indent=2))
    elif fmt == "omop":
        click.echo(json.dumps(to_omop_cdm_tables(1, entities), indent=2, default=str))
    else:
        if not entities:
            click.echo("No clinical entities found.")
            return
        for e in entities:
            neg = " [NEGATED]" if e.negated else ""
            click.echo(
                f"{e.entity_type.value:<17} {e.text!r} -> {e.normalized_term} "
                f"({e.coding_system}: {e.code}) | tier={e.extractor_tier.value} | "
                f"confidence={e.calibrated_confidence * 100:.1f}% [{e.routing_action.value}]{neg}"
            )


@cli.command()
def bench() -> None:
    """Run clinical extraction benchmark on the bundled annotated corpus."""
    run_benchmark()


@cli.command("verify-manifest")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def verify_manifest_cmd(path: str) -> None:
    """Verify the SHA-256 seal of an execution manifest JSON file."""
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    ok = verify_manifest(manifest)
    click.echo("VALID" if ok else "TAMPERED")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    cli()
