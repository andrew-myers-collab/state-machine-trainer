import unittest

from state_machine_trainer.checks import check_machine, has_error
from tests.helpers import ids, mk, tr


class CheckTests(unittest.TestCase):
    def test_smt001_missing_and_unknown_initial(self):
        self.assertIn("SMT001", ids(check_machine(mk(initial="NOPE"))))
        m = mk()
        m.initial = None
        self.assertIn("SMT001", ids(check_machine(m)))

    def test_smt002_unknown_from_and_to(self):
        m = mk(transitions=[tr("X", "B", event="E"), tr("A", "GHOST", event="E")])
        self.assertEqual(ids(check_machine(m)).count("SMT002"), 2)

    def test_smt003_undeclared_event(self):
        self.assertIn("SMT003", ids(check_machine(mk(transitions=[tr("A", "B", event="NOPE")]))))

    def test_smt004_undeclared_variable(self):
        m = mk(transitions=[tr("A", "B", event="E", guard="nope"),
                            tr("A", "B", event="E", guard="v", actions=["set:zzz"])])
        self.assertEqual(ids(check_machine(m)).count("SMT004"), 2)

    def test_smt005_duplicates(self):
        m = mk(states=("A", "A"), events=("E", "E"),
               transitions=[tr("A", "A", event="E", tid="T1"), tr("A", "A", event="E", tid="T1", guard="v")])
        m.var_dups = ["v"]
        self.assertGreaterEqual(ids(check_machine(m)).count("SMT005"), 4)

    def test_smt006_same_trigger_same_guard(self):
        m = mk(transitions=[tr("A", "B", event="E"), tr("A", "B", event="E")])
        self.assertIn("SMT006", ids(check_machine(m)))
        m = mk(transitions=[tr("A", "B", after=5), tr("A", "B", after=5)])
        self.assertIn("SMT006", ids(check_machine(m)))

    def test_smt007_overlapping_guards(self):
        m = mk(transitions=[tr("A", "B", event="E", guard="v"), tr("A", "B", event="E")])
        got = ids(check_machine(m))
        self.assertIn("SMT007", got)
        self.assertNotIn("SMT006", got)

    def test_smt007_silent_for_x_and_not_x(self):
        m = mk(transitions=[tr("A", "B", event="E", guard="v"), tr("A", "B", event="E", guard="!v")])
        got = ids(check_machine(m))
        self.assertNotIn("SMT007", got)
        self.assertNotIn("SMT006", got)

    def test_smt010_unreachable(self):
        m = mk(states=("A", "B", "C"), transitions=[tr("A", "B", event="E"), tr("C", "A", event="E")])
        msgs = [f for f in check_machine(m) if f.id == "SMT010"]
        self.assertEqual(len(msgs), 1)
        self.assertIn("state C", msgs[0].message)

    def test_smt011_dead_end(self):
        m = mk(transitions=[tr("A", "B", event="E")])
        f = [x for x in check_machine(m) if x.id == "SMT011"]
        self.assertEqual([x.message.split()[1] for x in f], ["B:"])
        m = mk(transitions=[tr("A", "B", event="E")], finals=("B",))
        self.assertNotIn("SMT011", ids(check_machine(m)))

    def test_smt013_unused_event_and_variable(self):
        m = mk(events=("E", "UNUSED"), variables={"v": False, "w": True},
               transitions=[tr("A", "B", event="E", guard="v")])
        msgs = [f.message for f in check_machine(m) if f.id == "SMT013"]
        self.assertEqual(len(msgs), 2)
        self.assertTrue(any("UNUSED" in x for x in msgs) and any("variable w" in x for x in msgs))

    def test_smt015_trigger_rules(self):
        m = mk(transitions=[tr("A", "B"), tr("A", "B", event="E", after=5), tr("A", "B", after=0),
                            tr("A", "B", after="x")])
        self.assertEqual(ids(check_machine(m)).count("SMT015"), 4)

    def test_smt016_bad_names(self):
        m = mk(states=("A", "2FAST", "switch"), transitions=[tr("A", "2FAST", event="E")])
        self.assertEqual(ids(check_machine(m)).count("SMT016"), 2)
        self.assertTrue(has_error(check_machine(m)))


if __name__ == "__main__":
    unittest.main()
