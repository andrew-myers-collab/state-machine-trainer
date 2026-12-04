"""Deterministic simulator with a virtual millisecond clock. No wall-clock time, no randomness."""
from typing import Dict, List

from .model import Machine, Transition, parse_action, parse_guard

FIRE_CAP = 10000


class FireCapError(Exception):
    """One tick fired more than FIRE_CAP transitions."""


def pct(num: int, den: int) -> str:
    return "%.1f" % (100.0 * num / den) if den else "100.0"


class Simulator:
    def __init__(self, machine: Machine):
        self.m = machine
        self.vars: Dict[str, bool] = dict(machine.variables)
        self.t = 0
        self.state = machine.initial
        self.entered_at = 0
        self.trace: List[dict] = []
        self.actions_run: List[str] = []  # plain actions in the order they ran
        self.visited = {self.state}
        self.fired = set()
        self._by_state: Dict[str, List[Transition]] = {}
        for tr in machine.transitions:
            self._by_state.setdefault(tr.src, []).append(tr)
        self._run_actions(self._state_actions(self.state, "entry"))
        self.trace.append({"t": 0, "kind": "initial", "from": None, "to": self.state,
                           "id": None, "why": "(initial)"})

    # -- helpers
    def _state_actions(self, name: str, which: str) -> List[str]:
        st = self.m.get_state(name)
        return list(getattr(st, which)) if st else []

    def _run_actions(self, actions: List[str]) -> None:
        for a in actions:
            kind, name = parse_action(a)
            if kind == "set":
                self.vars[name] = True
            elif kind == "clear":
                self.vars[name] = False
            else:
                self.actions_run.append(name)

    def _guard_ok(self, tr: Transition) -> bool:
        g = parse_guard(tr.guard)
        if g is None:
            return True
        neg, var = g
        return self.vars.get(var, False) != neg

    def _fire(self, tr: Transition, why: str) -> None:
        self.fired.add(tr.id)
        before = len(self.actions_run)
        if tr.to is None:
            self._run_actions(tr.actions)
            kind = "internal"
        else:
            self._run_actions(self._state_actions(self.state, "exit"))
            self._run_actions(tr.actions)
            src = self.state
            self.state = tr.to
            self.entered_at = self.t
            self.visited.add(self.state)
            self._run_actions(self._state_actions(self.state, "entry"))
            kind = "fire"
            self.trace.append({"t": self.t, "kind": kind, "from": src, "to": tr.to,
                               "id": tr.id, "why": why, "actions": self.actions_run[before:]})
            return
        self.trace.append({"t": self.t, "kind": kind, "from": self.state, "to": self.state,
                           "id": tr.id, "why": why, "actions": self.actions_run[before:]})

    # -- commands
    def set_var(self, name: str, value: bool) -> None:
        self.vars[name] = value

    def event(self, name: str) -> bool:
        """Dispatch one event. Return False when it was ignored."""
        for tr in self._by_state.get(self.state, []):
            if tr.event == name and self._guard_ok(tr):
                self._fire(tr, name)
                return True
        self.trace.append({"t": self.t, "kind": "ignored", "from": self.state, "to": None,
                           "id": None, "why": name})
        return False

    def tick(self, ms: int) -> None:
        target = self.t + ms
        fires = 0
        while True:
            due = None
            for idx, tr in enumerate(self._by_state.get(self.state, [])):
                if tr.after_ms is None or not self._guard_ok(tr):
                    continue
                key = (self.entered_at + tr.after_ms, idx)
                if due is None or key < due[0]:
                    due = (key, tr)
            if due is None or due[0][0] > target:
                break
            fires += 1
            if fires > FIRE_CAP:
                self.t = target
                raise FireCapError("more than %d transitions fired in one tick" % FIRE_CAP)
            self.t = due[0][0]
            self._fire(due[1], "after %d ms" % due[1].after_ms)
        self.t = target

    # -- coverage
    def coverage(self) -> dict:
        names = set(self.m.state_names())
        ids = [t.id for t in self.m.transitions]
        all_ids = set(ids)
        return {
            "states_visited": len(self.visited & names), "states_total": len(names),
            "states_pct": pct(len(self.visited & names), len(names)),
            "transitions_fired": len(self.fired & all_ids), "transitions_total": len(all_ids),
            "transitions_pct": pct(len(self.fired & all_ids), len(all_ids)),
            "never_visited": [s.name for s in self.m.states if s.name not in self.visited],
            "never_fired": [i for i in ids if i not in self.fired],
        }
