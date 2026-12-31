# Development preview validation

Validation performed on Linux, Python 3.12.16 and Node.js 24.24.0, 2026-12-26.

- 28/28 Python unittest cases passed.
- Real Python test log parsed: PASS, 28 passed, no skips or failures.
- Node.js example: 2/2 tests passed; the actual TAP summary parsed as PASS.
- Comparing the same passing baseline with itself returned PASS (zero count delta).
- Negative unit cases cover failures, skips, malformed and duplicated summaries, count regressions, report inconsistency and oversized input.
- Python source compiled successfully.
- Windows/macOS execution, external projects and real-world performance are not independently validated.

## v0.2 QUICK candidate (2026-12-26)

- Linux, Python 3.12.16 and Node.js 24.24.0: 44/44 Python tests (28 existing + 16 new).
- Actual `python -m quality_engine quick`: PASS, 44/44 Python and 2/2 Node example tests, combined JSON report.
- New tests cover an external project, failure, skipped tests, insufficient counts, timeout, missing executable, invalid UTF-8, output cap, invalid/duplicate configuration, unsafe argv and cwd, mixed verdict precedence, stale report replacement and report redaction.
- No Windows/macOS execution, arbitrary project compatibility, package installation or isolation guarantee was verified. The runner is for explicitly trusted test code, not a sandbox.

### Path-resolution follow-up

- After fixing invalid config/cwd path resolution, 51/51 Python tests and 2/2 Node example tests passed via the actual QUICK entry point on Linux.
- Seven added CLI regressions cover self-referential config and cwd symlinks after a prior PASS, output-file symlink loops, protection of linked targets, default output-directory escape, existing directories, and explicit output-parent loops. Safe stale reports become INCOMPLETE; unsafe destinations are not written and return exit code 2 with a sanitized report_not_written diagnostic. Platforms without symlink privileges skip symlink-specific tests, which cannot make QUICK report PASS.

### Interrupted QUICK follow-up (2026-12-30)

- On Linux, reproduced stale PASS on the previous candidate: run three suites successfully, then run again with the second suite blocking; send SIGINT after its marker appears. Old output stayed byte-identical PASS, process returned signal -2 with KeyboardInterrupt.
- The corrected candidate returns exit 2 with a fresh INCOMPLETE (run_interrupted) combined report containing the first completed suite only. No third-suite marker, delayed second-suite marker, or traceback was observed. This is a bounded Linux SIGINT scenario, not a general process-tree or Windows guarantee.
- Three portable mock-based regression tests check interruption during config validation, no subsequent suite launch with retained completed evidence, and preservation of known failure. Actual QUICK passed 54/54 Python and 2/2 Node tests on Linux.
- Forced termination, a second interruption during report writing, and Windows/macOS signal handling were not independently tested. No merge or release.

### Unicode configuration follow-up (2026-12-31)

- Reproduced on the previous Linux candidate: after a passing QUICK run, a JSON config with a lone surrogate in a later suite's argument produced exit 2 and a misleading report_not_written message while leaving the earlier PASS report byte-identical.
- The new validation rejects malformed Unicode in argv and cwd before any suite runs. A safe destination is refreshed with INCOMPLETE (invalid_or_unavailable_config); the first suite's launch marker remains absent. Valid Unicode remains supported. OS argument encoding errors after validation now produce a structured INCOMPLETE per-suite result.
- Three regression tests: real stale report replacement with no suite launch, bad cwd rejection before launch, and a mocked OS encoding error. Actual QUICK passed 57/57 Python and 2/2 Node tests on Linux. Windows/macOS remain unverified. No merge or release.
