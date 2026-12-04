"""Plain data classes for a flat state machine, plus small parse helpers."""
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class State:
    name: str
    entry: List[str] = field(default_factory=list)
    exit: List[str] = field(default_factory=list)
    final: bool = False


@dataclass
class Transition:
    id: str
    src: str
    event: Optional[str] = None
    after_ms: Any = None  # kept raw so checks can report a bad value
    guard: Optional[str] = None
    to: Optional[str] = None  # None = internal transition
    actions: List[str] = field(default_factory=list)


@dataclass
class Machine:
    name: str
    initial: Optional[str]
    variables: Dict[str, bool]
    events: List[str]
    states: List[State]
    transitions: List[Transition]
    var_dups: List[str] = field(default_factory=list)

    def state_names(self) -> List[str]:
        return [s.name for s in self.states]

    def get_state(self, name: str) -> Optional[State]:
        for s in self.states:
            if s.name == name:
                return s
        return None


def parse_guard(guard: Optional[str]) -> Optional[Tuple[bool, str]]:
    """Return (negated, variable) for 'VAR' or '!VAR'; None for no guard."""
    if guard is None:
        return None
    g = guard.strip()
    if g.startswith("!"):
        return True, g[1:].strip()
    return False, g


def parse_action(action: str) -> Tuple[str, str]:
    """Return ('set'|'clear'|'stub', name)."""
    if action.startswith("set:"):
        return "set", action[4:]
    if action.startswith("clear:"):
        return "clear", action[6:]
    return "stub", action


def valid_after(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def reachable_states(machine: Machine) -> Set[str]:
    """Breadth-first search from the initial state. Guards are ignored."""
    names = set(machine.state_names())
    if machine.initial not in names:
        return set()
    seen = {machine.initial}
    queue = deque([machine.initial])
    while queue:
        cur = queue.popleft()
        for tr in machine.transitions:
            if tr.src == cur and tr.to in names and tr.to not in seen:
                seen.add(tr.to)
                queue.append(tr.to)
    return seen
