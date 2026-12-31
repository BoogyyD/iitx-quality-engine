# IITX Quality Engine (Open Source Edition)

**Development preview v0.2.0** — a small, offline test-evidence gate for software projects, including AI-assisted development.

An agent's report that a task is complete is not a test result. This tool evaluates actual test summaries, requires an expected minimum test count, treats skipped or incomplete evidence as incomplete, and produces structured JSON that can be inspected later.

## Current features

- Python standard library only; no external service, account, API key or model.
- Supports a single Python unittest summary and a single Node.js test-runner TAP summary.
- Three explicit verdicts: PASS (0), FAIL (1), INCOMPLETE (2).
- Detects missing, inconsistent, repeated summaries, unexpected minimum counts and non-passing tests.
- Compares baseline and candidate report counts. No raw test log or file path is included in reports.
- QUICK runs explicitly configured trusted local suites with per-suite timeouts, an output cap, and a combined JSON report. `check` and `compare` only read existing evidence.
- The engine does not install software, upload data, or itself call the network. Test programs run as the current user and can use local resources or the network; use only trusted, reviewed tests and configurations.

## Automatic QUICK

From the cloned engine directory, with Python 3.11+ and Node.js available:

```sh
python -m quality_engine quick
```

This uses the checked-in [`quality-engine.json`](quality-engine.json) and writes an atomic `results/quick.json` beside the config. Every declared suite is required; one failure returns FAIL (1), any other incomplete suite returns INCOMPLETE (2), and only all required suites passing returns PASS (0). UTF-8 output is capped at 8 MiB per suite. Raw logs, command arguments, process environment and absolute paths are not copied into reports; choose non-sensitive suite IDs. There are no automatic installs or shell command strings.

To check a different project, create its own versioned `quality-engine.json` using the example, customize suite IDs, test paths and meaningful minimum test counts, and from the engine directory run `python -m quality_engine quick --config /path/to/project/quality-engine.json`. The config's directory is the project root; each optional `cwd` must resolve to an existing directory inside that root. `--output` overrides the report location. `argv` is an explicit array: start with `["{python}", "-m", "unittest"]` for Python (the current interpreter) or `["node", "--test", "--test-reporter=tap"]` for Node. Each `timeout_seconds` is an integer 1–600 and each `minimum_tests` is a positive integer; IDs are unique ASCII letters, numbers, dots, underscores or hyphens, and at most 32 suites are accepted. Arguments and relative working directories must be valid Unicode (no unpaired surrogate code points). Invalid config launches no suites and replaces previous QUICK evidence with an INCOMPLETE report where the destination is safe and writable. Symlinked report files and default report paths escaping the config directory are rejected; an unavailable or unsafe destination returns INCOMPLETE and explicitly says the previous report was not refreshed. A missing executable, OS argument encoding error, timeout, invalid UTF-8, excessive output, or incomplete summary cannot pass; missing prerequisites are not installed. Ctrl+C during config validation or suite execution stops subsequent suites and writes fresh evidence for completed suites: INCOMPLETE (exit 2), or FAIL (exit 1) if an earlier suite already failed. Forced termination or interruption during report writing cannot guarantee fresh evidence; always check the exit code and use a separate report path for each run.

**Trust boundary:** QUICK executes your local tests under your permissions; it is not isolated execution and does not guarantee network or filesystem confinement. On POSIX, timeouts terminate the process group on a best-effort basis; on Windows, only the direct process is guaranteed to be targeted. Tests must not leave persistent child processes. Configurations from untrusted sources should never be run. This preview supports Python unittest and Node TAP only, and the engine must be importable; other ecosystems and package distribution remain proposed work. Each combined QUICK report is distinct from a single-suite check report and is not accepted by `compare` yet.

## Manual evidence checks

Python 3.11+ is recommended; the release candidate is tested with Python 3.12. Clone or download the project and run commands from its root directory. No install step is needed.

### Linux/macOS shell

```sh
mkdir -p results
python3 -m unittest discover -s tests > results/tests.log 2>&1
rc=$?
python3 -m quality_engine check --format unittest --log results/tests.log --exit-code "$rc" --minimum-tests 57 --output results/baseline.json
```

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force results | Out-Null
python -m unittest discover -s tests *> results/tests.log
$rc = $LASTEXITCODE
python -m quality_engine check --format unittest --log results/tests.log --exit-code $rc --minimum-tests 57 --output results/baseline.json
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
