"""Parse and run event scripts."""
import re
from dataclasses import dataclass
from typing import List, Tuple

from .checks import Finding
from .model import Machine
from .simulator import FireCapError, Simulator


@dataclass
class Command:
    line: int
    op: str
    args: Tuple[str, ...]


def parse_script(text: str) -> Tuple[List[Command], List[Tuple[int, Finding]]]:
    """Return the commands and the SIM004 findings (with their line numbers)."""
    cmds, bad = [], []
    for no, raw in enumerate(text.splitlines(), 1):
        body = raw.split("#", 1)[0].strip()
        if not body:
            continue
        p = body.split()
        ok = (
            (p[0] in ("event", "expect") and len(p) == 2)
            or (p[0] == "tick" and len(p) == 2 and re.fullmatch(r"[0-9]+", p[1]) is not None)
            or (p[0] == "set" and len(p) == 3 and p[2] in ("true", "false"))
        )
        if ok:
            cmds.append(Command(no, p[0], tuple(p[1:])))
        else:
            bad.append((no, Finding("SIM004", "error", "line %d: bad line: %s" % (no, body))))
    return cmds, bad


def validate_script(m: Machine, cmds: List[Command]) -> Tuple[List[Command], List[Tuple[int, Finding]]]:
    """Return the runnable commands and the SIM003 findings."""
    good, bad = [], []
    states, events, variables = set(m.state_names()), set(m.events), set(m.variables)
    for c in cmds:
        kind, pool = {"event": ("event", events), "expect": ("state", states),
                      "set": ("variable", variables)}.get(c.op, (None, None))
        if kind and c.args[0] not in pool:
            bad.append((c.line, Finding("SIM003", "error",
                                        "line %d: unknown %s %s" % (c.line, kind, c.args[0]))))
        else:
            good.append(c)
    return good, bad


def run_script(m: Machine, cmds: List[Command], strict_events: bool = False) -> dict:
    """Run valid commands. Return trace, findings, expect counts, coverage."""
    sim = Simulator(m)
    findings: List[Finding] = []
    passed = total = 0
    for c in cmds:
        if c.op == "event":
            if not sim.event(c.args[0]):
                findings.append(Finding("SIM002", "error" if strict_events else "info",
                                        "line %d: event %s ignored in state %s"
                                        % (c.line, c.args[0], sim.state)))
        elif c.op == "tick":
            try:
                sim.tick(int(c.args[0]))
            except FireCapError as exc:
                findings.append(Finding("SIM005", "error", "line %d: %s" % (c.line, exc)))
        elif c.op == "set":
            sim.set_var(c.args[0], c.args[1] == "true")
        else:
            total += 1
            if sim.state == c.args[0]:
                passed += 1
            else:
                findings.append(Finding("SIM001", "error", "line %d: expect %s, actual %s"
                                        % (c.line, c.args[0], sim.state)))
    return {"trace": sim.trace, "findings": findings, "passed": passed, "total": total,
            "coverage": sim.coverage(), "end_state": sim.state, "end_time": sim.t}


def trace_line(e: dict) -> str:
    head = "t=%6d  " % e["t"]
    if e["kind"] == "initial":
        return "%s%s  (initial)" % (head, e["to"])
    if e["kind"] == "ignored":
        return "%s%s  (ignored)  %s" % (head, e["from"], e["why"])
    left = "%s -> %s" % (e["from"], e["to"]) if e["kind"] == "fire" else "%s (internal)" % e["from"]
    return "%s%-18s  %s  %s" % (head, left, e["id"], e["why"])
