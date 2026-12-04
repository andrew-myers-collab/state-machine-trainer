import contextlib
import io
import os

from state_machine_trainer.cli import main
from state_machine_trainer.loader import parse_machine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def path(*parts):
    return os.path.join(ROOT, *parts)


def read_text(*parts):
    with open(path(*parts), "r", encoding="utf-8") as fh:  # text mode: CRLF becomes LF
        return fh.read()


def tr(src, to=None, event=None, after=None, guard=None, actions=(), tid=None):
    d = {"from": src}
    for key, val in (("id", tid), ("event", event), ("after_ms", after), ("guard", guard), ("to", to)):
        if val is not None:
            d[key] = val
    d["actions"] = list(actions)
    return d


def mk(states=("A", "B"), transitions=(), events=("E",), variables=None, initial="A", finals=(), states_raw=None):
    doc = {
        "name": "t",
        "initial": initial,
        "vars": variables if variables is not None else {"v": False},
        "events": list(events),
        "states": states_raw or [{"name": s, "final": s in finals} for s in states],
        "transitions": list(transitions),
    }
    return parse_machine(doc)


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as exc:  # argparse usage error
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def ids(findings):
    return [f.id for f in findings]
