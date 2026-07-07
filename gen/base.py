"""Core abstractions: a TaskFamily generates TaskInstances with exact ground
truth; families self-register on import."""
from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class TaskInstance:
    family: str
    difficulty: str                       # easy | med | hard
    seed: int
    system: str
    prompt: str
    mode: str                             # single | agentic
    attempt: int = 0
    files: dict[str, str] = field(default_factory=dict)   # staged to a workdir
    expected: Any = None                  # exact ground truth
    checker: str = ""                     # records | numeric | json_facts | pairwise
    checker_cfg: dict = field(default_factory=dict)
    points: float = 1.0
    # hidden bookkeeping the family uses for its reference solution; never
    # shown to the model
    meta: dict = field(default_factory=dict)


@runtime_checkable
class TaskFamily(Protocol):
    name: str
    mode: str
    checker: str

    def generate(self, seed: int, difficulty: str) -> TaskInstance: ...

    def reference_solution(self, inst: TaskInstance) -> Any:
        """Solve the instance using the generator's hidden bookkeeping. Used by
        self-validation to prove the checker is consistent with ground truth."""


_REGISTRY: dict[str, TaskFamily] = {}


def register(cls):
    inst = cls()
    if not hasattr(inst, "name"):
        raise ValueError(f"{cls} must define a class attribute 'name'")
    _REGISTRY[inst.name] = inst
    return cls


def get(name: str) -> TaskFamily:
    return _REGISTRY[name]


def all_families() -> dict[str, TaskFamily]:
    return dict(_REGISTRY)


def autoload():
    """Import every module in gen.families so they register themselves."""
    import gen.families as pkg
    for m in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"gen.families.{m.name}")


DIFFICULTY_INTENSITY = {"easy": 0.10, "med": 0.50, "hard": 0.85}
