from __future__ import annotations

import typer

from .frame import CONFIG_DIR, TABLE_DIR
from .manifests import validate_all_manifests
from .simulate import run_all_cases, run_case_family
from .types import ScenarioOutcome


app = typer.Typer(help="Deterministic fixed-frame record-absence simulator.")
run_app = typer.Typer(help="Run one or more demo families.")
export_app = typer.Typer(help="Export machine-readable results.")
app.add_typer(run_app, name="run")
app.add_typer(export_app, name="export")


def _emit_outcome(outcome: ScenarioOutcome) -> None:
    typer.echo(f"[{outcome.family_id}] {outcome.scenario_id}")
    typer.echo(f"  preferred: {', '.join(outcome.actual_preferred) if outcome.actual_preferred else 'none'}")
    if outcome.local_certificates:
        certificate = outcome.local_certificates[-1]
        typer.echo(
            f"  status: {certificate.claim_status} | margin={certificate.margin:.3f} | epsilon_hat={certificate.epsilon_hat:.3f}"
        )
        typer.echo(f"  boundary: {certificate.realized_boundary_state.human_summary}")
        if certificate.withheld_reason:
            typer.echo(f"  withheld_reason: {certificate.withheld_reason}")
    if outcome.disclosure_audit is not None:
        typer.echo(f"  disclosure: {outcome.disclosure_audit.disclosure_id}")
    if outcome.erasure_step is not None:
        typer.echo(f"  erasure_step: {outcome.erasure_step}")
    if outcome.manifests:
        typer.echo(f"  manifest: {outcome.manifests[-1].path}")


def _run_and_emit(case_name: str) -> None:
    for outcome in run_case_family(case_name):
        _emit_outcome(outcome)


@run_app.command("exact")
def run_exact() -> None:
    _run_and_emit("exact")


@run_app.command("coupled")
def run_coupled() -> None:
    _run_and_emit("coupled")


@run_app.command("disclosure")
def run_disclosure() -> None:
    _run_and_emit("disclosure")


@run_app.command("tenure")
def run_tenure() -> None:
    _run_and_emit("tenure")


@run_app.command("rag")
def run_rag() -> None:
    _run_and_emit("rag")


@run_app.command("all")
def run_all() -> None:
    outcomes = run_all_cases()
    for family_outcomes in outcomes.values():
        for outcome in family_outcomes:
            _emit_outcome(outcome)
    typer.echo(f"  case_summary: {TABLE_DIR / 'case_summary.csv'}")


@export_app.command("manifests")
def export_manifests() -> None:
    outcomes = run_all_cases(write_examples=True)
    for family_outcomes in outcomes.values():
        for outcome in family_outcomes:
            _emit_outcome(outcome)
    typer.echo(f"  case_summary: {TABLE_DIR / 'case_summary.csv'}")


@app.command("validate")
def validate() -> None:
    for path in sorted(CONFIG_DIR.glob("*.yaml")):
        if not path.is_file():
            raise typer.BadParameter(f"Missing config file: {path}")
    manifest_paths = validate_all_manifests()
    typer.echo(f"Validated {len(manifest_paths)} manifest(s).")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
