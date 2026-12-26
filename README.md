# IITX Quality Engine (Open Source Edition)

**Development preview v0.1.0** — a small, offline test-evidence gate for software projects, including AI-assisted development.

An agent's report that a task is complete is not a test result. This tool evaluates actual test summaries, requires an expected minimum test count, treats skipped or incomplete evidence as incomplete, and produces structured JSON that can be inspected later.

## Current features

- Python standard library only; no external service, account, API key or model.
- Supports a single Python unittest summary and a single Node.js test-runner TAP summary.
- Three explicit verdicts: PASS (0), FAIL (1), INCOMPLETE (2).
- Detects missing, inconsistent, repeated summaries, unexpected minimum counts and non-passing tests.
- Compares baseline and candidate report counts. No raw test log or file path is included in reports.
- Does not execute project code, install software, upload data, or call the network.

## Quick start

Python 3.11+ is recommended; the release candidate is tested with Python 3.12. Clone or download the project and run commands from its root directory. No install step is needed.

### Linux/macOS shell

```sh
mkdir -p results
python3 -m unittest discover -s tests > results/tests.log 2>&1
rc=$?
python3 -m quality_engine check --format unittest --log results/tests.log --exit-code "$rc" --minimum-tests 28 --output results/baseline.json
```

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force results | Out-Null
python -m unittest discover -s tests *> results/tests.log
$rc = $LASTEXITCODE
python -m quality_engine check --format unittest --log results/tests.log --exit-code $rc --minimum-tests 28 --output results/baseline.json
```

PowerShell 7 or UTF-8 test logs are required (Windows PowerShell 5 may produce UTF-16 logs when redirecting).

After changing a project, capture a fresh test log and generate a candidate report with the same minimum and format. Then run:

```sh
python3 -m quality_engine compare --baseline results/baseline.json --candidate results/candidate.json --output results/comparison.json
```

The example Node suite can be checked with `node --test --test-reporter=tap examples/test_example.cjs`; capture its log and real exit code, use `--format node-tap --minimum-tests 2`.

## What this does not prove

A passing summary is evidence only for the provided test run. Logs and exit codes must come from trusted test execution. Counts do not establish test identity, coverage, provenance, correct behavior on untested cases, security, or production performance. This is not a sandbox, vulnerability scanner, or replacement for human review. Reports are not cryptographically signed. Inconsistent or unsupported input fails closed; logs over 8 MiB are not accepted. Use separate report paths for each run.

The standalone public edition is inspired by the internal IITX Quality Engine's evidence-first approach. It is not the internal trading project's implementation, and intentionally includes no exchange adapters, financial strategies, proprietary code, live feeds or private data. QUICK/STRESS/OBSERVE compatibility and reports from the internal tool are not claimed here.

## Development

See [ROADMAP.md](ROADMAP.md) for proposed milestones and concrete acceptance checks. See [CONTRIBUTING.md](CONTRIBUTING.md) for reporting improvements. No adoption, production usage or completed roadmap milestone is implied by listing it here.
