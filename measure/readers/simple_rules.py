"""Three simpler ways to decide whether look-up B needed the answer to look-up A."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from wait_for_nothing.needs import Memory, names_in, needs  # noqa: E402
from wait_for_nothing.runs import Call, Run  # noqa: E402


def ours(run: Run, a: Call, b: Call) -> bool:
    return a.number in needs(run)[b.number]


def always_free(run: Run, a: Call, b: Call) -> bool:
    return False


def shared_name(run: Run, a: Call, b: Call) -> bool:
    return bool(names_in(b.words) & names_in(a.shown))


def new_name(run: Run, a: Call, b: Call) -> bool:
    before = Memory()
    before.add(run.task, 0)
    for call in run.calls[: a.number - 1]:
        before.add(call.words + "\n" + call.shown, 0)
    for after, words in run.said + run.told:
        if after < a.number:
            before.add(words, 0)
    before.add(a.words, 0)
    return bool((names_in(b.words) & names_in(a.shown)) - before.names.keys())


RULES = {"ours": ours, "always free": always_free, "new name": new_name, "shared name": shared_name}
