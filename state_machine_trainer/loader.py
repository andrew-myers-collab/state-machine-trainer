"""Load a machine JSON file into the model. Loads even when the machine has semantic errors."""
import json
from typing import Any, Dict, List

from .model import Machine, State, Transition


class LoadError(Exception):
    """The file cannot be read or does not have the expected shape."""


class _Obj(dict):
    """A dict that remembers duplicate keys."""

    dups: List[str]


def _hook(pairs):
    obj = _Obj()
    obj.dups = []
    for key, value in pairs:
        if key in obj:
            obj.dups.append(key)
        obj[key] = value
    return obj


def _need(obj: Dict[str, Any], key: str, where: str):
    if key not in obj:
        raise LoadError("%s: missing key '%s'" % (where, key))
    return obj[key]


def _str_list(value: Any, where: str) -> List[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise LoadError("%s: must be a list of strings" % where)
    return list(value)


def parse_machine(doc: Any) -> Machine:
    if not isinstance(doc, dict):
        raise LoadError("machine file must hold a JSON object")
    name = _need(doc, "name", "machine")
    if not isinstance(name, str):
        raise LoadError("machine: 'name' must be a string")
    initial = doc.get("initial")
    if initial is not None and not isinstance(initial, str):
        raise LoadError("machine: 'initial' must be a string")
    raw_vars = doc.get("vars", {})
    if not isinstance(raw_vars, dict):
        raise LoadError("machine: 'vars' must be an object")
    for key, val in raw_vars.items():
        if not isinstance(val, bool):
            raise LoadError("vars: '%s' must be true or false" % key)
    var_dups = list(getattr(raw_vars, "dups", []))
    events = _str_list(doc.get("events", []), "events")

    raw_states = _need(doc, "states", "machine")
    if not isinstance(raw_states, list):
        raise LoadError("machine: 'states' must be a list")
    states = []
    for i, rs in enumerate(raw_states, 1):
        where = "states[%d]" % i
        if not isinstance(rs, dict):
            raise LoadError("%s: must be an object" % where)
        sname = _need(rs, "name", where)
        if not isinstance(sname, str):
            raise LoadError("%s: 'name' must be a string" % where)
        final = rs.get("final", False)
        if not isinstance(final, bool):
            raise LoadError("%s: 'final' must be true or false" % where)
        states.append(State(sname, _str_list(rs.get("entry", []), where + ".entry"),
                            _str_list(rs.get("exit", []), where + ".exit"), final))

    raw_trs = doc.get("transitions", [])
    if not isinstance(raw_trs, list):
        raise LoadError("machine: 'transitions' must be a list")
    transitions = []
    for i, rt in enumerate(raw_trs, 1):
        where = "transitions[%d]" % i
        if not isinstance(rt, dict):
            raise LoadError("%s: must be an object" % where)
        src = _need(rt, "from", where)
        tid = rt.get("id", "T%d" % i)
        for label, val in (("from", src), ("id", tid)):
            if not isinstance(val, str):
                raise LoadError("%s: '%s' must be a string" % (where, label))
        for label in ("event", "guard", "to"):
            val = rt.get(label)
            if val is not None and not isinstance(val, str):
                raise LoadError("%s: '%s' must be a string" % (where, label))
        transitions.append(Transition(tid, src, rt.get("event"), rt.get("after_ms"),
                                      rt.get("guard"), rt.get("to"),
                                      _str_list(rt.get("actions", []), where + ".actions")))
    return Machine(name, initial, dict(raw_vars), events, states, transitions, var_dups)


def load_machine(path: str) -> Machine:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh, object_pairs_hook=_hook)
    except OSError as exc:
        raise LoadError("cannot read %s: %s" % (path, exc.strerror or exc))
    except ValueError as exc:
        raise LoadError("%s: bad JSON: %s" % (path, exc))
    return parse_machine(doc)
