# Development preview validation

Validation performed on Linux, Python 3.12.16 and Node.js 24.24.0, 2026-12-26.

- 28/28 Python unittest cases passed.
- Real Python test log parsed: PASS, 28 passed, no skips or failures.
- Node.js example: 2/2 tests passed; the actual TAP summary parsed as PASS.
- Comparing the same passing baseline with itself returned PASS (zero count delta).
- Negative unit cases cover failures, skips, malformed and duplicated summaries, count regressions, report inconsistency and oversized input.
- Python source compiled successfully.
- Windows/macOS execution, external projects and real-world performance are not independently validated.
