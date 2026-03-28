# record-absence-poc

Finite, auditable PoC v3 for fixed-frame comparison claims under missing records, disclosure, bounded coupling, and tenure-driven erasure.

Compact example:
A missing routine explanation can make a surrogate interpretation temporarily win; a later disclosure can first weaken that surrogate, then reverse it, or even hard-exclude it.

## 1. What Is This Repository For?

This repository turns a narrow theorem-facing idea from the paper into a small deterministic simulator that engineers can inspect, run, test, and audit.

The repository is for situations where missing records can change which legacy interpretation is supportable, but where the comparison frame, labels, extraction rules, and baseline admissibility are all fixed in advance.

## 2. What Concrete Problem Does It Model?

It models finite comparison problems like this:

- You have a fixed set of candidate legacy interpretations.
- Some records are present, some are missing, some are disclosed later.
- Defaults, support bundles, issue markers, and closure burdens are all explicit.
- You want the system to say either:
  reported,
  withheld,
  or infeasible,
  rather than forcing a positive story.

The core question is not "can absence invent arbitrary new labels?"

The core question is:
given a fixed frame, can record absence reorganize which existing legacy interpretation is supportable, and can a later disclosure deterministically change that answer?

## 3. What Does The Code Actually Implement?

The code implements:

- a fixed comparison frame with finite anchors, labels, candidate ontologies, defaults, bundles, issues, and closure rules,
- deterministic extraction and licensing from disclosed records,
- issue-memory transitions and closure penalties,
- state-sensitive feasibility and score computation,
- record-induced hard exclusions,
- exact and bounded-coupling certificates,
- realized boundary-state summaries and deterministic fiber ids,
- structured reorganization bookkeeping for what changed between stacks,
- JSON manifests for every case,
- a small CLI, tests, CI, and browsable sample outputs.

Architecture:

```mermaid
flowchart LR
    A["records / disclosures"] --> B["extraction + licensing"]
    B --> C["issue state + closure state"]
    C --> D["feasibility + hard exclusions"]
    D --> E["scoring + coupling audit"]
    E --> F["certificate + manifest + tables"]
```

## 4. What Are The Main Cases?

- `exact`
  zero-coupling local-to-global lifting.
- `coupled`
  one positive operational case and one withheld negative control.
- `disclosure`
  a one-step reversal plus a multi-stage disclosure trajectory with final hard exclusion.
- `tenure`
  eventual erasure from internally updated unresolved tenure.
- `rag`
  a synthetic retrieval analogy using the same finite machinery.

More detail is in [docs/CASES.md](docs/CASES.md).

## 5. What Should I Expect To See When I Run It?

Expected case summary:

| Case | Expected outcome | Margin | Epsilon |
| --- | --- | ---: | ---: |
| `exact_zero_coupling` | `reported_exact` | 5.0 | 0.0 |
| `coupled_positive` | `reported_operational` | 5.0 | 0.7 |
| `coupled_negative_control` | `withheld` | 5.0 | 2.6 |
| `disclosure_reversal` | `reported_exact_after_disclosure` | 3.0 | 0.0 |
| `disclosure_multistage_hard_exclusion` | stage 0 surrogate wins, stage 2 surrogate hard-excluded | 4.0 at final stage | 0.0 |
| `tenure_erasure` | erasure at step 3 | 2.0 | 0.0 |
| `rag_analogy` | surrogate under partial retrieval, routine after corrective retrieval | 4.5 then 3.5 | 0.0 |

The CLI prints a short summary for each case, including:

- preferred ontology,
- claim status,
- local margin,
- `epsilon_hat`,
- withheld reason if any,
- final manifest path.

## 6. What Are The Outputs And How Do I Inspect Them?

Generated outputs:

- `manifests/*.json`
  machine-readable claim reports.
- `outputs/tables/*.csv`
  scores, case summaries, and transition diagnostics.
- `outputs/figures/*.png`
  small trajectory and comparison plots.

Committed browsable examples:

- [docs/examples/sample_manifest.json](docs/examples/sample_manifest.json)
- [docs/examples/sample_case_summary.csv](docs/examples/sample_case_summary.csv)
- [docs/examples/sample_disclosure_trajectory.csv](docs/examples/sample_disclosure_trajectory.csv)
- [docs/examples/sample_results_table.csv](docs/examples/sample_results_table.csv)

Tiny manifest snippet:

