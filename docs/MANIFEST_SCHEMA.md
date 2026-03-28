# Manifest Schema

PoC v3 manifests are JSON claim reports. They are designed for inspection first, not compactness.

## Core Identity Fields

- `frame_identifier`
- `frame_hash`
- `theorem_demo_name`
- `case_id`
- `support_protocol_identifier`
- `support_protocol_hash`

## Boundary-State Fields

- `realized_boundary_state_summary`
  machine-readable grouped state:
  outside support,
  outside issues,
  outside closure,
  conflict and interaction.
- `realized_boundary_state_human_summary`
  compact readable string for the same state.
- `realized_boundary_fiber_identifiers`
  deterministic fiber ids derived from realized state.

## Comparison And Certification Fields

- `local_margins`
- `coupling_budgets`
- `final_epsilon_hat`
- `final_claim_status`
- `withheld_reason`

## Feasibility Fields

- `feasibility_diagnostics`
  per-ontology feasibility, hard exclusions, violation vectors, derived constraints.
- `feasibility_status_changes`
  before/after deltas for staged cases.
- `hard_exclusion_reasons`
  per-ontology reasons when hard exclusion occurs.

Hard-exclusion categories currently include:

- `static_axiom_failure`
- `static_protocol_constraint`
- `record_induced_hard_incompatibility`

## Bookkeeping Fields

- `reorganization_breakdown`
  structured contribution bookkeeping for support, issue, closure, reoptimization, and feasibility shifts.
- `disclosure_stage_metadata`
  stage index and trajectory length for staged disclosure cases.
- `disclosure_identifiers`

## Audit Separation

- `observed_quantities`
  values read directly from current stack state or run state.
- `derived_audit_quantities`
  values computed by deterministic audit functions.
- `conservative_envelopes`
  external caps or envelopes.
- `analyst_chosen_parameters`
  protocol and comparison settings chosen outside the observed stack.

## Validation

Manifest hashing and field validation live in [`src/record_absence_poc/manifests.py`](../src/record_absence_poc/manifests.py).
