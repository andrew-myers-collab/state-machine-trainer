import json
import os
import tempfile
import unittest

from tests.helpers import path, read_text, run_cli

CROSSING = path("samples", "crossing.json")
SCRIPT = path("samples", "crossing.script")
BAD = path("samples", "defects", "bad_machine.json")


class CliTests(unittest.TestCase):
    def test_exit_0_on_crossing(self):
        code, out, _ = run_cli("check", CROSSING)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "errors 0  warnings 0  info 0")
        code, out, _ = run_cli("simulate", CROSSING, SCRIPT)
        self.assertEqual(code, 0)
        for text in ("t=     0  RED  (initial)", "t= 21000  FAULT_FLASH -> RED  T13  RESET",
                     "expect: 8/8 pass", "states 5/6 83.3%", "transitions 8/14 57.1%"):
            self.assertIn(text, out)
        self.assertEqual(out.count("\nt="), 9)

    def test_exit_1_on_defects_lists_all_ids(self):
        code, out, _ = run_cli("check", BAD)
        self.assertEqual(code, 1)
        for fid in ("SMT002", "SMT006", "SMT010", "SMT011", "SMT013", "SMT015", "SMT016"):
            self.assertIn(fid, out)

    def test_bad_script_lists_sim_ids(self):
        code, out, _ = run_cli("simulate", CROSSING, path("samples", "defects", "bad.script"))
        self.assertEqual(code, 1)
        for fid in ("SIM001", "SIM003", "SIM004"):
            self.assertIn(fid, out)

    def test_min_coverage_exits_1(self):
        code, out, _ = run_cli("simulate", CROSSING, SCRIPT, "--min-coverage", "90")
        self.assertEqual(code, 1)
        self.assertIn("coverage below 90.0%", out)
        self.assertEqual(run_cli("simulate", CROSSING, SCRIPT, "--min-coverage", "50")[0], 0)

    def test_json_trace_parses(self):
        code, out, _ = run_cli("simulate", CROSSING, SCRIPT, "--format", "json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data["trace"]), 9)
        self.assertEqual(data["coverage"]["transitions_pct"], "57.1")
        self.assertTrue(data["ok"])
        self.assertEqual(json.loads(run_cli("check", BAD, "--format", "json")[1])["errors"], 4)

    def test_mermaid_and_arduino_commands(self):
        code, out, _ = run_cli("mermaid", CROSSING)
        self.assertEqual((code, out), (0, read_text("samples", "expected", "crossing.mmd")))
        code, out, _ = run_cli("arduino", CROSSING)
        self.assertEqual((code, out), (0, read_text("samples", "expected", "crossing.ino")))

    def test_generators_refuse_on_error(self):
        for cmd in ("mermaid", "arduino"):
            code, out, err = run_cli(cmd, BAD)
            self.assertEqual((code, out), (1, ""))
            self.assertIn("SMT002", err)

    def test_out_file_is_lf(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "sub", "x.mmd")
            self.assertEqual(run_cli("mermaid", CROSSING, "--out", target)[0], 0)
            with open(target, "rb") as fh:
                self.assertNotIn(b"\r", fh.read())

    def test_strict_and_usage_errors(self):
        # the crossing sample is clean, so --strict still passes; the bad machine has warnings and errors
        self.assertEqual(run_cli("check", CROSSING, "--strict")[0], 0)
        self.assertEqual(run_cli("check", path("samples", "nope.json"))[0], 2)
        self.assertEqual(run_cli("frobnicate")[0], 2)


if __name__ == "__main__":
    unittest.main()
