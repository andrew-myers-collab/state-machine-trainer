"""Write the synthetic samples and the golden outputs. Standard library only, no randomness."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from state_machine_trainer.arduino import to_arduino  # noqa: E402
from state_machine_trainer.loader import load_machine  # noqa: E402
from state_machine_trainer.mermaid import to_mermaid  # noqa: E402


def tr(tid, src, to=None, event=None, after=None, guard=None, actions=()):
    d = {"id": tid, "from": src}
    if event is not None:
        d["event"] = event
    if after is not None:
        d["after_ms"] = after
    if guard is not None:
        d["guard"] = guard
    if to is not None:
        d["to"] = to
    d["actions"] = list(actions)
    return d


CROSSING = {
    "name": "demo_crossing",
    "initial": "RED",
    "vars": {"ped_waiting": False},
    "events": ["PED_BUTTON", "FAULT", "RESET", "POWER_OFF"],
    "states": [
        {"name": "RED", "entry": ["lamp_red"], "exit": []},
        {"name": "GREEN", "entry": ["lamp_green"], "exit": []},
        {"name": "YELLOW", "entry": ["lamp_yellow"], "exit": []},
        {"name": "WALK", "entry": ["lamp_walk"], "exit": []},
        {"name": "FAULT_FLASH", "entry": ["lamp_flash"], "exit": ["lamp_flash_stop"]},
        {"name": "OFF", "final": True},
    ],
    "transitions": [
        tr("T1", "RED", "GREEN", after=4000, guard="!ped_waiting"),
        tr("T2", "RED", "WALK", after=4000, guard="ped_waiting", actions=["clear:ped_waiting"]),
        tr("T3", "RED", event="PED_BUTTON", actions=["set:ped_waiting"]),
        tr("T4", "RED", "FAULT_FLASH", event="FAULT"),
        tr("T5", "GREEN", "YELLOW", after=5000),
        tr("T6", "GREEN", event="PED_BUTTON", actions=["set:ped_waiting"]),
        tr("T7", "GREEN", "FAULT_FLASH", event="FAULT"),
        tr("T8", "YELLOW", "RED", after=2000),
        tr("T9", "YELLOW", event="PED_BUTTON", actions=["set:ped_waiting"]),
        tr("T10", "YELLOW", "FAULT_FLASH", event="FAULT"),
        tr("T11", "WALK", "RED", after=6000),
        tr("T12", "WALK", "FAULT_FLASH", event="FAULT"),
        tr("T13", "FAULT_FLASH", "RED", event="RESET"),
        tr("T14", "FAULT_FLASH", "OFF", event="POWER_OFF"),
    ],
}

CROSSING_SCRIPT = """# Normal cycle with one pedestrian request, then a fault and a reset.
expect RED
tick 4000
expect GREEN
tick 1000
event PED_BUTTON
tick 4000
expect YELLOW
tick 2000
expect RED
tick 4000
expect WALK
tick 6000
expect RED
event FAULT
expect FAULT_FLASH
event RESET
expect RED
"""

BAD = {
    "name": "demo_bad",
    "initial": "RED",
    "vars": {},
    "events": ["GO", "HURRY", "UNUSED_EV"],
    "states": [
        {"name": "RED"}, {"name": "STUCK"}, {"name": "ORPHAN"}, {"name": "2FAST"},
    ],
    "transitions": [
        tr("T1", "RED", "STUCK", event="GO"),
        tr("T2", "RED", "STUCK", event="GO"),
        tr("T3", "RED", "GHOST", after=3000),
        tr("T4", "RED", "STUCK", after=0),
        tr("T5", "RED", "2FAST", event="HURRY"),
        tr("T6", "2FAST", "RED", event="HURRY"),
        tr("T7", "ORPHAN", "RED", event="GO"),
    ],
}

BAD_SCRIPT = """# One wrong expect, one unknown event, one bad line.
expect RED
tick 4000
expect RED
event NOPE
jump 5
"""


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main():
    write("samples/crossing.json", json.dumps(CROSSING, indent=2) + "\n")
    write("samples/crossing.script", CROSSING_SCRIPT)
    write("samples/defects/bad_machine.json", json.dumps(BAD, indent=2) + "\n")
    write("samples/defects/bad.script", BAD_SCRIPT)
    m = load_machine(os.path.join(ROOT, "samples/crossing.json"))
    write("samples/expected/crossing.mmd", to_mermaid(m))
    write("samples/expected/crossing.ino", to_arduino(m))
    print("samples written")


if __name__ == "__main__":
    main()
