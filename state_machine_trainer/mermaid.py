"""Mermaid stateDiagram-v2 output."""
from .model import Machine, Transition, reachable_states


def _label(t: Transition) -> str:
    text = t.event if t.event is not None else "after %d ms" % t.after_ms
    if t.guard:
        text += " [%s]" % t.guard
    if t.actions:
        text += " / " + ", ".join(t.actions)
    return text


def to_mermaid(m: Machine, mark_unreachable: bool = False) -> str:
    out = ["stateDiagram-v2", "    [*] --> %s" % m.initial]
    for t in m.transitions:
        if t.to is not None:
            out.append("    %s --> %s : %s" % (t.src, t.to, _label(t)))
    for s in m.states:
        internal = [t for t in m.transitions if t.src == s.name and t.to is None]
        if internal:
            out.append("    note right of %s" % s.name)
            for t in internal:
                out.append("        %s: %s" % (t.id, _label(t)))
            out.append("    end note")
    for s in m.states:
        if s.final:
            out.append("    %s --> [*]" % s.name)
    if mark_unreachable:
        reach = reachable_states(m)
        lost = [s.name for s in m.states if s.name not in reach]
        if lost:
            out.append("    classDef unreachable stroke-dasharray: 5 5")
            out.append("    class %s unreachable" % ", ".join(lost))
    return "\n".join(out) + "\n"
