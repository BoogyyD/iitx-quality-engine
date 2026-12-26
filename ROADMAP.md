# Development roadmap

Status: proposed direction for the public edition. The first release is intentionally small. Priorities may change based on test results and real user feedback. No delivery dates or unimplemented features are promised.

| Priority | Feature | Acceptance criteria |
|---|---|---|
| P0 v0.1 | Test Evidence Gate | Parse unittest and Node TAP; classify PASS/FAIL/INCOMPLETE; validate count consistency, minimum tests and exit status; output JSON. |
| P1 v0.2 candidate | Reproducible QUICK profiles | Implemented for unittest and Node TAP: explicit versioned config, required suites, per-suite timeout and minimum count, combined evidence. Future: installation convenience and more adapters. No automatic installs. |
| P1 | Test Identity and Regression Guard | Collect stable test identifiers from supported structured formats; detect removed or skipped mandatory tests even when totals are unchanged. Compare project revisions only when both inputs are verified. |
| P1 | Evidence Packs | Export machine-readable summaries, revision metadata and sanitized diagnostics. Add checksums and a small offline HTML dashboard. Never bundle raw credentials or environments by default. |
| P2 | STRESS / performance budgets | Deterministic fixtures with fixed seeds, repeatable workload, per-run wall time and percentiles, CPU/memory where supported. Separate synthetic measurements from live observations; flag noisy samples rather than claiming unsupported speedups. |
| P2 | OBSERVE / read-only health | Opt-in local process metrics and explicitly configured loopback endpoint adapters; bounded sampling, no remote access or mutations, explicit unknown/missing states. |
| P2 | Smart Testing | Recommend relevant suites based on changed paths; preserve mandatory baseline coverage and require an explanation for omitted suites. |
| P3 | CI and language adapters | Add JUnit XML and pytest adapters, a documented GitHub Actions example and a portable specification for plugin authors. |
| P3 | Independent model/agent comparison | Run identical small tasks with declared model, effort, version, runtime and expected outputs; keep failures and regressions. Use deterministic checks rather than relying solely on model criticism. |

## Development rules

- Every change needs a defined purpose, narrow scope and reproducible acceptance evidence.
- Prefer reuse over rebuilding; new dependencies need justification.
- Do not claim real-world performance from synthetic tests.
- Keep secrets, live financial data and private repositories out of examples.
- Roadmap items are hypotheses until implemented and tested; contributions and issue reports are welcome.
