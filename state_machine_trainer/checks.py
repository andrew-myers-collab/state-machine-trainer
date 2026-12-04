"""Static checks (SMT rules). The reachability graph ignores guards."""
import re
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .model import Machine, parse_action, parse_guard, reachable_states, valid_after

NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
RESERVED = {
    "auto", "break", "case", "char", "const", "continue", "default", "do", "double",
    "else", "enum", "extern", "float", "for", "goto", "if", "inline", "int", "long",
    "register", "restrict", "return", "short", "signed", "sizeof", "static", "struct",
    "switch", "typedef", "union", "unsigned", "void", "volatile", "while", "_Bool",
    "_Complex", "_Imaginary", "bool", "true", "false", "setup", "loop", "millis", "Serial",
}


@dataclass
class Finding:
    id: str
    severity: str  # error | warning | info
    message: str

    def line(self) -> str:
        return "%s %-7s  %s" % (self.id, self.severity, self.message)


def count(findings: List[Finding]) -> Dict[str, int]:
    out = {"errors": 0, "warnings": 0, "info": 0}
    for f in findings:
        key = {"error": "errors", "warning": "warnings", "info": "info"}[f.severity]
        out[key] += 1
    return out


def summary_line(findings: List[Finding]) -> str:
    c = count(findings)
    return "errors %d  warnings %d  info %d" % (c["errors"], c["warnings"], c["info"])


def _trigger(tr):
    """Return a hashable trigger, or None when the trigger is invalid."""
    has_event = tr.event is not None
    has_after = tr.after_ms is not None
    if has_event == has_after:
        return None
    if has_event:
        return ("event", tr.event)
    return ("after", tr.after_ms) if valid_after(tr.after_ms) else None


def _dups(items) -> List[str]:
    seen, out = set(), []
    for x in items:
        if x in seen and x not in out:
            out.append(x)
        seen.add(x)
    return out


