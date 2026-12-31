"""Inspect test evidence or run trusted configured suites without publishing raw logs."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import tempfile

from . import __version__

MAX_BYTES = 8 * 1024 * 1024
EXIT_CODES = {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}


def check_summary(log, kind, exit_code, minimum):
    """Return a conservative, structured conclusion from one test session."""
    if type(exit_code) is not int or type(minimum) is not int or minimum < 1:
        raise ValueError("exit code must be an integer and minimum must be positive")
    counts = None
    if kind == "unittest":
        runs = re.findall(r"^Ran (\d+) tests? in [^\r\n]+$", log, re.M)
        summaries = re.findall(r"^(OK|FAILED)(?: \(([^)]+)\))?\s*$", log, re.M)
        if len(runs) == len(summaries) == 1:
            total = int(runs[0])
            state, extra = summaries[0]
            fields = {}
            valid = True
            if extra:
                for piece in extra.split(","):
                    match = re.fullmatch(r"\s*(failures|errors|skipped|expected failures|unexpected successes)=(\d+)\s*", piece)
                    if not match or match[1] in fields:
                        valid = False
                        break
                    fields[match[1]] = int(match[2])
            failed = sum(fields.get(k, 0) for k in ("failures", "errors", "unexpected successes"))
            skipped = sum(fields.get(k, 0) for k in ("skipped", "expected failures"))
            if valid and failed + skipped <= total and ((state == "FAILED") == (failed > 0)):
                counts = dict(total=total, passed=total-failed-skipped, failed=failed, skipped=skipped)
    elif kind == "node-tap":
        fields = {}
        duplicate = False
        for key, value in re.findall(r"^# (tests|pass|fail|cancelled|skipped|todo) (\d+)\s*$", log, re.M):
            duplicate |= key in fields
            fields[key] = int(value)
        if not duplicate and len(fields) == 6:
            total = fields["tests"]
            skipped = fields["skipped"] + fields["todo"] + fields["cancelled"]
            if total == fields["pass"] + fields["fail"] + skipped:
                counts = dict(total=total, passed=fields["pass"], failed=fields["fail"], skipped=skipped)
    else:
        raise ValueError("unsupported format")
    if exit_code != 0:
        state, reason = "FAIL", "nonzero_test_exit"
    elif counts is None:
        state, reason = "INCOMPLETE", "missing_or_inconsistent_summary"
    elif counts["failed"]:
        state, reason = "FAIL", "reported_failure"
    elif counts["total"] < minimum:
        state, reason = "INCOMPLETE", "below_minimum"
    elif counts["skipped"]:
        state, reason = "INCOMPLETE", "nonpassing_tests"
    else:
        state, reason = "PASS", "complete_passing_summary"
    return dict(schema_version=1, engine_version=__version__, format=kind,
                created_utc=datetime.now(timezone.utc).isoformat(),
                test_exit_code=exit_code, minimum_tests=minimum,
                counts=counts, status=state, reason=reason)


def read_bounded(path):
    with open(path, "rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("input exceeds 8 MiB")
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def write_report(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write atomically; reports contain only summarized evidence, not raw logs.
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    tmp = Path(handle.name)
    try:
        with handle:
            json.dump(data, handle, indent=2, allow_nan=False)
            handle.write("\n")
        tmp.replace(path)
    finally:
        if tmp.exists():
            tmp.unlink()


def verify_report(report):
    if not isinstance(report, dict) or report.get("schema_version") != 1:
        raise ValueError("unsupported report schema")
    kind, state, c = report.get("format"), report.get("status"), report.get("counts")
    if kind not in {"unittest", "node-tap"} or state not in EXIT_CODES:
        raise ValueError("invalid report format/status")
    x, minimum = report.get("test_exit_code"), report.get("minimum_tests")
    if type(x) is not int or type(minimum) is not int or minimum < 1:
        raise ValueError("invalid report exit code or threshold")
    if c is not None:
        keys = {"total", "passed", "failed", "skipped"}
        if not isinstance(c, dict) or set(c) != keys or any(type(c[k]) is not int or c[k] < 0 for k in keys):
            raise ValueError("invalid counts")
        if c["total"] != c["passed"] + c["failed"] + c["skipped"]:
            raise ValueError("inconsistent counts")
    expected = ("FAIL" if x != 0 or (c and c["failed"] > 0) else
                "INCOMPLETE" if c is None or c["total"] < minimum or c["skipped"] else "PASS")
    if state != expected:
        raise ValueError("inconsistent status")


def compare(before, after):
    """Compare two local results; equal counts do not prove equal test identities."""
    verify_report(before)
    verify_report(after)
    if before["format"] != after["format"]:
        raise ValueError("compare reports from the same test format")
    a,b = before["counts"],after["counts"]
    delta = {k:b[k]-a[k] for k in a} if a is not None and b is not None else None
    if after["status"] == "FAIL":
        state,reason = "FAIL","candidate_failed"
    elif before["status"] != "PASS" or after["status"] != "PASS" or delta is None:
        state,reason = "INCOMPLETE","passing_baseline_and_candidate_required"
    elif delta["total"] < 0 or delta["passed"] < 0:
        state,reason = "FAIL","passing_count_regression"
    else:
        state,reason = "PASS","no_count_regression_detected"
    return dict(schema_version=1,engine_version=__version__,format=before["format"],
                baseline_status=before["status"],candidate_status=after["status"],
                delta=delta,status=state,reason=reason,
                limitation="Counts alone cannot establish test identity or absence of other regressions.")


def run_quick(config_path, output_path):
    """Report invalid configs fail-closed; never follow a report-file symlink."""
    from .quick import quick_report

    try:
        # Keep a lexical fallback so an unresolvable config file can still
        # produce an INCOMPLETE report in its accessible containing directory.
        raw_config = Path(config_path).absolute()
        try:
            config = raw_config.resolve()
        except (OSError, RuntimeError):
            config = raw_config
        raw_output = (Path(output_path).absolute() if output_path is not None
                      else config.parent / "results" / "quick.json")
        if raw_output.is_symlink():
            raise ValueError("report file must not be a symlink")
        output = raw_output.resolve()
        if output_path is None and not output.is_relative_to(config.parent.resolve()):
            raise ValueError("default report must stay beside config")
        if output == config or raw_output == raw_config:
            raise ValueError("report cannot overwrite config")
        if output.exists() and not output.is_file():
            raise ValueError("report path must be a regular file")
        report = quick_report(config)
        write_report(output, report)
    except (OSError, ValueError, TypeError, RuntimeError):
        # Do not echo paths or exception text. An inaccessible or unsafe report
        # destination must never imply that previous evidence has been refreshed.
        print("INCOMPLETE: report_not_written (report path unavailable or unsafe; previous report not refreshed)",
              file=sys.stderr)
        return 2
    for suite in report["suites"]:
        print(f"{suite['id']}: {suite['status']} ({suite['reason']})")
    print(f"{report['status']}: {report['reason']}")
    return EXIT_CODES[report["status"]]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",action="version",version=__version__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("check",help="check one unittest or Node TAP summary")
    p.add_argument("--format",choices=("unittest","node-tap"),required=True)
    p.add_argument("--log",required=True)
    p.add_argument("--exit-code",type=int,required=True,help="actual exit code of the test process")
    p.add_argument("--minimum-tests",type=int,required=True)
    p.add_argument("--output",required=True)
    c=sub.add_parser("compare",help="compare baseline and candidate JSON reports")
    c.add_argument("--baseline",required=True);c.add_argument("--candidate",required=True);c.add_argument("--output",required=True)
    q=sub.add_parser("quick",help="run a trusted local QUICK configuration")
    q.add_argument("--config",default="quality-engine.json")
    q.add_argument("--output",help="report path; defaults to results/quick.json beside config")
    args=parser.parse_args(argv)
    try:
        if args.command=="check":
            report=check_summary(read_bounded(args.log),args.format,args.exit_code,args.minimum_tests)
        elif args.command=="compare":
            report=compare(json.loads(read_bounded(args.baseline)),json.loads(read_bounded(args.candidate)))
        else:
            return run_quick(args.config, args.output)
        write_report(args.output,report)
        print(f"{report['status']}: {report['reason']}")
        return EXIT_CODES[report["status"]]
    except (OSError,ValueError,TypeError) as e:
        print(f"INCOMPLETE: {type(e).__name__}",file=sys.stderr)
        return 2
