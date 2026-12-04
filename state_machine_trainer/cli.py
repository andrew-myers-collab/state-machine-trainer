"""Command line entry. Exit codes: 0 ok, 1 findings or failed run, 2 usage or file error."""
import argparse
import json
import os
import sys
from typing import List, Optional

from .arduino import to_arduino
from .checks import check_machine, count, has_error, summary_line
from .loader import LoadError, load_machine
from .mermaid import to_mermaid
from .script import parse_script, run_script, trace_line, validate_script


def _emit(text: str, out: Optional[str]) -> None:
    if out:
        folder = os.path.dirname(out)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def _fail(msg: str) -> int:
    print("error: " + msg, file=sys.stderr)
    return 2


def _findings_json(findings) -> dict:
    d = {"findings": [{"id": f.id, "severity": f.severity, "message": f.message} for f in findings]}
    d.update(count(findings))
    return d


def cmd_check(a) -> int:
    m = load_machine(a.machine)
    findings = check_machine(m)
    if a.format == "json":
        print(json.dumps(_findings_json(findings), indent=2))
    else:
        for f in findings:
            print(f.line())
        print(summary_line(findings))
    return 1 if has_error(findings, a.strict) else 0


def _gate(a) -> Optional[object]:
    """Load and check. Return the machine, or None after printing findings to stderr."""
    m = load_machine(a.machine)
    findings = check_machine(m)
    if has_error(findings):
        for f in findings:
            print(f.line(), file=sys.stderr)
        print(summary_line(findings), file=sys.stderr)
        return None
    return m


def cmd_mermaid(a) -> int:
    m = _gate(a)
    if m is None:
        return 1
    _emit(to_mermaid(m, a.mark_unreachable), a.out)
    return 0


def cmd_arduino(a) -> int:
    m = _gate(a)
    if m is None:
        return 1
    _emit(to_arduino(m, serial=not a.no_serial), a.out)
    return 0


def cmd_simulate(a) -> int:
    m = load_machine(a.machine)
    try:
        with open(a.script, "r", encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise LoadError("cannot read %s: %s" % (a.script, exc.strerror or exc))
    findings = check_machine(m)
    as_json = a.format == "json"
    result = {"check": _findings_json(findings)}
    if not as_json:
        for f in findings:
            print(f.line())
        print("check: " + summary_line(findings))
    if has_error(findings):
        if as_json:
            print(json.dumps(result, indent=2))
        return 1

    cmds, bad4 = parse_script(text)
    cmds, bad3 = validate_script(m, cmds)
    pre = [f for _, f in sorted(bad4 + bad3, key=lambda x: x[0])]
    run = run_script(m, cmds, a.strict_events)
    problems = pre + run["findings"]
    cov = run["coverage"]
    low = []
    if a.min_coverage is not None:
        for label in ("states", "transitions"):
            if float(cov[label + "_pct"]) < a.min_coverage:
                low.append("%s %s%%" % (label, cov[label + "_pct"]))
    failed = any(f.severity == "error" for f in problems) or bool(low)

    if as_json:
        result.update({"trace": run["trace"], "script_findings": _findings_json(problems)["findings"],
                       "expect": {"passed": run["passed"], "total": run["total"]},
                       "coverage": cov, "end_state": run["end_state"], "end_time": run["end_time"],
                       "coverage_below_min": low, "ok": not failed})
        print(json.dumps(result, indent=2))
        return 1 if failed else 0

    for f in pre:
        print(f.line())
    for e in run["trace"]:
        print(trace_line(e))
    for f in run["findings"]:
        print(f.line())
    print("expect: %d/%d pass" % (run["passed"], run["total"]))
    print("states %d/%d %s%%" % (cov["states_visited"], cov["states_total"], cov["states_pct"]))
    print("transitions %d/%d %s%%" % (cov["transitions_fired"], cov["transitions_total"],
                                      cov["transitions_pct"]))
    print("never fired: " + (", ".join(cov["never_fired"]) or "none"))
    if cov["never_visited"]:
        print("never visited: " + ", ".join(cov["never_visited"]))
    if low:
        print("coverage below %.1f%%: %s" % (a.min_coverage, ", ".join(low)))
    return 1 if failed else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="state_machine_trainer",
                                description="Check, draw, generate and simulate a flat state machine.")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="static checks")
    c.add_argument("machine")
    c.add_argument("--format", choices=["text", "json"], default="text")
    c.add_argument("--strict", action="store_true", help="warnings also fail")
    c.set_defaults(fn=cmd_check)
    g = sub.add_parser("mermaid", help="print a Mermaid stateDiagram-v2")
    g.add_argument("machine")
    g.add_argument("--out")
    g.add_argument("--mark-unreachable", action="store_true")
    g.set_defaults(fn=cmd_mermaid)
    r = sub.add_parser("arduino", help="print an Arduino sketch")
    r.add_argument("machine")
    r.add_argument("--out")
    r.add_argument("--no-serial", action="store_true")
    r.set_defaults(fn=cmd_arduino)
    s = sub.add_parser("simulate", help="run an event script")
    s.add_argument("machine")
    s.add_argument("script")
    s.add_argument("--format", choices=["text", "json"], default="text")
    s.add_argument("--strict-events", action="store_true")
    s.add_argument("--min-coverage", type=float, metavar="PCT")
    s.set_defaults(fn=cmd_simulate)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except LoadError as exc:
        return _fail(str(exc))
