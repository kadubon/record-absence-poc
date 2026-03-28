from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from .types import (
    BaselineAdmissibility,
    BlockSpec,
    CandidateOntology,
    CaseFile,
    ClosureRule,
    ComparisonSpec,
    CouplingBudget,
    DefaultRule,
    DisclosureSpec,
    InteractionRule,
    IssueDefinition,
    LegacyLabel,
    LicensedEdge,
    PenaltyEnvelope,
    ScenarioSpec,
    SoftRequirement,
    StackConfig,
    SupportBundle,
    SupportProtocol,
    ThresholdFamily,
)


REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "configs"
DOCS_DIR = REPO_ROOT / "docs"
EXAMPLES_DIR = DOCS_DIR / "examples"
MANIFEST_DIR = REPO_ROOT / "manifests"
OUTPUT_DIR = REPO_ROOT / "outputs"
FIGURE_DIR = OUTPUT_DIR / "figures"
TABLE_DIR = OUTPUT_DIR / "tables"


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def stable_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def ensure_directories() -> None:
    for path in (DOCS_DIR, EXAMPLES_DIR, MANIFEST_DIR, OUTPUT_DIR, FIGURE_DIR, TABLE_DIR):
        path.mkdir(parents=True, exist_ok=True)


def _tuple(values: list[str] | None) -> tuple[str, ...]:
    return tuple(values or [])


def _frozenset(values: list[str] | None) -> frozenset[str]:
    return frozenset(values or [])


def load_support_protocol() -> SupportProtocol:
    raw = load_yaml(CONFIG_DIR / "support_protocol.yaml")
    return SupportProtocol(
        id=raw["id"],
        corroboration_coefficients=dict(raw.get("corroboration_coefficients", {})),
        redundancy_coefficients=dict(raw.get("redundancy_coefficients", {})),
        default_redundancy_coefficient=float(raw.get("default_redundancy_coefficient", 0.0)),
        tie_break_rule=raw.get("tie_break_rule", "lexical_bundle_id"),
        description=raw.get("description", ""),
    )


def load_thresholds() -> dict[str, ThresholdFamily]:
    raw = load_yaml(CONFIG_DIR / "thresholds.yaml")
    families = {}
    for family_id, item in raw.get("families", {}).items():
        families[family_id] = ThresholdFamily(
            id=family_id,
            margin_multiplier=float(item.get("margin_multiplier", 2.0)),
            exact_requires_zero_coupling=bool(item.get("exact_requires_zero_coupling", False)),
            description=item.get("description", ""),
        )
    return families


def load_baseline_admissibility() -> BaselineAdmissibility:
    raw = load_yaml(CONFIG_DIR / "baselines.yaml")
    return BaselineAdmissibility(
        id=raw["id"],
        selector=raw.get("selector", "highest_rank"),
        rank_field=raw.get("rank_field", "rank"),
        description=raw.get("description", ""),
    )


def _parse_labels(raw: dict[str, Any]) -> dict[str, LegacyLabel]:
    labels: dict[str, LegacyLabel] = {}
    for label_id, item in raw.items():
        labels[label_id] = LegacyLabel(
            id=label_id,
            sentence=item["sentence"],
            block_id=item["block_id"],
            description=item.get("description", ""),
        )
    return labels


def _parse_blocks(raw: dict[str, Any]) -> dict[str, BlockSpec]:
    blocks: dict[str, BlockSpec] = {}
    for block_id, item in raw.items():
        blocks[block_id] = BlockSpec(
            id=block_id,
            anchors=_tuple(item.get("anchors")),
            boundary_fibers=_tuple(item.get("boundary_fibers", ["beta0"])),
            theorem_relevant_labels=_tuple(item.get("theorem_relevant_labels")),
            boundary_feature_order=_tuple(
                item.get(
                    "boundary_feature_order",
                    ["outside_labels", "unresolved_issues", "open_closure_rules", "support_conflict"],
                )
            ),
            description=item.get("description", ""),
        )
    return blocks


def _parse_ontologies(raw: list[dict[str, Any]]) -> tuple[CandidateOntology, ...]:
    return tuple(
        CandidateOntology(
            id=item["id"],
            labels=frozenset(item.get("labels", [])),
            closure_exposure=dict(item.get("closure_exposure", {})),
            description=item.get("description", ""),
        )
        for item in raw
    )


def _parse_defaults(raw: list[dict[str, Any]]) -> tuple[DefaultRule, ...]:
    return tuple(
        DefaultRule(
            id=item["id"],
            trigger_records=_frozenset(item.get("trigger_records")),
            supports=_frozenset(item.get("supports")),
            defeated_by_records=_frozenset(item.get("defeated_by_records")),
            description=item.get("description", ""),
        )
        for item in raw
    )


