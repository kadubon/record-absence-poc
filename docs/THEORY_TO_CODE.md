# Theory To Code

PoC v3 keeps the paper's narrow claim and maps it to explicit runtime objects.

## Fixed Comparison Frame

- Config inputs: [`configs/*.yaml`](../configs/)
- Loader and hashes: [`src/record_absence_poc/frame.py`](../src/record_absence_poc/frame.py)
- Dataclasses: [`src/record_absence_poc/types.py`](../src/record_absence_poc/types.py)

The frame fixes anchors, labels, candidate ontologies, defaults, bundles, issues, closure rules, and baseline admissibility inputs before comparison begins.

## Extraction And Licensing

- Defaults and bundle triggering: [`src/record_absence_poc/extraction.py`](../src/record_absence_poc/extraction.py)
- Licensed bundle selection: [`src/record_absence_poc/licensing.py`](../src/record_absence_poc/licensing.py)

No hidden records or hidden support edges are inserted at runtime.

## Hard Constraints

- Main logic: [`src/record_absence_poc/feasibility.py`](../src/record_absence_poc/feasibility.py)

PoC v3 separates:

- frame axioms:
  for example mutual exclusion between designated labels,
- static protocol constraints:
  supported in the schema via `protocol_forbidden_combinations`,
- record-induced hard constraints:
  for example a disclosed classification record hard-excluding a surrogate label.

This is the main scientific step beyond PoC v2.

## State-Sensitive Admissibility

- Feasibility and violation structure: [`src/record_absence_poc/feasibility.py`](../src/record_absence_poc/feasibility.py)
- Stack evaluation: [`src/record_absence_poc/scoring.py`](../src/record_absence_poc/scoring.py)

PoC v3 distinguishes hard exclusion from softer state-sensitive admissibility changes. A disclosure can now:

- lower score,
- change the violation vector,
- or hard-exclude an ontology.

## Realized Boundary State

- Boundary derivation: `realized_boundary_state()` in [`src/record_absence_poc/scoring.py`](../src/record_absence_poc/scoring.py)

The boundary summary is grouped into:

- outside support state,
- outside issue state,
- outside closure state,
- conflict and interaction state.

Each manifest exports both machine-readable grouped fields and a compact human summary string.

## Bounded Coupling

- Audit logic: [`src/record_absence_poc/certificates.py`](../src/record_absence_poc/certificates.py)

PoC v3 keeps four explicit upper-bound components:

- support spillover,
- issue propagation,
- closure spillover,
- outside reoptimization.

When a claim is withheld, the manifest now records a deterministic `withheld_reason`.

## Reorganization Bookkeeping

- Diagnostics helpers: [`src/record_absence_poc/diagnostics.py`](../src/record_absence_poc/diagnostics.py)

PoC v3 adds structured contribution bookkeeping for:

- support change,
- issue-state change,
- closure change,
- reoptimization / coupling change,
- feasibility-status change.

This is bookkeeping, not a universal causal semantics.

## Disclosure Trajectories

- Update operator: [`src/record_absence_poc/update.py`](../src/record_absence_poc/update.py)
- Disclosure runner: [`src/record_absence_poc/simulate.py`](../src/record_absence_poc/simulate.py)

The disclosure family now supports multi-stage trajectories and stage metadata in manifests.

## Tenure And Issue Memory

- Transition logic: [`src/record_absence_poc/issue_state.py`](../src/record_absence_poc/issue_state.py)

The default convention is conservative and explicit:

- current-step penalties use carried tenure from existing issue-memory,
- transition updates affect the next step.

## Manifests

- Validation: [`src/record_absence_poc/manifests.py`](../src/record_absence_poc/manifests.py)
- Assembly: [`src/record_absence_poc/certificates.py`](../src/record_absence_poc/certificates.py)

Each manifest records:

- identity and hashing fields,
- boundary state,
- local margins,
- coupling breakdown,
- claim status and withheld reason,
- feasibility diagnostics,
- hard-exclusion reasons,
- reorganization bookkeeping,
- observed vs derived vs externally capped quantities.
