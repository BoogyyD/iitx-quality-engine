import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from quality_engine.quick import load_config, quick_report


def suite(name="unit", **overrides):
    return {"id":name,"format":"unittest","argv":["{python}","-m","unittest","discover"],
            "minimum_tests":1,"timeout_seconds":5,**overrides}


class QuickTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root/"quality-engine.json"

    def write(self, suites, version=1):
        self.config.write_text(json.dumps({"schema_version":version,"suites":suites}), encoding="utf-8")

    def _write_test(self, source):
        (self.root/"test_project.py").write_text(source, encoding="utf-8")

    def run_cli(self, *args):
        return subprocess.run([sys.executable,"-m","quality_engine","quick",
                               "--config",str(self.config),*args],capture_output=True, timeout=15)

    def test_real_external_project_pass(self):
        self._write_test("import unittest\nclass A(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n")
        self.write([suite()])
        proc = self.run_cli()
        self.assertEqual(proc.returncode,0,proc.stdout)
        report = json.loads((self.root/"results"/"quick.json").read_text())
        self.assertEqual(report["status"],"PASS")
        self.assertEqual(report["suites"][0]["counts"]["passed"],1)
        self.assertNotIn(str(self.root),json.dumps(report))
        self.assertNotIn("argv",json.dumps(report))

    def test_real_failure(self):
        self._write_test("import unittest\nclass A(unittest.TestCase):\n def test_bad(self): self.fail('SECRET_FIXTURE')\n")
        self.write([suite()])
        proc = self.run_cli()
        self.assertEqual(proc.returncode,1)
        report = (self.root/"results"/"quick.json").read_text()
        self.assertNotIn("SECRET_FIXTURE",report + proc.stdout.decode()+proc.stderr.decode())
        self.assertEqual(json.loads(report)["status"],"FAIL")

    def test_real_skip_incomplete(self):
        self._write_test("import unittest\nclass A(unittest.TestCase):\n @unittest.skip('skip')\n def test_ok(self): pass\n")
        self.write([suite()])
        report = quick_report(self.config)
        self.assertEqual(report["status"],"INCOMPLETE")
        self.assertEqual(report["suites"][0]["reason"],"nonpassing_tests")

    def test_below_minimum(self):
        self._write_test("import unittest\nclass A(unittest.TestCase):\n def test_ok(self): pass\n")
        self.write([suite(minimum_tests=2)])
        self.assertEqual(quick_report(self.config)["suites"][0]["reason"],"below_minimum")

    def test_real_timeout(self):
        self._write_test("import time, unittest\nclass A(unittest.TestCase):\n def test_wait(self): time.sleep(10)\n")
        self.write([suite(timeout_seconds=1)])
        report = quick_report(self.config)
        self.assertEqual(report["status"],"INCOMPLETE")
        self.assertEqual(report["suites"][0]["reason"],"timeout")

    def test_missing_executable(self):
        self.write([suite()])
        with patch("quality_engine.quick.subprocess.Popen", side_effect=FileNotFoundError):
            report=quick_report(self.config)
        self.assertEqual(report["suites"][0]["reason"],"executable_not_found")

    def test_invalid_utf8_capture(self):
        self._write_test("import os, unittest\nclass A(unittest.TestCase):\n def test_ok(self): os.write(1,b'\\xff')\n")
        self.write([suite()])
        self.assertEqual(quick_report(self.config)["suites"][0]["reason"],"invalid_utf8_output")

    def test_actual_output_cap(self):
        self._write_test("import os, unittest\nclass A(unittest.TestCase):\n def test_ok(self): os.write(1,b'x'*10000)\n")
        self.write([suite()])
        with patch("quality_engine.quick.MAX_BYTES", 1000):
            report=quick_report(self.config)
        self.assertEqual(report["status"],"INCOMPLETE")
        self.assertIn(report["suites"][0]["reason"],("output_limit_exceeded","output_capture_error"))

    def test_duplicate_suite_rejected_before_launch(self):
        self.write([suite(),suite()])
        with patch("quality_engine.quick.subprocess.Popen") as popen:
            report=quick_report(self.config)
        popen.assert_not_called()
        self.assertEqual(report["status"],"INCOMPLETE")

    def test_bad_schema_empty_or_wrong_types(self):
        for suites,version in [([],1),([suite()],2),([suite()],True),([suite(minimum_tests=True)],1),
                               ([suite(timeout_seconds=0)],1),([suite(timeout_seconds=601)],1)]:
            with self.subTest(suites=suites,version=version):
                self.write(suites,version)
                self.assertEqual(quick_report(self.config)["reason"],"invalid_or_unavailable_config")

    def test_cwd_outside_or_missing_rejected(self):
        for cwd in ("..","missing",str(self.root)):
            self.write([suite(cwd=cwd)])
            with self.assertRaises(ValueError): load_config(self.config)

    def test_argv_is_explicit_string_array_and_no_arbitrary_wrappers(self):
        for argv in ("python -m unittest",["bash","-c","echo"],["{python}","-m","pip","install","x"],
                     ["{python}","-m","unittest",3]):
            self.write([suite(argv=argv)])
            with self.assertRaises(ValueError): load_config(self.config)

    def test_duplicate_json_key_rejected(self):
        self.config.write_text('{"schema_version":1,"schema_version":1,"suites":[]}')
        self.assertEqual(quick_report(self.config)["status"],"INCOMPLETE")

    def test_fail_has_precedence_over_incomplete(self):
        self.write([suite("a"),suite("b")])
        with patch("quality_engine.quick._run",side_effect=[{"status":"INCOMPLETE"},{"status":"FAIL"}]):
            self.assertEqual(quick_report(self.config)["status"],"FAIL")

    def test_malformed_config_replaces_stale_report(self):
        output=self.root/"results"/"quick.json"
        output.parent.mkdir()
        output.write_text('{"status":"PASS"}')
        self.config.write_text("invalid json")
        self.assertEqual(self.run_cli().returncode,2)
        report=json.loads(output.read_text())
        self.assertEqual(report["status"],"INCOMPLETE")
        self.assertEqual(report["suites"],[])

    def test_output_may_not_overwrite_config(self):
        self.write([suite()])
        before=self.config.read_text()
        self.assertEqual(self.run_cli("--output",str(self.config)).returncode,2)
        self.assertEqual(self.config.read_text(),before)


if __name__=="__main__":
    unittest.main()
