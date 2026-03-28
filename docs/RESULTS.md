# Results

These values come from deterministic PoC v3 runs.

## Exact Case

- Scenario: `exact_zero_coupling`
- Preferred ontology: `O_SN`
- Local margin: `5.0`
- Final `epsilon_hat`: `0.0`
- Claim status: `reported_exact`

## Coupled Cases

### Positive Case

- Scenario: `coupled_positive`
- Preferred ontology: `O_SN`
- Local margin: `5.0`
- Coupling breakdown:
  support `0.4`
  issue `0.0`
  closure `0.0`
  reoptimization `0.3`
- Final `epsilon_hat`: `0.7`
- Claim status: `reported_operational`

### Negative Control

- Scenario: `coupled_negative_control`
- Preferred ontology: `O_RP`
- Local margin: `5.0`
- Coupling breakdown:
  support `1.2`
  issue `0.0`
  closure `0.8`
  reoptimization `0.6`
- Final `epsilon_hat`: `2.6`
- Claim status: `withheld`
- Withheld reason:
  `margin 5.000 <= 2.0 * epsilon_hat 2.600; dominant budget component is support_spillover=1.200`

## Disclosure Cases

### One-Step Reversal

- Scenario: `disclosure_reversal`
- Stage 0 preferred ontology: `O_SN`
- Stage 1 preferred ontology: `O_RN`
- Defeated default: `d_sub_redaction`
- Removed bundle: `b2`
- Added bundle: `b3`
- Surrogate feasibility:
  before `True`
  after `False`
- Surrogate violation vector:
  before `(0, 0, 0, 0)`
  after `(0, 0, 1, 0)`

### Multi-Stage Hard-Exclusion Trajectory

- Scenario: `disclosure_multistage_hard_exclusion`
- Stage 0:
  surrogate wins.
- Stage 1:
  routine hint appears, surrogate still wins.
- Stage 2:
  routine explanation plus official classification make `O_SN` hard-excluded.
- Stage 2 hard-exclusion category:
  `record_induced_hard_incompatibility`
- Final preferred ontology: `O_RN`

The trajectory table is committed at [docs/examples/sample_disclosure_trajectory.csv](examples/sample_disclosure_trajectory.csv).

## Tenure Case

- Scenario: `tenure_erasure`
- Retain trajectory: `[2.0, 1.0, 0.0, -1.0, -2.0, -3.0]`
- Omit trajectory: `[0.0, 0.0, 0.0, 0.0, 0.0, 0.0]`
- Erasure step: `3`
- Convention:
  penalty uses carried tenure from issue-memory, not same-step updated tenure.

## RAG Analogy

- Scenario: `rag_analogy`
- Partial retrieval preferred ontology: `H_SURROGATE`
- Partial explanation:
  two surrogate-facing bundles are present while the routine explainer record is absent.
- After corrective retrieval preferred ontology: `H_ROUTINE`
- Provenance-driven erasure step: `5`

## Reading The Results

- `reported` means the configured sufficient condition was met.
- `withheld` means the code refused the stronger claim.
- `hard-excluded` means newly available records created a deterministic incompatibility, not merely a score loss.
