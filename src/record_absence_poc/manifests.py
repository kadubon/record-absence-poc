from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .frame import MANIFEST_DIR, ensure_directories, stable_hash
from .types import CertificationManifest


REQUIRED_FIELDS = {
    "frame_identifier",
    "frame_hash",
    "theorem_demo_name",
    "case_id",
    "block_catalogue",
    "theorem_relevant_label_families",
    "threshold_family",
    "support_protocol_identifier",
    "support_protocol_hash",
    "baseline_admissibility_specification",
    "witness_signature_identifiers",
    "realized_boundary_state_summary",
    "realized_boundary_state_human_summary",
    "realized_boundary_fiber_identifiers",
    "local_margins",
    "coupling_budgets",
    "final_epsilon_hat",
    "withheld_reason",
    "feasibility_diagnostics",
    "feasibility_status_changes",
    "hard_exclusion_reasons",
    "reorganization_breakdown",
    "disclosure_stage_metadata",
    "disclosure_identifiers",
    "final_claim_status",
    "observed_quantities",
    "derived_audit_quantities",
    "conservative_envelopes",
    "analyst_chosen_parameters",
    "manifest_hash",
}


def save_manifest(filename: str, payload: dict[str, Any]) -> CertificationManifest:
    ensure_directories()
    path = MANIFEST_DIR / filename
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True, ensure_ascii=True)
        handle.write("\n")
    return CertificationManifest(path=path, payload=payload)


def load_manifest(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_manifest_payload(payload: dict[str, Any]) -> None:
    missing = REQUIRED_FIELDS.difference(payload)
    if missing:
        raise ValueError(f"Manifest missing required fields: {sorted(missing)}")
    manifest_hash = payload["manifest_hash"]
    reduced = dict(payload)
    reduced.pop("manifest_hash")
    if stable_hash(reduced) != manifest_hash:
        raise ValueError("Manifest hash is not reproducible")


def validate_manifest_file(path: Path) -> None:
    validate_manifest_payload(load_manifest(path))


def validate_all_manifests() -> list[Path]:
    paths = sorted(MANIFEST_DIR.glob("*.json"))
    for path in paths:
        validate_manifest_file(path)
    return paths
