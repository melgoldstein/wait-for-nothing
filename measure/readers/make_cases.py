"""Draws the pairs for the readers' check and lays them on desks.

    python measure/readers/make_cases.py DATA_FOLDER OUT --part python_spring2026 --pairs 100 --seed 2

OUT/desks/01/case_017/ holds the four files that a reader gets. OUT/key.json holds the verdicts. A reader never sees it.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from simple_rules import RULES  # noqa: E402

from wait_for_nothing.runs import Call, Run, from_swe_rebench  # noqa: E402

LETTERS, PER_DESK = 100_000, 5


def shown(call: Call) -> str:
    return call.tool + "\n" + json.dumps({k: v for k, v in call.input.items() if k != "description"}, ensure_ascii=False, indent=1)


def before(run: Run, a: Call) -> str:
    parts = ["TASK\n" + run.task]
    for call in run.calls[: a.number]:
        parts += ["AGENT SAYS\n" + words for after, words in run.said if after == call.number - 1]
        if call.number < a.number:
            parts += [f"CALL {call.number}\n{shown(call)}", f"ANSWER {call.number}\n{call.answer}"]
    return "\n\n----------\n".join(parts)


def pairs(run: Run) -> list[tuple[Call, Call]]:
    """Two look-ups in a row, in two messages, with not too much before them."""
    letters, found = len(run.task), []
    for a, b in zip(run.calls, run.calls[1:], strict=False):
        if letters > LETTERS:
            break
        if a.looks and b.looks and a.turn < b.turn:
            found.append((a, b))
        letters += len(a.text) + len(a.answer)
    return found


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("data", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("--part", required=True)
    args.add_argument("--pairs", type=int, default=100)
    args.add_argument("--seed", type=int, required=True)
    given = args.parse_args()
    import pyarrow.parquet as pq

    rng = random.Random(given.seed)
    where: dict[str, list[tuple[str, int]]] = {}
    files = sorted((given.data / given.part).glob("*.parquet"))
    for f, source in enumerate(files):
        for row, agent in enumerate(pq.read_table(source, columns=["agent_config_id"]).column(0).to_pylist()):
            where.setdefault(agent, []).append((f, row))
    # more runs than pairs, because some runs have no two look-ups in a row
    drawn = [(agent, *rng.choice(where[agent])) for agent in rng.choices(sorted(where), k=2 * given.pairs)]
    records = {}
    for f in sorted({f for _, f, _ in drawn}):
        rows = sorted({row for _, g, row in drawn if g == f})
        table = pq.read_table(files[f], columns=["trajectory_id", "instance_id", "trajectory"]).take(rows)
        records.update({(f, row): record for row, record in zip(rows, table.to_pylist(), strict=True)})
    key, texts = [], {}
    for agent, f, row in drawn:
        record = records[f, row]
        run = from_swe_rebench(json.loads(record["trajectory"]))
        possible = pairs(run)
        if not possible or len(key) == given.pairs:
            continue
        a, b = rng.choice(possible)
        name = f"case_{len(key) + 1:03d}"
        verdicts = {rule: "used" if needed_it(run, a, b) else "not used" for rule, needed_it in RULES.items()}
        key.append({"case": name, "agent": agent, "task": record["instance_id"], "recording": run.name, "a": a.number, "b": b.number, "says": verdicts})
        texts[name] = {"1_before.txt": before(run, a), "2_call_A.txt": shown(a), "3_answer_A.txt": a.answer, "4_call_B.txt": shown(b)}
    desk = 0
    for _ in range(2):  # two rounds with other neighbours, so two readers see every pair
        order = [k["case"] for k in key]
        rng.shuffle(order)
        for start in range(0, len(order), PER_DESK):
            desk += 1
            for name in order[start : start + PER_DESK]:
                folder = given.out / "desks" / f"{desk:02d}" / name
                folder.mkdir(parents=True)
                for file, text in texts[name].items():
                    (folder / file).write_text(text, encoding="utf-8", newline="\n")
    (given.out / "key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(key), "pairs on", desk, "desks;", {rule: sum(k["says"][rule] == "not used" for k in key) for rule in RULES}, "called free")


if __name__ == "__main__":
    main()