def check_machine(m: Machine) -> List[Finding]:
    f: List[Finding] = []
    names = set(m.state_names())
    events = set(m.events)
    var_names = set(m.variables)

    def add(fid, sev, msg):
        f.append(Finding(fid, sev, msg))

    # SMT001
    if m.initial is None:
        add("SMT001", "error", "initial state is missing")
    elif m.initial not in names:
        add("SMT001", "error", "initial state %s is not a state" % m.initial)

    # SMT005
    for n in _dups(m.state_names()):
        add("SMT005", "error", "duplicate state %s" % n)
    for n in _dups(m.events):
        add("SMT005", "error", "duplicate event %s" % n)
    for n in sorted(set(m.var_dups)):
        add("SMT005", "error", "duplicate variable %s" % n)
    for n in _dups([t.id for t in m.transitions]):
        add("SMT005", "error", "duplicate transition id %s" % n)

    # SMT002, SMT003, SMT004, SMT015 per transition
    for t in m.transitions:
        if t.src not in names:
            add("SMT002", "error", "transition %s: from %s is not a state" % (t.id, t.src))
        if t.to is not None and t.to not in names:
            add("SMT002", "error", "transition %s: to %s is not a state" % (t.id, t.to))
        if t.event is not None and t.event not in events:
            add("SMT003", "error", "transition %s: event %s is not declared" % (t.id, t.event))
        g = parse_guard(t.guard)
        if g and g[1] not in var_names:
            add("SMT004", "error", "transition %s: guard variable %s is not declared" % (t.id, g[1]))
        for a in t.actions:
            kind, var = parse_action(a)
            if kind != "stub" and var not in var_names:
                add("SMT004", "error", "transition %s: action %s names an undeclared variable" % (t.id, a))
        if (t.event is not None) == (t.after_ms is not None):
            add("SMT015", "error", "transition %s: needs exactly one of event and after_ms" % t.id)
        elif t.after_ms is not None and not valid_after(t.after_ms):
            add("SMT015", "error", "transition %s: after_ms must be an integer above 0" % t.id)
    for s in m.states:
        for a in s.entry + s.exit:
            kind, var = parse_action(a)
            if kind != "stub" and var not in var_names:
                add("SMT004", "error", "state %s: action %s names an undeclared variable" % (s.name, a))

    # SMT006, SMT007: same source and trigger
    groups: Dict[Tuple, list] = {}
    for t in m.transitions:
        trig = _trigger(t)
        if trig is not None:
            groups.setdefault((t.src, trig), []).append(t)
    for (src, _), grp in groups.items():
        for i in range(len(grp)):
            for j in range(i + 1, len(grp)):
                a, b = grp[i], grp[j]
                ga, gb = parse_guard(a.guard), parse_guard(b.guard)
                if ga == gb:
                    add("SMT006", "error", "transitions %s and %s: same trigger and same guard from %s"
                        % (a.id, b.id, src))
                elif not (ga and gb and ga[1] == gb[1] and ga[0] != gb[0]):
                    add("SMT007", "warning", "transitions %s and %s: same trigger from %s, guards can overlap"
                        % (a.id, b.id, src))

    # SMT010
    if m.initial in names:
        reach = reachable_states(m)
        for s in m.states:
            if s.name not in reach:
                add("SMT010", "warning", "state %s: no path from initial state %s" % (s.name, m.initial))

    # SMT011, SMT012
    for s in m.states:
        outgoing = [t for t in m.transitions if t.src == s.name]
        if s.final and outgoing:
            add("SMT012", "warning", "state %s: final state has outgoing transitions" % s.name)
        if not s.final and not any(t.to is not None for t in outgoing):
            add("SMT011", "warning", "state %s: no outgoing external transition" % s.name)

    # SMT013
    used_events = {t.event for t in m.transitions}
    used_vars = set()
    for t in m.transitions:
        g = parse_guard(t.guard)
        if g:
            used_vars.add(g[1])
        for a in t.actions:
            used_vars.add(parse_action(a)[1])
    for s in m.states:
        for a in s.entry + s.exit:
            used_vars.add(parse_action(a)[1])
    for e in m.events:
        if e not in used_events:
            add("SMT013", "warning", "event %s is declared but no transition uses it" % e)
    for v in m.variables:
        if v not in used_vars:
            add("SMT013", "warning", "variable %s is declared but nothing uses it" % v)

    # SMT014: only when a final state exists
    finals = {s.name for s in m.states if s.final}
    if finals:
        can = set(finals)
        queue = deque(finals)
        while queue:
            cur = queue.popleft()
            for t in m.transitions:
                if t.to == cur and t.src not in can:
                    can.add(t.src)
                    queue.append(t.src)
        for s in m.states:
            if s.name not in can:
                add("SMT014", "info", "state %s: no final state can be reached" % s.name)

    # SMT016
    seen = set()
    named = [("machine", m.name)]
    named += [("state", s.name) for s in m.states]
    named += [("event", e) for e in m.events]
    named += [("variable", v) for v in m.variables]
    named += [("transition", t.id) for t in m.transitions]
    for s in m.states:
        named += [("action", a) for a in s.entry + s.exit if parse_action(a)[0] == "stub"]
    for t in m.transitions:
        named += [("action", a) for a in t.actions if parse_action(a)[0] == "stub"]
    for kind, name in named:
        if (kind, name) in seen:
            continue
        seen.add((kind, name))
        if not NAME_RE.fullmatch(name):
            add("SMT016", "error", "%s name %r does not match the identifier pattern" % (kind, name))
        elif name in RESERVED:
            add("SMT016", "error", "%s name %s is a reserved word" % (kind, name))

    f.sort(key=lambda x: x.id)  # stable: keeps discovery order inside one rule
    return f


def has_error(findings: List[Finding], strict: bool = False) -> bool:
    return any(x.severity == "error" or (strict and x.severity == "warning") for x in findings)
