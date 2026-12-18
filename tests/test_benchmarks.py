"""Offline tests for benchmark v2 (8 statutory traps)."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import importlib.util

from nb_law_routes import benchmark

ROOT = Path(__file__).resolve().parent.parent


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = benchmark.run_benchmark()

    def test_eight_traps_all_system_cases_pass(self):
        traps = self.report["traps"]
        self.assertEqual(len(traps), 8)
        s = self.report["summary"]
        self.assertEqual(s["system_passed"], s["cases"])
        self.assertGreaterEqual(s["cases"], 24)

    def test_naive_baseline_fails_every_trap_somewhere(self):
        for trap in self.report["traps"]:
            self.assertLess(trap["naive_passed"], trap["total"], trap["name"])

    def test_cases_record_expected_and_both_answers(self):
        for trap in self.report["traps"]:
            for case in trap["cases"]:
                for key in ("expected", "system", "naive", "system_pass", "naive_pass"):
                    self.assertIn(key, case)

    def test_markdown_names_title_and_disclaimer(self):
        md = benchmark.render_markdown(self.report)
        self.assertIn("Law-in-Force vs. Legal Fiction", md)
        self.assertNotIn("IRIS", md)
        self.assertNotIn("OPUS", md)

    def test_wrapper_script_json_output(self):
        spec = importlib.util.spec_from_file_location("eval_routes", ROOT / "benchmarks" / "eval_routes.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        buf = StringIO()
        with redirect_stdout(buf):
            rc = mod.main(["--format", "json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["summary"]["system_passed"], parsed["summary"]["cases"])


if __name__ == "__main__":
    unittest.main()
