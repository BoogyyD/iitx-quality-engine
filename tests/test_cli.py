import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from quality_engine.cli import check_summary, compare, MAX_BYTES


def u(total=3, summary="OK"):
    return f"Ran {total} tests in 0.001s\n\n{summary}\n"


def tap(t=3,p=3,f=0,c=0,s=0,d=0):
    return f"# tests {t}\n# pass {p}\n# fail {f}\n# cancelled {c}\n# skipped {s}\n# todo {d}\n"


class QualityChecks(unittest.TestCase):
    def verify(self, log, expected, kind="unittest", code=0, minimum=3):
        report=check_summary(log,kind,code,minimum)
        self.assertEqual(report["status"],expected)
        return report

    def test_unittest_pass(self):
        self.verify(u(),"PASS")
    def test_unittest_below_minimum(self):
        self.verify(u(2),"INCOMPLETE")
    def test_unittest_skip(self):
        self.verify(u(summary="OK (skipped=1)"),"INCOMPLETE")
    def test_unittest_expected_failure(self):
        self.verify(u(summary="OK (expected failures=1)"),"INCOMPLETE")
    def test_unittest_failed(self):
        self.verify(u(summary="FAILED (failures=1)"),"FAIL",code=1)
    def test_unittest_failed_with_zero_exit(self):
        self.verify(u(summary="FAILED (errors=1)"),"FAIL")
    def test_unittest_missing(self):
        self.verify("OK\n","INCOMPLETE")
    def test_unittest_duplicate(self):
        self.verify(u()+u(),"INCOMPLETE")
    def test_unittest_impossible_count(self):
        self.verify(u(summary="OK (skipped=5)"),"INCOMPLETE")
    def test_unittest_unknown_count(self):
        self.verify(u(summary="OK (mystery=1)"),"INCOMPLETE")
    def test_nonzero_even_missing(self):
        self.verify("","FAIL",code=7)
    def test_node_pass(self):
        self.verify(tap(),"PASS","node-tap")
    def test_node_fail(self):
        self.verify(tap(p=2,f=1),"FAIL","node-tap")
    def test_node_cancelled(self):
        self.verify(tap(p=2,c=1),"INCOMPLETE","node-tap")
    def test_node_skip(self):
        self.verify(tap(p=2,s=1),"INCOMPLETE","node-tap")
    def test_node_todo(self):
        self.verify(tap(p=2,d=1),"INCOMPLETE","node-tap")
    def test_node_missing(self):
        self.verify("# tests 3\n# pass 3\n","INCOMPLETE","node-tap")
    def test_node_inconsistent_count(self):
        self.verify(tap(p=4),"INCOMPLETE","node-tap")
    def test_node_duplicate(self):
        self.verify(tap()+tap(),"INCOMPLETE","node-tap")
    def test_compare_regression(self):
        a,b=self.verify(u(4),"PASS"),self.verify(u(3),"PASS")
        self.assertEqual(compare(a,b)["status"],"FAIL")
    def test_compare_improvement(self):
        a,b=self.verify(u(),"PASS"),self.verify(u(4),"PASS")
        self.assertEqual(compare(a,b)["status"],"PASS")
    def test_compare_failed(self):
        a,b=self.verify(u(),"PASS"),self.verify(u(),"FAIL",code=1)
        self.assertEqual(compare(a,b)["status"],"FAIL")
    def test_compare_incomplete(self):
        a,b=self.verify(u(),"PASS"),self.verify(u(2),"INCOMPLETE")
        self.assertEqual(compare(a,b)["status"],"INCOMPLETE")
    def test_compare_inconsistent_report(self):
        a=self.verify(u(),"PASS")
        b={**a,"status":"FAIL"}
        with self.assertRaises(ValueError): compare(a,b)
    def test_compare_format_mismatch(self):
        a,b=self.verify(u(),"PASS"),self.verify(tap(),"PASS","node-tap")
        with self.assertRaises(ValueError): compare(a,b)
    def test_minimum_zero(self):
        with self.assertRaises(ValueError): check_summary(u(),"unittest",0,0)
    def test_cli_report_privacy(self):
        with tempfile.TemporaryDirectory() as d:
            src,out=Path(d)/"log",Path(d)/"report.json"
            src.write_text("arbitrary private test output\n"+u(),encoding="utf-8")
            cmd=[sys.executable,"-m","quality_engine","check","--format","unittest","--log",str(src),"--exit-code","0","--minimum-tests","3","--output",str(out)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            report=out.read_text()
            self.assertNotIn("arbitrary private test output",report)
            self.assertNotIn(str(src),report)
            self.assertEqual(json.loads(report)["counts"]["total"],3)
    def test_cli_oversized_input(self):
        with tempfile.TemporaryDirectory() as d:
            src,out=Path(d)/"log",Path(d)/"report.json"
            src.write_bytes(b"x"*(MAX_BYTES+1))
            cmd=[sys.executable,"-m","quality_engine","check","--format","unittest","--log",str(src),"--exit-code","0","--minimum-tests","3","--output",str(out)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertFalse(out.exists())


if __name__=="__main__":
    unittest.main()
