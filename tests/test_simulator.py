import unittest

from state_machine_trainer.loader import load_machine
from state_machine_trainer.script import parse_script, run_script, validate_script
from state_machine_trainer.simulator import FireCapError, Simulator
from tests.helpers import mk, path, read_text, tr


def states_with_actions(**kw):
    return [{"name": "A", "entry": kw.get("a_entry", []), "exit": kw.get("a_exit", [])},
            {"name": "B", "entry": kw.get("b_entry", []), "exit": []}]


class SimulatorTests(unittest.TestCase):
    def test_initial_entry(self):
        sim = Simulator(mk(states_raw=states_with_actions(a_entry=["set:v", "boot"])))
        self.assertEqual(sim.state, "A")
        self.assertTrue(sim.vars["v"])
        self.assertEqual(sim.actions_run, ["boot"])
        self.assertEqual(sim.trace[0]["kind"], "initial")

    def test_event_fire_order_first_match_wins(self):
        m = mk(states=("A", "B", "C"), transitions=[tr("A", "B", event="E", tid="X1"),
                                                    tr("A", "C", event="E", tid="X2")])
        sim = Simulator(m)
        sim.event("E")
        self.assertEqual(sim.state, "B")

    def test_ignored_event(self):
        sim = Simulator(mk(transitions=[tr("A", "B", event="E")]))
        self.assertFalse(sim.event("OTHER"))
        self.assertEqual(sim.trace[-1]["kind"], "ignored")

    def test_internal_keeps_timer(self):
        m = mk(transitions=[tr("A", "B", after=100), tr("A", event="E", actions=["set:v"])])
        sim = Simulator(m)
        sim.tick(60)
        sim.event("E")
        sim.tick(40)
        self.assertEqual(sim.state, "B")  # the timer was not reset at t=60
        self.assertEqual(sim.t, 100)

    def test_self_transition_resets_timer(self):
        m = mk(transitions=[tr("A", "B", after=100), tr("A", "A", event="E")])
        sim = Simulator(m)
        sim.tick(60)
        sim.event("E")
        sim.tick(60)
        self.assertEqual(sim.state, "A")
        sim.tick(40)
        self.assertEqual(sim.state, "B")
        self.assertEqual(sim.t, 160)

    def test_guard_picks_t2_over_t1(self):
        m = mk(transitions=[tr("A", "B", after=10, guard="!v", tid="T1"),
                            tr("A", "C" if False else "B", after=10, guard="v", tid="T2")])
        sim = Simulator(m)
        sim.set_var("v", True)
        sim.tick(10)
        self.assertEqual([e["id"] for e in sim.trace if e["id"]], ["T2"])

    def test_two_chained_timeouts_in_one_tick(self):
        m = mk(states=("A", "B", "C"), transitions=[tr("A", "B", after=10), tr("B", "C", after=20)])
        sim = Simulator(m)
        sim.tick(100)
        self.assertEqual(sim.state, "C")
        self.assertEqual([(e["t"], e["id"]) for e in sim.trace if e["id"]], [(10, "T1"), (30, "T2")])
        self.assertEqual(sim.t, 100)

    def test_deadline_tie_by_file_order(self):
        m = mk(states=("A", "B", "C"), transitions=[tr("A", "C", after=10, tid="X2"),
                                                    tr("A", "B", after=10, tid="X1")])
        sim = Simulator(m)
        sim.tick(10)
        self.assertEqual(sim.state, "C")

    def test_exit_then_action_then_entry_order(self):
        m = mk(states_raw=states_with_actions(a_exit=["x_exit"], b_entry=["x_entry"]),
               transitions=[tr("A", "B", event="E", actions=["x_action"])])
        sim = Simulator(m)
        sim.event("E")
        self.assertEqual(sim.actions_run, ["x_exit", "x_action", "x_entry"])

    def test_set_changes_due_timeout(self):
        m = mk(transitions=[tr("A", "B", after=50, guard="v")])
        sim = Simulator(m)
        sim.tick(100)
        self.assertEqual(sim.state, "A")  # guard false, never due
        sim.set_var("v", True)
        sim.tick(0)
        self.assertEqual(sim.state, "B")
        self.assertEqual(sim.t, 100)

    def test_full_reference_trace_and_times(self):
        m = load_machine(path("samples", "crossing.json"))
        cmds, bad = parse_script(read_text("samples", "crossing.script"))
        cmds, bad3 = validate_script(m, cmds)
        self.assertEqual(bad + bad3, [])
        res = run_script(m, cmds)
        fires = [(e["t"], e["id"]) for e in res["trace"] if e["id"]]
        self.assertEqual(fires, [(4000, "T1"), (5000, "T6"), (9000, "T5"), (11000, "T8"),
                                 (15000, "T2"), (21000, "T11"), (21000, "T4"), (21000, "T13")])
        self.assertEqual((res["end_state"], res["end_time"]), ("RED", 21000))
        self.assertEqual((res["passed"], res["total"]), (8, 8))
        self.assertEqual(res["findings"], [])

    def test_coverage_percentages(self):
        m = load_machine(path("samples", "crossing.json"))
        cmds, _ = parse_script(read_text("samples", "crossing.script"))
        cov = run_script(m, cmds)["coverage"]
        self.assertEqual((cov["states_visited"], cov["states_total"], cov["states_pct"]), (5, 6, "83.3"))
        self.assertEqual((cov["transitions_fired"], cov["transitions_total"], cov["transitions_pct"]),
                         (8, 14, "57.1"))
        self.assertEqual(cov["never_visited"], ["OFF"])

    def test_fire_cap(self):
        m = mk(transitions=[tr("A", after=1)])  # internal timeout never resets, so it refires forever
        sim = Simulator(m)
        with self.assertRaises(FireCapError):
            sim.tick(5)
        cmds, _ = parse_script("tick 5\n")
        res = run_script(m, cmds)
        self.assertEqual([f.id for f in res["findings"]], ["SIM005"])


if __name__ == "__main__":
    unittest.main()
