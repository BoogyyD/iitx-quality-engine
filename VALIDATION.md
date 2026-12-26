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
