# Cases

## `exact`

- Purpose:
  show exact local-to-global lifting when coupling is zero.
- Main point:
  a missing routine explanation changes the preferred ontology, but the certificate only reports because `epsilon_hat = 0`.

## `coupled`

- `coupled_positive`
  local margin clears the bounded-coupling threshold.
- `coupled_negative_control`
  claim is withheld because the audited bound is too large relative to the margin.

Read the negative control together with its `withheld_reason`.

## `disclosure`

- `disclosure_reversal`
  one-step deterministic corrective disclosure.
- `disclosure_multistage_hard_exclusion`
  three stages:
  stage 0 surrogate wins,
  stage 1 routine hint weakens the surrogate but does not reverse,
  stage 2 official classification plus routine memo hard-excludes the surrogate.

This is the strongest PoC v3 disclosure case because it distinguishes:

- score change,
- feasibility/admissibility change,
- hard exclusion from newly disclosed records.

## `tenure`

- Purpose:
  show eventual erasure under internally updated issue-memory.
- Convention:
  penalty uses carried tenure from prior issue-memory; the transition update affects the next step.

## `rag`

- Purpose:
  explain the fixed-frame machinery through a synthetic retrieval analogy.
- Interpretation:
  analogy only, not a universal result about retrieval systems.
