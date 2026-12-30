"""Puts every call into the earliest round in which it could have been asked.

A round is one message of the model with all the calls in it. The rules:

  * a call comes at least one round after every answer that it needed
  * look-ups may move, but never over a change: they see the same files as before
    (each keeps the folder that it had, as if it said "cd there" itself)
  * nothing moves over a new message of a person: nobody knew it before
  * changes (edits, tests, builds, everything unknown) keep their order and
    come after every earlier look-up
  * calls of one message did not wait for each other, so they may share a round

The result is the longest chain of calls that had to wait for each other. No
order of the same calls that follows these rules has fewer rounds.
"""

from __future__ import annotations

from dataclasses import dataclass

from .needs import needs
from .runs import Call, Run


@dataclass
class Squeezed:
    round_of: dict[int, int]  # call -> its earliest round
    needed: dict[int, dict[int, set[str]]]
    before: int  # rounds in the recorded run
    after: int  # rounds that were needed

    @property
    def for_nothing(self) -> int:
        return self.before - self.after


def squeeze(run: Run, strict: bool = False) -> Squeezed:
    needed = needs(run, strict)
    spoken = {after for after, _ in run.told}
    round_of: dict[int, int] = {}
    turn = None
    top = wall = 0  # last round, and round of the last change, in all messages before this one
    top_here = wall_here = 0  # the same inside this message: its calls did not wait for each other
    for call in run.calls:
        if call.turn != turn:
            turn, top, wall = call.turn, max(top, top_here), max(wall, wall_here)
            top_here = wall_here = 0
        if call.number - 1 in spoken:
            wall = top
        if call.looks:
            answers = max((round_of[n] for n in needed[call.number]), default=0)
            level = max(answers + 1, wall + 1, wall_here)
        else:
            level = wall_here = top + 1
        round_of[call.number] = level
        top_here = max(top_here, level)
    top = max(top, top_here)
    return Squeezed(round_of, needed, run.turns, top)


def early(run: Run, tight: Squeezed) -> list[tuple[Call, int]]:
    """Look-ups that could have gone out with an earlier message, each with a step of that message."""
    was, first = recorded_rounds(run), {}
    found = []
    for call in run.calls:
        level = tight.round_of[call.number]
        partner = first.setdefault(level, call.number)
        if call.looks and was[partner] < was[call.number]:
            found.append((call, partner))
    return found


def text_sent(run: Run, round_of: dict[int, int]) -> int:
    """Letters that go to the model over the whole run.

    Every round sends everything again: the task, all calls and all answers so far. After the last answer there is one more trip.
    """
    last = max(round_of.values(), default=0)
    added = [0] * (last + 2)
    for call in run.calls:
        added[round_of[call.number] + 1] += len(call.text) + len(call.shown)
    known, total = len(run.task), 0
    for extra in added[1:]:
        known += extra
        total += known
    return total


def recorded_rounds(run: Run) -> dict[int, int]:
    """The rounds as they were: 1, 2, 3 ... without messages that asked for nothing."""
    order = {turn: k for k, turn in enumerate(sorted({c.turn for c in run.calls}), 1)}
    return {c.number: order[c.turn] for c in run.calls}
