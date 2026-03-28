from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .certificates import (
    build_manifest_payload,
    local_certificate,
    maximal_baselines,
    preferred_all_contain,
    preferred_all_omit,
    witness_signature_id,
)
from .diagnostics import feasibility_catalog, feasibility_changes, transition_breakdown
from .frame import (
    EXAMPLES_DIR,
    FIGURE_DIR,
    TABLE_DIR,
    ensure_directories,
    load_baseline_admissibility,
    load_case_file,
    load_support_protocol,
    load_thresholds,
)
from .issue_state import issue_memory_dict, transition_issue_memory
from .manifests import save_manifest
from .rag_demo import write_rag_mapping_table
from .scoring import evaluate_stack, realized_boundary_state
from .types import (
    CandidateOntology,
    CaseFile,
    LocalCertificate,
    ScenarioOutcome,
    ScenarioSpec,
    ScoreBreakdown,
    StackConfig,
)
from .update import apply_disclosure, disclosure_audit


def _ontology_map(case_file: CaseFile) -> dict[str, CandidateOntology]:
    return {ontology.id: ontology for ontology in case_file.candidate_ontologies}


def _write_score_table(filename: str, stack_scores: dict[str, dict[str, ScoreBreakdown]]) -> Path:
    ensure_directories()
    path = TABLE_DIR / filename
    fieldnames = [
        "stack_id",
        "ontology_id",
        "global_score",
        "net_support",
        "penalty",
        "canonical_bundle_ids",
        "contained_labels",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for stack_id, score_map in sorted(stack_scores.items()):
            for ontology_id, breakdown in sorted(score_map.items()):
                writer.writerow(
                    {
                        "stack_id": stack_id,
                        "ontology_id": ontology_id,
                        "global_score": breakdown.global_score,
                        "net_support": breakdown.net_support,
                        "penalty": breakdown.penalty,
                        "canonical_bundle_ids": ";".join(breakdown.canonical_bundle_ids),
                        "contained_labels": ";".join(breakdown.contained_labels),
                    }
                )
    return path


def _plot_scoreboards(filename: str, title: str, stack_scores: dict[str, dict[str, ScoreBreakdown]]) -> Path:
    ensure_directories()
    path = FIGURE_DIR / filename
    stacks = list(sorted(stack_scores))
    ontologies = list(sorted({ontology_id for score_map in stack_scores.values() for ontology_id in score_map}))
    width = 0.8 / max(len(stacks), 1)
    x_positions = range(len(ontologies))
    fig, ax = plt.subplots(figsize=(8, 4))
    for offset, stack_id in enumerate(stacks):
        values = [
            stack_scores[stack_id][ontology_id].global_score if ontology_id in stack_scores[stack_id] else 0.0
            for ontology_id in ontologies
        ]
        bars = [index + (offset * width) - (width * (len(stacks) - 1) / 2.0) for index in x_positions]
        ax.bar(bars, values, width=width, label=stack_id)
    ax.set_xticks(list(x_positions))
    ax.set_xticklabels(ontologies)
    ax.set_ylabel("Global score")
    ax.set_title(title)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def _plot_tenure_series(filename: str, title: str, keep_scores: list[float], omit_scores: list[float]) -> Path:
    ensure_directories()
    path = FIGURE_DIR / filename
    steps = list(range(len(keep_scores)))
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(steps, keep_scores, marker="o", label="retain target")
    ax.plot(steps, omit_scores, marker="o", label="omit target")
    ax.set_xlabel("Time step")
    ax.set_ylabel("Global score")
    ax.set_title(title)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def _first_item(mapping: dict[str, tuple[str, ...]]) -> tuple[str, tuple[str, ...]] | None:
    if not mapping:
        return None
    key = sorted(mapping)[0]
    return key, mapping[key]


def _final_claim_status_and_reason(
    *,
    case_file: CaseFile,
    certificate: LocalCertificate,
    threshold,
    actual_preferred: tuple[str, ...],
    baseline_preferred: dict[str, tuple[str, ...]],
) -> tuple[str, str | None]:
    status = _reportable_comparison_status(
        case_file=case_file,
        certificate=certificate,
        threshold=threshold,
        actual_preferred=actual_preferred,
        baseline_preferred=baseline_preferred,
    )
    if status != "withheld":
        return status, None
    if certificate.withheld_reason:
        return status, certificate.withheld_reason
    if not preferred_all_contain(actual_preferred, case_file.candidate_ontologies, certificate.target_label):
        return status, f"target label {certificate.target_label} is not contained in the preferred actual ontology set"
    return status, "claim withheld because the sufficient condition was not met"


def _write_transition_table(filename: str, transitions: list[dict[str, Any]]) -> Path:
    ensure_directories()
    path = TABLE_DIR / filename
    fieldnames = [
        "from_stack",
        "to_stack",
        "support_change_contribution",
        "issue_state_contribution",
        "closure_contribution",
        "reoptimization_coupling_contribution",
        "total",
        "feasibility_changes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in transitions:
            gap_delta = item.get("gap_delta", {})
            writer.writerow(
                {
                    "from_stack": item.get("from_stack"),
                    "to_stack": item.get("to_stack"),
                    "support_change_contribution": gap_delta.get("support_change_contribution", ""),
                    "issue_state_contribution": gap_delta.get("issue_state_contribution", ""),
                    "closure_contribution": gap_delta.get("closure_contribution", ""),
                    "reoptimization_coupling_contribution": gap_delta.get(
                        "reoptimization_coupling_contribution", ""
                    ),
                    "total": gap_delta.get("total", ""),
                    "feasibility_changes": len(item.get("feasibility_status_changes", [])),
                }
            )
    return path


def _append_case_summary_row(
    rows: list[dict[str, Any]],
    *,
    family: str,
    scenario_id: str,
    claim_status: str,
    actual_preferred: tuple[str, ...],
    certificate: LocalCertificate | None,
    manifest_name: str | None,
) -> None:
    rows.append(
        {
            "family": family,
            "scenario_id": scenario_id,
            "claim_status": claim_status,
            "actual_preferred": ";".join(actual_preferred),
            "local_margin": "" if certificate is None else certificate.margin,
            "epsilon_hat": "" if certificate is None else certificate.epsilon_hat,
            "withheld_reason": "" if certificate is None else (certificate.withheld_reason or ""),
            "manifest": manifest_name or "",
        }
    )


def _write_case_summary(rows: list[dict[str, Any]]) -> Path:
    ensure_directories()
    path = TABLE_DIR / "case_summary.csv"
    fieldnames = [
        "family",
        "scenario_id",
        "claim_status",
        "actual_preferred",
        "local_margin",
        "epsilon_hat",
        "withheld_reason",
        "manifest",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


def _write_examples_bundle(outcomes: dict[str, tuple[ScenarioOutcome, ...]]) -> None:
    ensure_directories()
    sample_manifest = EXAMPLES_DIR / "sample_manifest.json"
    sample_summary = EXAMPLES_DIR / "sample_case_summary.csv"
    sample_trajectory = EXAMPLES_DIR / "sample_disclosure_trajectory.csv"
    sample_results = EXAMPLES_DIR / "sample_results_table.csv"

    hard_outcome = next(
        outcome
        for outcome in outcomes["disclosure"]
        if outcome.scenario_id == "disclosure_multistage_hard_exclusion"
    )
    manifest_payload = hard_outcome.manifests[-1].payload
    sample_manifest.write_text(json.dumps(manifest_payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8")

    sample_summary.write_text((TABLE_DIR / "case_summary.csv").read_text(encoding="utf-8"), encoding="utf-8")
    sample_trajectory.write_text(
        (TABLE_DIR / "disclosure_multistage_hard_exclusion_trajectory.csv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    sample_results.write_text(
        (TABLE_DIR / "disclosure_multistage_hard_exclusion_diagnostics.csv").read_text(encoding="utf-8"),
        encoding="utf-8",
    )


def _common_manifest_lists(
    *,
    case_file: CaseFile,
    scenario: ScenarioSpec,
    actual_scores: dict[str, ScoreBreakdown],
    actual_stack: StackConfig,
    support_protocol: SupportProtocol,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    observed = [
        {"name": "actual_records", "value": sorted(actual_stack.records), "source": "logged"},
        {"name": "issue_memory", "value": actual_stack.issue_memory, "source": "logged"},
        {
            "name": "canonical_support_bundles",
            "value": {k: list(v.canonical_bundle_ids) for k, v in actual_scores.items()},
            "source": "logged",
        },
        {"name": "preferred_global_scores", "value": {k: v.global_score for k, v in actual_scores.items()}, "source": "logged"},
    ]
    derived = [
        {
            "name": "violation_vectors",
            "value": {k: v.violation_vector.as_tuple() for k, v in actual_scores.items()},
            "source": "audit_function",
        },
        {
            "name": "derived_constraints",
            "value": {k: list(v.derived_constraints) for k, v in actual_scores.items()},
            "source": "audit_function",
        },
        {
            "name": "issue_statuses",
            "value": {
                k: [
                    {
                        "issue_id": status.issue_id,
                        "label_id": status.label_id,
                        "unresolved": status.unresolved,
                        "tenure": status.tenure,
                        "source_memory_tenure": status.source_memory_tenure,
                        "burden": status.burden,
                    }
                    for status in v.issue_statuses
                ]
                for k, v in actual_scores.items()
            },
            "source": "audit_function",
        },
    ]
    conservative = [
        {
            "name": "configured_coupling_caps",
            "value": {
                f"{budget.block_id}:{budget.boundary_fiber_id}": {
                    "support_spillover_cap": budget.cap_sup,
                    "issue_propagation_cap": budget.cap_iss,
                    "closure_spillover_cap": budget.cap_cl,
                    "outside_reoptimization_cap": budget.cap_reopt,
                }
                for budget in scenario.coupling_budgets
            },
            "source": "external_conservative_cap",
        }
    ]
    analyst = [
        {"name": "support_protocol_id", "value": support_protocol.id, "source": "analyst_parameter"},
        {"name": "tie_break_rule", "value": support_protocol.tie_break_rule, "source": "analyst_parameter"},
        {
            "name": "penalty_envelope",
            "value": {
                "burden_weight": case_file.penalty_envelope.burden_weight,
                "closure_weight": case_file.penalty_envelope.closure_weight,
            },
            "source": "analyst_parameter",
        },
    ]
    return observed, derived, conservative, analyst


def _reportable_comparison_status(
    *,
    case_file: CaseFile,
    certificate: LocalCertificate,
    threshold: ThresholdFamily,
    actual_preferred: tuple[str, ...],
    baseline_preferred: dict[str, tuple[str, ...]],
) -> str:
    target_label = certificate.target_label
    actual_contains = preferred_all_contain(actual_preferred, case_file.candidate_ontologies, target_label)
    baseline_omits = True
    if baseline_preferred:
        baseline_omits = all(
            preferred_all_omit(preferred_ids, case_file.candidate_ontologies, target_label)
            for preferred_ids in baseline_preferred.values()
        )
    if threshold.exact_requires_zero_coupling:
        if certificate.epsilon_hat == 0.0 and actual_contains and baseline_omits:
            return "reported_exact"
        return "withheld"
    if certificate.margin > threshold.margin_multiplier * certificate.epsilon_hat and actual_contains:
        return "reported_operational"
    return "withheld"


def _run_comparison_family(case_name: str) -> tuple[ScenarioOutcome, ...]:
    case_file = load_case_file(case_name)
    support_protocol = load_support_protocol()
    threshold_families = load_thresholds()
    baseline_admissibility = load_baseline_admissibility()
    outcomes: list[ScenarioOutcome] = []

    for scenario in case_file.scenarios:
        actual_scores, actual_preferred = evaluate_stack(case_file, scenario, scenario.actual, support_protocol)
        maximal = maximal_baselines(scenario.baselines, baseline_admissibility)
        baseline_scores: dict[str, dict[str, ScoreBreakdown]] = {}
        baseline_preferred: dict[str, tuple[str, ...]] = {}
        witness_ids: list[str] = []

        for baseline in maximal:
            scores, preferred = evaluate_stack(case_file, scenario, baseline, support_protocol)
            baseline_scores[baseline.id] = scores
            baseline_preferred[baseline.id] = preferred
            witness_ids.append(witness_signature_id(case_file, scenario, baseline, scores))

        certificates: list[LocalCertificate] = []
        manifests = []
        if scenario.comparison is not None:
            threshold = threshold_families[scenario.comparison.threshold_family_id]
            certificate = local_certificate(
                case_file,
                scenario,
                scenario.actual,
                scenario.comparison,
                actual_scores,
                threshold,
            )
            certificates.append(certificate)
            claim_status, withheld_reason = _final_claim_status_and_reason(
                case_file=case_file,
                certificate=certificate,
                threshold=threshold,
                actual_preferred=actual_preferred,
                baseline_preferred=baseline_preferred,
            )
            baseline_pair = _first_item(baseline_scores)
            reorganization = {}
            feasibility_shift: list[dict[str, Any]] = []
            if baseline_pair is not None:
                baseline_id, baseline_score_map = baseline_pair
                reorganization = transition_breakdown(
                    case_file,
                    scenario.comparison,
                    baseline_score_map,
                    actual_scores,
                    before_stack_id=baseline_id,
                    after_stack_id=scenario.actual.id,
                )
                feasibility_shift = reorganization["feasibility_status_changes"]
                _write_transition_table(f"{scenario.id}_diagnostics.csv", [reorganization])
            observed, derived, conservative, analyst = _common_manifest_lists(
                case_file=case_file,
                scenario=scenario,
                actual_scores=actual_scores,
                actual_stack=scenario.actual,
                support_protocol=support_protocol,
            )
            manifests.append(
                save_manifest(
                    f"{scenario.id}.json",
                    build_manifest_payload(
                        case_file=case_file,
                        scenario=scenario,
                        theorem_name=scenario.theorem_demo_name,
                        case_id=scenario.id,
                        threshold=threshold,
                        support_protocol=support_protocol,
                        baseline_admissibility=baseline_admissibility,
                        claim_status=claim_status,
                        witness_signature_ids=witness_ids,
                        local_certificates=certificates,
                        observed_quantities=observed,
                        derived_audit_quantities=derived,
                        conservative_envelopes=conservative,
                        analyst_parameters=analyst,
                        reorganization_breakdown=reorganization,
                        feasibility_diagnostics=feasibility_catalog(actual_scores),
                        feasibility_status_changes=feasibility_shift,
                        withheld_reason=withheld_reason,
                        notes=scenario.notes,
                    ),
                )
            )

        stack_scores = {scenario.actual.id: actual_scores, **baseline_scores}
        _write_score_table(f"{scenario.id}_scores.csv", stack_scores)
        if scenario.export_figure:
            _plot_scoreboards(f"{scenario.id}_scores.png", scenario.theorem_demo_name, stack_scores)
        outcomes.append(
            ScenarioOutcome(
                family_id=case_file.family_id,
                scenario_id=scenario.id,
                theorem_demo_name=scenario.theorem_demo_name,
                manifests=tuple(manifests),
                actual_preferred=actual_preferred,
                baseline_preferred=baseline_preferred,
                scoreboards=stack_scores,
                local_certificates=tuple(certificates),
            )
        )
    return tuple(outcomes)


def _run_disclosure_family() -> tuple[ScenarioOutcome, ...]:
    case_file = load_case_file("disclosure")
    support_protocol = load_support_protocol()
    threshold_families = load_thresholds()
    baseline_admissibility = load_baseline_admissibility()
    outcomes: list[ScenarioOutcome] = []

    for scenario in case_file.scenarios:
        maximal = maximal_baselines(scenario.baselines, baseline_admissibility)
        baseline_scores: dict[str, dict[str, ScoreBreakdown]] = {}
        baseline_preferred: dict[str, tuple[str, ...]] = {}
        witness_ids: list[str] = []
        for baseline in maximal:
            scores, preferred = evaluate_stack(case_file, scenario, baseline, support_protocol)
            baseline_scores[baseline.id] = scores
            baseline_preferred[baseline.id] = preferred
            witness_ids.append(witness_signature_id(case_file, scenario, baseline, scores))

        threshold = threshold_families[scenario.comparison.threshold_family_id]
        stage_manifests = []
        stage_certificates: list[LocalCertificate] = []
        stage_audits = []
        trajectory_rows: list[dict[str, Any]] = []
        transition_rows: list[dict[str, Any]] = []
        stack_scores: dict[str, dict[str, ScoreBreakdown]] = {**baseline_scores}

        current_stack = scenario.actual
        current_scores, current_preferred = evaluate_stack(case_file, scenario, current_stack, support_protocol)
        stack_scores[current_stack.id] = current_scores
        first_preferred = current_preferred
        previous_scores = current_scores
        previous_stack = current_stack
        previous_preferred = current_preferred

        for stage_index in range(len(scenario.disclosures) + 1):
            disclosure = scenario.disclosures[stage_index - 1] if stage_index > 0 else None
            if stage_index > 0 and disclosure is not None:
                current_stack = apply_disclosure(current_stack, disclosure, case_file.issues)
                current_scores, current_preferred = evaluate_stack(case_file, scenario, current_stack, support_protocol)
                stack_scores[current_stack.id] = current_scores
                audit = disclosure_audit(
                    case_file=case_file,
                    scenario=scenario,
                    disclosure=disclosure,
                    before_stack=previous_stack,
                    after_stack=current_stack,
                    before_preferred=previous_preferred,
                    after_preferred=current_preferred,
                    repair_margin=0.0,
                )
                stage_audits.append(audit)
                transition = transition_breakdown(
                    case_file,
                    scenario.comparison,
                    previous_scores,
                    current_scores,
                    before_stack_id=previous_stack.id,
                    after_stack_id=current_stack.id,
                )
                transition_rows.append(transition)
            current_comparison = scenario.comparison
            if preferred_all_contain(current_preferred, case_file.candidate_ontologies, scenario.comparison.rival_label):
                current_comparison = replace(
                    scenario.comparison,
                    target_label=scenario.comparison.rival_label,
                    rival_label=scenario.comparison.target_label,
                )
            certificate = local_certificate(
                case_file,
                scenario,
                current_stack,
                current_comparison,
                current_scores,
                threshold,
            )
            if stage_index == 0:
                claim_status, withheld_reason = _final_claim_status_and_reason(
                    case_file=case_file,
                    certificate=certificate,
                    threshold=threshold,
                    actual_preferred=current_preferred,
                    baseline_preferred=baseline_preferred,
                )
            else:
                claim_status = certificate.claim_status
                withheld_reason = certificate.withheld_reason
                if claim_status == "reported_exact":
                    claim_status = "reported_exact_after_disclosure"
                elif claim_status == "reported_operational":
                    claim_status = "reported_operational_after_disclosure"
            certificate = replace(certificate, claim_status=claim_status, withheld_reason=withheld_reason)
            if stage_index > 0 and stage_audits:
                stage_audits[-1] = replace(stage_audits[-1], repair_margin=certificate.margin)
            stage_certificates.append(certificate)

            observed, derived, conservative, analyst = _common_manifest_lists(
                case_file=case_file,
                scenario=scenario,
                actual_scores=current_scores,
                actual_stack=current_stack,
                support_protocol=support_protocol,
            )
            if stage_index > 0 and stage_audits:
                audit = stage_audits[-1]
                observed.append(
                    {
                        "name": "disclosure_audit",
                        "value": {
                            "added_records": list(audit.added_records),
                            "defeated_defaults": list(audit.defeated_defaults),
                            "removed_bundles": list(audit.removed_bundles),
                            "added_bundles": list(audit.added_bundles),
                        },
                        "source": "logged",
                    }
                )
            feasibility_shift = [] if stage_index == 0 else feasibility_changes(previous_scores, current_scores)
            reorganization = {}
            if stage_index == 0 and baseline_scores:
                baseline_id, baseline_score_map = _first_item(baseline_scores)
                reorganization = transition_breakdown(
                    case_file,
                    scenario.comparison,
                    baseline_score_map,
                    current_scores,
                    before_stack_id=baseline_id,
                    after_stack_id=current_stack.id,
                )
            elif stage_index > 0 and transition_rows:
                reorganization = transition_rows[-1]

            manifest = save_manifest(
                f"{scenario.id}_stage{stage_index}.json",
                build_manifest_payload(
                    case_file=case_file,
                    scenario=scenario,
                    theorem_name=scenario.theorem_demo_name,
                    case_id=f"{scenario.id}_stage{stage_index}",
                    threshold=threshold,
                    support_protocol=support_protocol,
                    baseline_admissibility=baseline_admissibility,
                    claim_status=claim_status,
                    witness_signature_ids=witness_ids,
                    local_certificates=[certificate],
                    observed_quantities=observed,
                    derived_audit_quantities=derived,
                    conservative_envelopes=conservative,
                    analyst_parameters=analyst,
                    reorganization_breakdown=reorganization,
                    feasibility_diagnostics=feasibility_catalog(current_scores),
                    feasibility_status_changes=feasibility_shift,
                    disclosure_stage_metadata={
                        "stage_index": stage_index,
                        "stage_name": "initial" if stage_index == 0 else scenario.disclosures[stage_index - 1].id,
                        "trajectory_length": len(scenario.disclosures) + 1,
                    },
                    disclosure_ids=[item.id for item in scenario.disclosures[:stage_index]],
                    withheld_reason=withheld_reason,
                    notes="Disclosure trajectory state.",
                ),
            )
            stage_manifests.append(manifest)
            trajectory_rows.append(
                {
                    "stage_index": stage_index,
                    "stack_id": current_stack.id,
                    "preferred": ";".join(current_preferred),
                    "claim_status": claim_status,
                    "withheld_reason": withheld_reason or "",
                    "hard_excluded_surrogate": current_scores.get("O_SN").hard_excluded if "O_SN" in current_scores else "",
                    "surrogate_feasible": current_scores.get("O_SN").feasible if "O_SN" in current_scores else "",
                    "routine_feasible": current_scores.get("O_RN").feasible if "O_RN" in current_scores else "",
                }
            )
            previous_scores = current_scores
            previous_stack = current_stack
            previous_preferred = current_preferred

        _write_score_table(f"{scenario.id}_scores.csv", stack_scores)
        _write_transition_table(f"{scenario.id}_diagnostics.csv", transition_rows)
        with (TABLE_DIR / f"{scenario.id}_trajectory.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "stage_index",
                    "stack_id",
                    "preferred",
                    "claim_status",
                    "withheld_reason",
                    "hard_excluded_surrogate",
                    "surrogate_feasible",
                    "routine_feasible",
                ],
            )
            writer.writeheader()
            for row in trajectory_rows:
                writer.writerow(row)
        _plot_scoreboards(f"{scenario.id}_scores.png", "Disclosure trajectory global scores", stack_scores)
        outcomes.append(
            ScenarioOutcome(
                family_id=case_file.family_id,
                scenario_id=scenario.id,
                theorem_demo_name=scenario.theorem_demo_name,
                manifests=tuple(stage_manifests),
                actual_preferred=current_preferred,
                baseline_preferred=baseline_preferred,
                scoreboards=stack_scores,
                local_certificates=tuple(stage_certificates),
                disclosure_audit=stage_audits[-1] if stage_audits else None,
                auxiliary={
                    "before_preferred": first_preferred,
                    "stage_audits": [audit.__dict__ for audit in stage_audits],
                },
            )
        )
    return tuple(outcomes)


def _run_tenure_family() -> tuple[ScenarioOutcome, ...]:
    case_file = load_case_file("tenure")
    support_protocol = load_support_protocol()
    threshold_families = load_thresholds()
    baseline_admissibility = load_baseline_admissibility()
    outcomes: list[ScenarioOutcome] = []

    for scenario in case_file.scenarios:
        horizon = scenario.horizon or 0
        stack_scores: dict[str, dict[str, ScoreBreakdown]] = {}
        keep_scores: list[float] = []
        omit_scores: list[float] = []
        issue_memory_trajectory: list[dict[str, dict[str, int]]] = []
        erasure_step: int | None = None
        target_label = scenario.comparison.target_label
        target_block = scenario.comparison.block_id
        ontology_map = _ontology_map(case_file)
        actual_preferred = tuple()
        current_memory = dict(scenario.actual.issue_memory)
        initial_stack: StackConfig | None = None

        for step in range(horizon + 1):
            stack = replace(scenario.actual, id=f"{scenario.actual.id}_t{step}", issue_memory=current_memory)
            if initial_stack is None:
                initial_stack = stack
            scores, preferred = evaluate_stack(case_file, scenario, stack, support_protocol)
            stack_scores[stack.id] = scores
            actual_preferred = preferred
            issue_memory_trajectory.append(current_memory)
            keep_score = max(
                breakdown.global_score
                for ontology_id, breakdown in scores.items()
                if target_label in ontology_map[ontology_id].labels
            )
            omit_score = max(
                breakdown.global_score
                for ontology_id, breakdown in scores.items()
                if target_label not in ontology_map[ontology_id].labels
            )
            keep_scores.append(keep_score)
            omit_scores.append(omit_score)
            if erasure_step is None and preferred_all_omit(preferred, case_file.candidate_ontologies, target_label):
                erasure_step = step
            current_memory = issue_memory_dict(
                transition_issue_memory(stack.records, current_memory, case_file.issues)
            )

        baseline_scores: dict[str, dict[str, ScoreBreakdown]] = {}
        baseline_preferred: dict[str, tuple[str, ...]] = {}
        witness_ids: list[str] = []
        for baseline in maximal_baselines(scenario.baselines, baseline_admissibility):
            scores, preferred = evaluate_stack(case_file, scenario, baseline, support_protocol)
            baseline_scores[baseline.id] = scores
            baseline_preferred[baseline.id] = preferred
            witness_ids.append(witness_signature_id(case_file, scenario, baseline, scores))

        first_scores = stack_scores[f"{scenario.actual.id}_t0"]
        witness_id = next(
            ontology_id
            for ontology_id in sorted(first_scores)
            if target_label in ontology_map[ontology_id].labels
        )
        boundary_state = realized_boundary_state(
            case_file,
            initial_stack,
            first_scores,
            ontology_id=witness_id,
            block_id=target_block,
            interactions=scenario.interactions,
        )
        certificate = LocalCertificate(
            block_id=target_block,
            boundary_fiber_id=boundary_state.fiber_id,
            realized_boundary_state=boundary_state,
            target_label=target_label,
            rival_label=f"omit:{target_label}",
            target_min_local_score=max(keep_scores),
            rival_max_local_score=max(omit_scores),
            margin=max(keep_scores) - max(omit_scores),
            epsilon_hat=0.0,
            audit_epsilon_hat=0.0,
            exact_zero_coupling=True,
            coupling_breakdown={
                "support_spillover": 0.0,
                "issue_propagation": 0.0,
                "closure_spillover": 0.0,
                "outside_reoptimization": 0.0,
            },
            audit_breakdown={
                "support_spillover": 0.0,
                "issue_propagation": 0.0,
                "closure_spillover": 0.0,
                "outside_reoptimization": 0.0,
            },
            coupling_caps={
                "support_spillover_cap": None,
                "issue_propagation_cap": None,
                "closure_spillover_cap": None,
                "outside_reoptimization_cap": None,
            },
            withheld_reason=None,
            claim_status="reported_eventual_erasure" if erasure_step is not None else "withheld",
        )
        observed, derived, _, analyst = _common_manifest_lists(
            case_file=case_file,
            scenario=scenario,
            actual_scores=first_scores,
            actual_stack=initial_stack,
            support_protocol=support_protocol,
        )
        observed.extend(
            [
                {"name": "keep_scores", "value": keep_scores, "source": "logged"},
                {"name": "omit_scores", "value": omit_scores, "source": "logged"},
                {"name": "erasure_step", "value": erasure_step, "source": "derived"},
                {
                    "name": "tenure_penalty_convention",
                    "value": "Penalty uses carried tenure from issue-memory; the transition update changes the next step, not the current one.",
                    "source": "logged",
                },
            ]
        )
        derived.append(
            {"name": "issue_memory_trajectory", "value": issue_memory_trajectory, "source": "audit_function"}
        )
        manifest = save_manifest(
            f"{scenario.id}.json",
            build_manifest_payload(
                case_file=case_file,
                scenario=scenario,
                theorem_name=scenario.theorem_demo_name,
                case_id=scenario.id,
                threshold=threshold_families[scenario.comparison.threshold_family_id],
                support_protocol=support_protocol,
                baseline_admissibility=baseline_admissibility,
                claim_status=certificate.claim_status,
                witness_signature_ids=witness_ids,
                local_certificates=[certificate],
                observed_quantities=observed,
                derived_audit_quantities=derived,
                conservative_envelopes=[],
                analyst_parameters=analyst,
                reorganization_breakdown={
                    "trajectory": [
                        {"step": idx, "retain_score": keep, "omit_score": omit}
                        for idx, (keep, omit) in enumerate(zip(keep_scores, omit_scores))
                    ]
                },
                feasibility_diagnostics=feasibility_catalog(first_scores),
                notes=(
                    f"Erasure occurs at step {erasure_step}."
                    if erasure_step is not None
                    else "Erasure did not occur within the configured horizon."
                ),
            ),
        )
        _write_score_table(f"{scenario.id}_scores.csv", {**stack_scores, **baseline_scores})
        _plot_tenure_series(f"{scenario.id}_trajectory.png", scenario.theorem_demo_name, keep_scores, omit_scores)
        outcomes.append(
            ScenarioOutcome(
                family_id=case_file.family_id,
                scenario_id=scenario.id,
                theorem_demo_name=scenario.theorem_demo_name,
                manifests=(manifest,),
                actual_preferred=actual_preferred,
                baseline_preferred=baseline_preferred,
                scoreboards={**stack_scores, **baseline_scores},
                local_certificates=(certificate,),
                erasure_step=erasure_step,
                auxiliary={"keep_scores": keep_scores, "omit_scores": omit_scores},
            )
        )
    return tuple(outcomes)


def _run_rag_family() -> tuple[ScenarioOutcome, ...]:
    case_file = load_case_file("rag")
    support_protocol = load_support_protocol()
    threshold_families = load_thresholds()
    baseline_admissibility = load_baseline_admissibility()
    outcomes: list[ScenarioOutcome] = []

    for scenario in case_file.scenarios:
        partial_scores, partial_preferred = evaluate_stack(case_file, scenario, scenario.actual, support_protocol)
        baseline_scores: dict[str, dict[str, ScoreBreakdown]] = {}
        baseline_preferred: dict[str, tuple[str, ...]] = {}
        witness_ids: list[str] = []
        for baseline in maximal_baselines(scenario.baselines, baseline_admissibility):
            scores, preferred = evaluate_stack(case_file, scenario, baseline, support_protocol)
            baseline_scores[baseline.id] = scores
            baseline_preferred[baseline.id] = preferred
            witness_ids.append(witness_signature_id(case_file, scenario, baseline, scores))

        threshold = threshold_families[scenario.comparison.threshold_family_id]
        partial_cert = local_certificate(
            case_file,
            scenario,
            scenario.actual,
            scenario.comparison,
            partial_scores,
            threshold,
        )
        partial_status, partial_reason = _final_claim_status_and_reason(
            case_file=case_file,
            certificate=partial_cert,
            threshold=threshold,
            actual_preferred=partial_preferred,
            baseline_preferred=baseline_preferred,
        )
        partial_cert = replace(partial_cert, claim_status=partial_status, withheld_reason=partial_reason)
        observed, derived, conservative, analyst = _common_manifest_lists(
            case_file=case_file,
            scenario=scenario,
            actual_scores=partial_scores,
            actual_stack=scenario.actual,
            support_protocol=support_protocol,
        )
        observed.append(
            {
                "name": "partial_surrogate_explanation",
                "value": "Two surrogate-facing bundles are present while the routine explainer record is absent and provenance remains unresolved.",
                "source": "logged",
            }
        )
        partial_manifest = save_manifest(
            f"{scenario.id}_partial.json",
            build_manifest_payload(
                case_file=case_file,
                scenario=scenario,
                theorem_name="RAG analogy: partial retrieval surrogate preference",
                case_id=f"{scenario.id}_partial",
                threshold=threshold,
                support_protocol=support_protocol,
                baseline_admissibility=baseline_admissibility,
                claim_status=partial_status,
                witness_signature_ids=witness_ids,
                local_certificates=[partial_cert],
                observed_quantities=observed,
                derived_audit_quantities=derived,
                conservative_envelopes=conservative,
                analyst_parameters=analyst,
                reorganization_breakdown=transition_breakdown(
                    case_file,
                    scenario.comparison,
                    baseline_scores["rag_full"],
                    partial_scores,
                    before_stack_id="rag_full",
                    after_stack_id=scenario.actual.id,
                ),
                feasibility_diagnostics=feasibility_catalog(partial_scores),
                withheld_reason=partial_reason,
                notes="Computational analogy only; not a general theorem about all RAG systems.",
            ),
        )

        disclosure = scenario.disclosures[0]
        after_stack = apply_disclosure(scenario.actual, disclosure, case_file.issues)
        after_scores, after_preferred = evaluate_stack(case_file, scenario, after_stack, support_protocol)
        reversed_comparison = replace(
            scenario.comparison,
            target_label=scenario.comparison.rival_label,
            rival_label=scenario.comparison.target_label,
        )
        reversal_cert = local_certificate(
            case_file,
            scenario,
            after_stack,
            reversed_comparison,
            after_scores,
            threshold,
        )
        reversal_status = "reported_rag_disclosure_reversal" if reversal_cert.claim_status == "reported_exact" else "withheld"
        reversal_cert = replace(reversal_cert, claim_status=reversal_status)
        audit = disclosure_audit(
            case_file=case_file,
            scenario=scenario,
            disclosure=disclosure,
            before_stack=scenario.actual,
            after_stack=after_stack,
            before_preferred=partial_preferred,
            after_preferred=after_preferred,
            repair_margin=reversal_cert.margin,
        )
        observed_after, derived_after, conservative_after, analyst_after = _common_manifest_lists(
            case_file=case_file,
            scenario=scenario,
            actual_scores=after_scores,
            actual_stack=after_stack,
            support_protocol=support_protocol,
        )
        observed_after.append({"name": "rag_disclosure_audit", "value": audit.__dict__, "source": "logged"})
        after_manifest = save_manifest(
            f"{scenario.id}_after.json",
            build_manifest_payload(
                case_file=case_file,
                scenario=scenario,
                theorem_name="RAG analogy: corrective retrieval reversal",
                case_id=f"{scenario.id}_after",
                threshold=threshold,
                support_protocol=support_protocol,
                baseline_admissibility=baseline_admissibility,
                claim_status=reversal_cert.claim_status,
                witness_signature_ids=witness_ids,
                local_certificates=[reversal_cert],
                observed_quantities=observed_after,
                derived_audit_quantities=derived_after,
                conservative_envelopes=conservative_after,
                analyst_parameters=analyst_after,
                reorganization_breakdown=transition_breakdown(
                    case_file,
                    scenario.comparison,
                    partial_scores,
                    after_scores,
                    before_stack_id=scenario.actual.id,
                    after_stack_id=after_stack.id,
                ),
                feasibility_diagnostics=feasibility_catalog(after_scores),
                feasibility_status_changes=feasibility_changes(partial_scores, after_scores),
                disclosure_ids=[disclosure.id],
                notes="Computational analogy only; not a general theorem about all RAG systems.",
            ),
        )

        horizon = scenario.horizon or 0
        target_label = scenario.comparison.target_label
        ontology_map = _ontology_map(case_file)
        keep_scores: list[float] = []
        omit_scores: list[float] = []
        issue_memory_trajectory: list[dict[str, dict[str, int]]] = []
        erasure_step: int | None = None
        trajectory_scores: dict[str, dict[str, ScoreBreakdown]] = {}
        current_memory = dict(scenario.actual.issue_memory)
        initial_stack: StackConfig | None = None
        for step in range(horizon + 1):
            stack = replace(scenario.actual, id=f"{scenario.actual.id}_prov_t{step}", issue_memory=current_memory)
            if initial_stack is None:
                initial_stack = stack
            scores, preferred = evaluate_stack(case_file, scenario, stack, support_protocol)
            trajectory_scores[stack.id] = scores
            issue_memory_trajectory.append(current_memory)
            keep_score = max(
                breakdown.global_score
                for ontology_id, breakdown in scores.items()
                if target_label in ontology_map[ontology_id].labels
            )
            omit_score = max(
                breakdown.global_score
                for ontology_id, breakdown in scores.items()
                if target_label not in ontology_map[ontology_id].labels
            )
            keep_scores.append(keep_score)
            omit_scores.append(omit_score)
            if erasure_step is None and preferred_all_omit(preferred, case_file.candidate_ontologies, target_label):
                erasure_step = step
            current_memory = issue_memory_dict(
                transition_issue_memory(stack.records, current_memory, case_file.issues)
            )

        first_scores = trajectory_scores[f"{scenario.actual.id}_prov_t0"]
        witness_id = next(
            ontology_id
            for ontology_id in sorted(first_scores)
            if target_label in ontology_map[ontology_id].labels
        )
        boundary_state = realized_boundary_state(
            case_file,
            initial_stack,
            first_scores,
            ontology_id=witness_id,
            block_id=scenario.comparison.block_id,
            interactions=scenario.interactions,
        )
        provenance_cert = LocalCertificate(
            block_id=scenario.comparison.block_id,
            boundary_fiber_id=boundary_state.fiber_id,
            realized_boundary_state=boundary_state,
            target_label=target_label,
            rival_label=f"omit:{target_label}",
            target_min_local_score=max(keep_scores),
            rival_max_local_score=max(omit_scores),
            margin=max(keep_scores) - max(omit_scores),
            epsilon_hat=0.0,
            audit_epsilon_hat=0.0,
            exact_zero_coupling=True,
            coupling_breakdown={
                "support_spillover": 0.0,
                "issue_propagation": 0.0,
                "closure_spillover": 0.0,
                "outside_reoptimization": 0.0,
            },
            audit_breakdown={
                "support_spillover": 0.0,
                "issue_propagation": 0.0,
                "closure_spillover": 0.0,
                "outside_reoptimization": 0.0,
            },
            coupling_caps={
                "support_spillover_cap": None,
                "issue_propagation_cap": None,
                "closure_spillover_cap": None,
                "outside_reoptimization_cap": None,
            },
            withheld_reason=None,
            claim_status="reported_rag_provenance_penalty" if erasure_step is not None else "withheld",
        )
        derived_provenance = [
            {"name": "issue_memory_trajectory", "value": issue_memory_trajectory, "source": "audit_function"}
        ]
        prov_manifest = save_manifest(
            f"{scenario.id}_provenance.json",
            build_manifest_payload(
                case_file=case_file,
                scenario=scenario,
                theorem_name="RAG analogy: provenance penalty growth",
                case_id=f"{scenario.id}_provenance",
                threshold=threshold,
                support_protocol=support_protocol,
                baseline_admissibility=baseline_admissibility,
                claim_status=provenance_cert.claim_status,
                witness_signature_ids=witness_ids,
                local_certificates=[provenance_cert],
                observed_quantities=[
                    {"name": "keep_scores", "value": keep_scores, "source": "logged"},
                    {"name": "omit_scores", "value": omit_scores, "source": "logged"},
                    {"name": "erasure_step", "value": erasure_step, "source": "derived"},
                    {
                        "name": "tenure_penalty_convention",
                        "value": "Penalty uses carried tenure from issue-memory; current-step transition affects the next step.",
                        "source": "logged",
                    },
                ],
                derived_audit_quantities=derived_provenance,
                conservative_envelopes=[],
                analyst_parameters=analyst_after,
                reorganization_breakdown={
                    "trajectory": [
                        {"step": idx, "retain_score": keep, "omit_score": omit}
                        for idx, (keep, omit) in enumerate(zip(keep_scores, omit_scores))
                    ]
                },
                feasibility_diagnostics=feasibility_catalog(first_scores),
                notes="Computational analogy only; not a general theorem about all RAG systems.",
            ),
        )

        stack_scores = {
            scenario.actual.id: partial_scores,
            after_stack.id: after_scores,
            **trajectory_scores,
            **baseline_scores,
        }
        _write_score_table(f"{scenario.id}_scores.csv", stack_scores)
        _plot_scoreboards(
            f"{scenario.id}_scores.png",
            "RAG analogy score comparison",
            {scenario.actual.id: partial_scores, after_stack.id: after_scores, **baseline_scores},
        )
        _plot_tenure_series(
            f"{scenario.id}_provenance.png",
            "RAG provenance penalty trajectory",
            keep_scores,
            omit_scores,
        )
        write_rag_mapping_table(TABLE_DIR / f"{scenario.id}_mapping.md")
        outcomes.append(
            ScenarioOutcome(
                family_id=case_file.family_id,
                scenario_id=scenario.id,
                theorem_demo_name=scenario.theorem_demo_name,
                manifests=(partial_manifest, after_manifest, prov_manifest),
                actual_preferred=after_preferred,
                baseline_preferred=baseline_preferred,
                scoreboards=stack_scores,
                local_certificates=(partial_cert, reversal_cert, provenance_cert),
                disclosure_audit=audit,
                erasure_step=erasure_step,
                auxiliary={
                    "partial_preferred": partial_preferred,
                    "keep_scores": keep_scores,
                    "omit_scores": omit_scores,
                },
            )
        )
    return tuple(outcomes)


def run_case_family(case_name: str) -> tuple[ScenarioOutcome, ...]:
    if case_name in {"exact", "coupled"}:
        return _run_comparison_family(case_name)
    if case_name == "disclosure":
        return _run_disclosure_family()
    if case_name == "tenure":
        return _run_tenure_family()
    if case_name == "rag":
        return _run_rag_family()
    raise ValueError(f"Unknown case family: {case_name}")


def run_all_cases(*, write_examples: bool = False) -> dict[str, tuple[ScenarioOutcome, ...]]:
    outcomes = {case_name: run_case_family(case_name) for case_name in ("exact", "coupled", "disclosure", "tenure", "rag")}
    rows: list[dict[str, Any]] = []
    for family, family_outcomes in outcomes.items():
        for outcome in family_outcomes:
            certificate = outcome.local_certificates[-1] if outcome.local_certificates else None
            manifest_name = outcome.manifests[-1].path.name if outcome.manifests else None
            claim_status = certificate.claim_status if certificate is not None else "no_certificate"
            _append_case_summary_row(
                rows,
                family=family,
                scenario_id=outcome.scenario_id,
                claim_status=claim_status,
                actual_preferred=outcome.actual_preferred,
                certificate=certificate,
                manifest_name=manifest_name,
            )
    _write_case_summary(rows)
    if write_examples:
        _write_examples_bundle(outcomes)
    return outcomes