def _parse_edges(raw: list[dict[str, Any]] | None, bundle_id: str) -> tuple[LicensedEdge, ...]:
    edges: list[LicensedEdge] = []
    for item in raw or []:
        edges.append(
            LicensedEdge(
                source=item["source"],
                target=item["target"],
                edge_type=item.get("edge_type", "support"),
                marked=bool(item.get("marked", False)),
                bundle_id=bundle_id,
                default_id=item.get("default_id"),
            )
        )
    return tuple(edges)


def _parse_bundles(raw: list[dict[str, Any]]) -> tuple[SupportBundle, ...]:
    return tuple(
        SupportBundle(
            id=item["id"],
            block_id=item["block_id"],
            trigger_records=_frozenset(item.get("trigger_records")),
            forbidden_records=_frozenset(item.get("forbidden_records")),
            support_claims=_frozenset(item.get("support_claims")),
            provenance_signature=item["provenance_signature"],
            issue_effects=_frozenset(item.get("issue_effects")),
            weight=float(item["weight"]),
            required_defaults=_frozenset(item.get("required_defaults")),
            edges=_parse_edges(item.get("edges"), item["id"]),
            description=item.get("description", ""),
        )
        for item in raw
    )


def _parse_issues(raw: list[dict[str, Any]]) -> tuple[IssueDefinition, ...]:
    issues: list[IssueDefinition] = []
    for item in raw:
        burden = item.get("burden", {})
        issues.append(
            IssueDefinition(
                id=item["id"],
                label_id=item["label_id"],
                trigger_records=_frozenset(item.get("trigger_records")),
                resolved_by_records=_frozenset(item.get("resolved_by_records")),
                burden_kind=burden.get("kind", "linear"),
                burden_params={key: float(value) for key, value in burden.items() if key != "kind"},
                description=item.get("description", ""),
            )
        )
    return tuple(issues)


def _parse_closure_rules(raw: list[dict[str, Any]]) -> tuple[ClosureRule, ...]:
    return tuple(
        ClosureRule(
            id=item["id"],
            label_id=item["label_id"],
            missing_records=_frozenset(item.get("missing_records")),
            burden=float(item["burden"]),
            description=item.get("description", ""),
        )
        for item in raw
    )


def _parse_soft_requirements(raw: dict[str, list[dict[str, Any]]]) -> tuple[SoftRequirement, ...]:
    requirements: list[SoftRequirement] = []
    for kind, items in raw.items():
        for item in items:
            requirements.append(
                SoftRequirement(
                    id=item["id"],
                    kind=kind,
                    weight=int(item.get("weight", 1)),
                    required_labels=_frozenset(item.get("required_labels")),
                    forbidden_labels=_frozenset(item.get("forbidden_labels")),
                    description=item.get("description", ""),
                )
            )
    return tuple(requirements)


def _parse_stack(raw: dict[str, Any], *, default_rank: int = 0) -> StackConfig:
    issue_memory = raw.get("issue_memory")
    if issue_memory is None:
        issue_memory = raw.get("tenures", {})
    return StackConfig(
        id=raw["id"],
        records=frozenset(raw.get("records", [])),
        issue_memory=dict(issue_memory),
        rank=int(raw.get("rank", default_rank)),
        description=raw.get("description", ""),
    )


def _parse_interactions(raw: list[dict[str, Any]] | None) -> tuple[InteractionRule, ...]:
    return tuple(
        InteractionRule(
            id=item["id"],
            if_all_labels=_frozenset(item.get("if_all_labels")),
            unless_labels=_frozenset(item.get("unless_labels")),
            effect=float(item["effect"]),
            description=item.get("description", ""),
        )
        for item in (raw or [])
    )


def _parse_coupling(raw: dict[str, Any] | None, blocks: dict[str, BlockSpec]) -> tuple[CouplingBudget, ...]:
    budgets: list[CouplingBudget] = []
    for block_id, fibers in (raw or {}).items():
        block = blocks[block_id]
        for fiber_id in block.boundary_fibers:
            item = fibers.get(fiber_id, {})
            budgets.append(
                CouplingBudget(
                    block_id=block_id,
                    boundary_fiber_id=fiber_id,
                    cap_sup=float(item["delta_sup"]) if "delta_sup" in item else None,
                    cap_iss=float(item["delta_iss"]) if "delta_iss" in item else None,
                    cap_cl=float(item["delta_cl"]) if "delta_cl" in item else None,
                    cap_reopt=float(item["delta_reopt"]) if "delta_reopt" in item else None,
                )
            )
    return tuple(budgets)


def _parse_disclosures(raw: list[dict[str, Any]] | None) -> tuple[DisclosureSpec, ...]:
    return tuple(
        DisclosureSpec(
            id=item["id"],
            new_records=frozenset(item.get("new_records", [])),
            description=item.get("description", ""),
        )
        for item in (raw or [])
    )


