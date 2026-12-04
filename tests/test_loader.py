import os
import tempfile
import unittest

from state_machine_trainer.loader import LoadError, load_machine, parse_machine
from state_machine_trainer.script import parse_script
from tests.helpers import path, run_cli


class LoaderTests(unittest.TestCase):
    def test_sample_loads(self):
        m = load_machine(path("samples", "crossing.json"))
        self.assertEqual(len(m.states), 6)
        self.assertEqual(len(m.transitions), 14)
        self.assertEqual(m.variables, {"ped_waiting": False})

    def test_default_transition_ids(self):
        m = parse_machine({"name": "x", "initial": "A", "states": [{"name": "A"}],
                           "transitions": [{"from": "A", "event": "E"}, {"id": "Z", "from": "A", "event": "F"},
                                           {"from": "A", "event": "G"}]})
        self.assertEqual([t.id for t in m.transitions], ["T1", "Z", "T3"])

    def test_missing_key(self):
        with self.assertRaises(LoadError):
            parse_machine({"name": "x", "initial": "A"})  # no states
        with self.assertRaises(LoadError):
            parse_machine({"name": "x", "states": [{"name": "A"}], "transitions": [{"event": "E"}]})

    def test_bad_json_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.json")
            with open(p, "w") as fh:
                fh.write("{not json")
            code, _, err = run_cli("check", p)
        self.assertEqual(code, 2)
        self.assertIn("bad JSON", err)

    def test_script_parse_with_comments(self):
        cmds, bad = parse_script("# top\n\nevent GO  # trailing\ntick 10\nset v true\nexpect A\n")
        self.assertEqual([(c.line, c.op) for c in cmds], [(3, "event"), (4, "tick"), (5, "set"), (6, "expect")])
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
