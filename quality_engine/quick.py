"""Run explicitly configured, trusted test commands. This is not a sandbox."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import threading
import time

from . import __version__
from .cli import MAX_BYTES, check_summary, read_bounded

MAX_SUITES = 32
MAX_TIMEOUT_SECONDS = 600


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate config key")
        result[key] = value
    return result


def _keys(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= set(value) <= set(required) | set(optional):
        raise ValueError("invalid config fields")


def load_config(path):
    """Validate all suites before running any commands; resolve relative cwd inside project."""
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("config must be a regular file")
    root = path.parent
    data = json.loads(read_bounded(path), object_pairs_hook=_unique_pairs)
    _keys(data, ("schema_version", "suites"))
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unknown config schema")
    suites = data["suites"]
    if not isinstance(suites, list) or not 1 <= len(suites) <= MAX_SUITES:
        raise ValueError("invalid suite count")
    ids = set()
    resolved = []
    for suite in suites:
        _keys(suite, ("id", "format", "argv", "minimum_tests", "timeout_seconds"), ("cwd",))
        name = suite["id"]
        kind = suite["format"]
        argv = suite["argv"]
        minimum = suite["minimum_tests"]
        timeout = suite["timeout_seconds"]
        cwd = suite.get("cwd", ".")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name) or name in ids:
            raise ValueError("invalid or duplicate suite id")
        ids.add(name)
        if kind not in ("unittest", "node-tap"):
            raise ValueError("unsupported suite format")
        if not isinstance(argv, list) or not argv or len(argv) > 128:
            raise ValueError("argv must be a nonempty string array")
        if any(not isinstance(arg, str) or not arg or "\x00" in arg or len(arg) > 4096 for arg in argv):
            raise ValueError("invalid argv item")
        # JSON escapes can decode into lone surrogate code points. Reject them
        # before running any suite: such strings are not portable Unicode argv.
        for arg in argv:
            arg.encode("utf-8")
        # No shell strings or arbitrary command wrappers. v1 supports only the two
        # framework entry points; the tests and their dependencies are still trusted code.
        if kind == "unittest":
            if argv[:3] != ["{python}", "-m", "unittest"]:
                raise ValueError("unittest must use {python} -m unittest")
            argv = [sys.executable, *argv[1:]]
        elif argv[:3] != ["node", "--test", "--test-reporter=tap"]:
            raise ValueError("node-tap must use node --test --test-reporter=tap")
        if type(minimum) is not int or minimum < 1:
            raise ValueError("minimum_tests must be positive")
        if type(timeout) is not int or not 1 <= timeout <= MAX_TIMEOUT_SECONDS:
            raise ValueError("invalid timeout_seconds")
        if not isinstance(cwd, str) or Path(cwd).is_absolute():
            raise ValueError("cwd must be a relative path")
        cwd.encode("utf-8")
        try:
            workdir = (root/cwd).resolve(strict=True)
        except (OSError, RuntimeError):
            raise ValueError("cwd must resolve inside project") from None
        if not workdir.is_relative_to(root) or not workdir.is_dir():
            raise ValueError("cwd must be an existing directory inside project")
        resolved.append(dict(id=name, format=kind, argv=argv, minimum=minimum,
                             timeout=timeout, cwd=workdir))
    return resolved


def _stop(proc):
    """Best effort cleanup: kill the POSIX process group, or the direct Windows child."""
    try:
        if sys.platform == "win32":
            if proc.poll() is None:
                proc.kill()
        else:
            # Includes descendants retaining the captured pipe after their parent exits.
            # Children deliberately creating separate groups are outside this guarantee.
            import os
            os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def _run(suite):
    started = time.monotonic()
    evidence = dict(id=suite["id"], format=suite["format"],
                    minimum_tests=suite["minimum"], timeout_seconds=suite["timeout"],
                    test_exit_code=None, counts=None)

    def done(status, reason, **fields):
        return {**evidence, **fields, "status": status, "reason": reason,
                "duration_seconds": round(time.monotonic()-started, 3)}

    try:
        proc = subprocess.Popen(suite["argv"], cwd=suite["cwd"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, shell=False,
                                start_new_session=sys.platform!="win32")
    except FileNotFoundError:
        return done("INCOMPLETE", "executable_not_found")
    except UnicodeError:
        # Even valid Unicode arguments may be unsupported by the OS encoding.
        return done("INCOMPLETE", "argument_encoding_error")
    except OSError:
        return done("INCOMPLETE", "launch_error")

    captured = bytearray()
    exceeded = threading.Event()
    finished = threading.Event()
    read_error = threading.Event()

    def capture():
        try:
            while True:
                chunk = proc.stdout.read1(65536)
                if not chunk:
                    break
                remaining = MAX_BYTES-len(captured)
                captured.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    exceeded.set()
                    break
        except (OSError, ValueError):
            read_error.set()
        finally:
            finished.set()

    reader = threading.Thread(target=capture, daemon=True)
    reader.start()
    deadline = started + suite["timeout"]
    try:
        while True:
            if exceeded.is_set():
                _stop(proc)
                return done("INCOMPLETE", "output_limit_exceeded")
            if read_error.is_set():
                _stop(proc)
                return done("INCOMPLETE", "output_capture_error")
            if time.monotonic() >= deadline:
                _stop(proc)
                return done("INCOMPLETE", "timeout")
            if proc.poll() is not None and finished.is_set():
                break
            time.sleep(0.01)
        # Recheck after the reader finishes to ensure incomplete capture cannot pass.
        if exceeded.is_set() or read_error.is_set():
            return done("INCOMPLETE", "output_capture_error")
        try:
            log = bytes(captured).decode("utf-8-sig").replace("\r\n", "\n")
        except UnicodeDecodeError:
            return done("INCOMPLETE", "invalid_utf8_output", test_exit_code=proc.returncode)
        try:
            result = check_summary(log, suite["format"], proc.returncode, suite["minimum"])
        except ValueError:
            return done("INCOMPLETE", "invalid_test_summary", test_exit_code=proc.returncode)
        return done(result["status"], result["reason"], test_exit_code=proc.returncode,
                    counts=result["counts"])
    finally:
        if proc.poll() is None or not finished.is_set():
            _stop(proc)
        # Closing a pipe while the reader is blocked can hang on Windows; the reader
        # is a daemon and any outliving child is outside the process isolation contract.
        if finished.wait(0.1):
            proc.stdout.close()


def quick_report(config):
    report = dict(report_type="quick", schema_version=1, config_schema_version=1,
                  engine_version=__version__, created_utc=datetime.now(timezone.utc).isoformat(),
                  status="INCOMPLETE", reason="invalid_or_unavailable_config", suites=[],
                  limitation="Trusted test execution only; not a sandbox or proof of coverage.")
    try:
        try:
            suites = load_config(config)
        except (ValueError, TypeError, OSError, UnicodeError, RuntimeError):
            return report
        for suite in suites:
            report["suites"].append(_run(suite))
    except KeyboardInterrupt:
        # Keep completed evidence and stop before launching another suite.
        # An interrupted run cannot leave the previous successful report
        # looking like the current result.
        if any(suite["status"] == "FAIL" for suite in report["suites"]):
            report.update(status="FAIL", reason="run_interrupted_after_failure")
        else:
            report.update(reason="run_interrupted")
        return report
    verdicts = {suite["status"] for suite in report["suites"]}
    if "FAIL" in verdicts:
        report.update(status="FAIL", reason="suite_failed")
    elif verdicts == {"PASS"}:
        report.update(status="PASS", reason="all_required_suites_passed")
    else:
        report.update(reason="required_suite_incomplete")
    return report