def _parse_comparison(raw: dict[str, Any] | None) -> ComparisonSpec | None:
    if raw is None:
        return None
    families = tuple(tuple(family) for family in raw.get("theorem_relevant_label_families", []))
    return ComparisonSpec(
        id=raw["id"],
        theorem_demo_name=raw["theorem_demo_name"],
        target_label=raw["target_label"],
        rival_label=raw["rival_label"],
        block_id=raw["block_id"],
        threshold_family_id=raw["threshold_family_id"],
        theorem_relevant_label_families=families,
        disclosures=tuple(raw.get("disclosures", [])),
    )


def load_case_file(case_name: str) -> CaseFile:
    raw = load_yaml(CONFIG_DIR / f"{case_name}_case.yaml")
    labels = _parse_labels(raw["frame"]["labels"])
    blocks = _parse_blocks(raw["frame"]["blocks"])
    scenarios = []
    for item in raw.get("scenarios", []):
        scenarios.append(
            ScenarioSpec(
                id=item["id"],
                theorem_demo_name=item["theorem_demo_name"],
                actual=_parse_stack(item["actual"]),
                baselines=tuple(_parse_stack(stack, default_rank=int(stack.get("rank", 0))) for stack in item.get("baselines", [])),
                comparison=_parse_comparison(item.get("comparison")),
                coupling_budgets=_parse_coupling(item.get("coupling"), blocks),
                interactions=_parse_interactions(item.get("interactions")),
                disclosures=_parse_disclosures(item.get("disclosures")),
                horizon=item.get("horizon"),
                export_figure=bool(item.get("export_figure", False)),
                notes=item.get("notes", ""),
            )
        )

    return CaseFile(
        family_id=raw["family_id"],
        title=raw["title"],
        kind=raw["kind"],
        frame_id=raw["frame"]["id"],
        anchors=_tuple(raw["frame"].get("anchors")),
        labels=labels,
        blocks=blocks,
        candidate_ontologies=_parse_ontologies(raw["frame"]["candidate_ontologies"]),
        defaults=_parse_defaults(raw.get("defaults", [])),
        bundles=_parse_bundles(raw.get("bundles", [])),
        issues=_parse_issues(raw.get("issues", [])),
        closure_rules=_parse_closure_rules(raw.get("closure_rules", [])),
        soft_requirements=_parse_soft_requirements(raw.get("soft_requirements", {})),
        penalty_envelope=PenaltyEnvelope(
            burden_weight=float(raw.get("penalty_envelope", {}).get("burden_weight", 1.0)),
            closure_weight=float(raw.get("penalty_envelope", {}).get("closure_weight", 1.0)),
        ),
        support_protocol_id=raw["support_protocol_id"],
        threshold_family_id=raw.get("threshold_family_id"),
        baseline_admissibility_id=raw["baseline_admissibility_id"],
        axioms=dict(raw["frame"].get("axioms", {})),
        scenarios=tuple(scenarios),
        description=raw.get("description", ""),
    )


def frame_payload(case_file: CaseFile) -> dict[str, Any]:
    return {
        "frame_id": case_file.frame_id,
        "anchors": case_file.anchors,
        "labels": {
            label_id: {
                "sentence": label.sentence,
                "block_id": label.block_id,
            }
            for label_id, label in sorted(case_file.labels.items())
        },
        "blocks": {
            block_id: {
                "anchors": block.anchors,
                "boundary_fibers": block.boundary_fibers,
                "theorem_relevant_labels": block.theorem_relevant_labels,
                "boundary_feature_order": block.boundary_feature_order,
            }
            for block_id, block in sorted(case_file.blocks.items())
        },
        "axioms": case_file.axioms,
        "candidate_ontologies": {
            ontology.id: sorted(ontology.labels) for ontology in case_file.candidate_ontologies
        },
    }


def support_protocol_payload(case_file: CaseFile, protocol: SupportProtocol) -> dict[str, Any]:
    return {
        "support_protocol_id": protocol.id,
        "tie_break_rule": protocol.tie_break_rule,
        "corroboration_coefficients": protocol.corroboration_coefficients,
        "redundancy_coefficients": protocol.redundancy_coefficients,
        "default_redundancy_coefficient": protocol.default_redundancy_coefficient,
        "bundle_catalog": {
            bundle.id: {
                "block_id": bundle.block_id,
                "support_claims": sorted(bundle.support_claims),
                "weight": bundle.weight,
                "required_defaults": sorted(bundle.required_defaults),
                "forbidden_records": sorted(bundle.forbidden_records),
                "provenance_signature": bundle.provenance_signature,
            }
            for bundle in case_file.bundles
        },
    }