```json
{
  "case_id": "disclosure_multistage_hard_exclusion_stage2",
  "final_claim_status": "reported_exact_after_disclosure",
  "realized_boundary_fiber_identifiers": [
    "outside:none|issues:clear|closure:clear|conflict:no|interactions:none"
  ],
  "withheld_reason": null,
  "hard_exclusion_reasons": {
    "O_SN": {
      "categories": ["record_induced_hard_incompatibility"]
    }
  }
}
```

## 7. Why Might This Be Useful In Practice?

This framing is useful in concrete engineering contexts such as:

- provenance-sensitive record systems,
- archive or disclosure workflows with controlled release of records,
- auditable comparison pipelines that must separate observed facts from analyst parameters,
- retrieval-style systems where missing sources change which legacy interpretation is supportable,
- systems that must refuse unjustified claims instead of smoothing over missing evidence.

Why care:

- It shows how to build a deterministic comparison engine that can say "withheld" instead of hallucinating confidence.
- It separates observed quantities, audit-derived quantities, and external conservative caps.
- It gives you machine-readable evidence for why a claim was reported, withheld, or rendered infeasible.

## 8. What Does It Explicitly NOT Claim?

- This is not unrestricted ontology generation from absence.
- This is not unrestricted label creation from missing evidence.
- This is not a universal implementation of the paper.
- This is not a general theorem about all retrieval systems or all RAG pipelines.
- This does not use hidden evidence, hidden defaults, hidden support edges, or opaque LLM judgment inside the core engine.
- This does not make a strong baseline identifiability claim beyond the explicit baseline preorder in the repository.

## 9. How Do I Run It Locally With uv?

```bash
uv sync --dev
uv run pytest
uv run python -m record_absence_poc.cli run exact
uv run python -m record_absence_poc.cli run coupled
uv run python -m record_absence_poc.cli run disclosure
uv run python -m record_absence_poc.cli run tenure
uv run python -m record_absence_poc.cli run rag
uv run python -m record_absence_poc.cli run all
uv run python -m record_absence_poc.cli export manifests
uv run python -m record_absence_poc.cli validate
```

## 10. How Do I Interpret `reported`, `withheld`, And `infeasible`?

- `reported_exact`
  exact claim with zero final coupling.
- `reported_operational`
  local margin cleared the bounded-coupling threshold.
- `withheld`
  the sufficient condition did not justify the stronger claim.
- `infeasible`
  the candidate ontology is excluded by hard constraints or loses feasibility under state-sensitive admissibility.

The negative control is intentionally withheld. That is a feature, not a failure.

The hard-exclusion disclosure trajectory intentionally shows a stronger outcome than score loss alone: a later record can make a previously viable ontology hard-incompatible.

## 11. What Are The Main Limitations?

- The repository is finite and synthetic.
- Coupling values are upper bounds, not exact causal decompositions.
- Boundary fibers are finite state summaries inside this simulator, not a universal boundary formalism.
- Penalty conventions are explicit modeling choices.
- The RAG demo is a computational analogy, not a general retrieval theorem.

See [docs/LIMITS.md](docs/LIMITS.md) for the narrow claim and explicit non-claims.

## Repo Map

- [`src/record_absence_poc/`](src/record_absence_poc/)
  engine, manifests, diagnostics, CLI.
- [`configs/`](configs/)
  published finite cases and protocol inputs.
- [`docs/`](docs/)
  navigation, results, theory-to-code mapping, limits, and examples.
- [`docs/RESULTS.md`](docs/RESULTS.md)
  concise deterministic results.
- [`docs/THEORY_TO_CODE.md`](docs/THEORY_TO_CODE.md)
  mapping from paper concepts to runtime objects.
- [`docs/MANIFEST_SCHEMA.md`](docs/MANIFEST_SCHEMA.md)
  top-level manifest fields and their intent.
- [`tests/`](tests/)
  regression tests for exact, coupled, disclosure, hard exclusion, examples, docs, and issue-memory.
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml)
  lightweight CI for `uv sync`, tests, CLI smoke runs, and manifest generation.

## Development

Use the uv-managed environment only. The repository commits `.python-version` and targets Python `3.12`.

Release checks:

- `uv run pytest`
- `uv run python -m record_absence_poc.cli run all`
- `uv run python -m record_absence_poc.cli validate`
- `bash scripts/check_release.sh`

## Citation And Attribution

- Paper DOI: [10.5281/zenodo.19272154](https://doi.org/10.5281/zenodo.19272154)
- Citation metadata: [CITATION.cff](CITATION.cff)
- Repository license: [Apache License 2.0](LICENSE)
- Paper license: `CC-BY-4.0`
