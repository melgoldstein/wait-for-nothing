"""Counts needed and recorded rounds for every run of a downloaded data set.

    python measure/count.py DATA_FOLDER results/rounds.csv [--workers 3] [--each 30]

DATA_FOLDER holds the parquet files of nebius/SWE-rebench-leaderboard-trajectories.
Only agents of the leaderboard's own set-up ("swelike") are counted: there every message is recorded exactly.
A message whose call the set-up could not read is a trip to the model, too. It counts as needed. The column "broken" says how many.
"needed_strict" is the count without the mildest rule: there the next page of a file has to wait, too.
The recordings of Claude Code, Cursor, Codex and Junie do not show which calls were sent together.
--each 30 takes only 30 runs of every agent, drawn by chance, and is done in a few minutes.
A part that is finished is kept next to the output, so a stopped count goes on where it was.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wait_for_nothing.runs import command_of, from_swe_rebench  # noqa: E402
from wait_for_nothing.shell import look_ups  # noqa: E402
from wait_for_nothing.squeeze import recorded_rounds, squeeze, text_sent  # noqa: E402

FIELDS = "run agent model scaffold task repeat resolved calls looks look_ups rounds needed needed_strict sent sent_needed broken".split()


def unreadable(recorded: dict) -> list[int]:
    """The messages whose call the set-up could not read: for each one the number of calls before it."""
    calls, found = 0, []
    for event in recorded["events"]:
        calls += event["type"] == "tool_call"
        if "tool_call_not_invoked" in str(event.get("error")):
            found.append(calls)
    return found


def row(record: dict) -> dict:
    recorded = json.loads(record["trajectory"])
    run = from_swe_rebench(recorded)
    tight, broken = squeeze(run), unreadable(recorded)
    known = list(accumulate((len(c.text) + len(c.shown) for c in run.calls), initial=len(run.task)))
    sent_by_broken = sum(known[calls] for calls in broken)
    return {
        "run": record["trajectory_id"],
        "agent": record["agent_config_id"],
        "model": record["canonical_model"],
        "scaffold": record["scaffold"],
        "task": record["instance_id"],
        "repeat": record["run_index"],
        "resolved": record["resolved"],
        "calls": len(run.calls),
        "looks": sum(c.looks for c in run.calls),
        "look_ups": sum(look_ups(command_of(c.tool, c.input) or "x") for c in run.calls if c.looks),
        "rounds": tight.before + len(broken),
        "needed": tight.after + len(broken),
        "needed_strict": squeeze(run, strict=True).after + len(broken),
        "sent": text_sent(run, recorded_rounds(run)) + sent_by_broken,
        "sent_needed": text_sent(run, tight.round_of) + sent_by_broken,
        "broken": len(broken),
    }


def draw(files: list[Path], each: int, seed: int = 1) -> dict[Path, list[int]]:
    """The rows to count in every file: all of them, or `each` runs of every agent."""
    import pyarrow.parquet as pq

    of_agent = defaultdict(list)
    for file in files:
        table = pq.read_table(file, columns=["agent_config_id", "scaffold"]).to_pylist()
        for k, run in enumerate(table):
            if run["scaffold"].startswith("swelike"):
                of_agent[run["agent_config_id"]].append((file, k))
    rng, rows = random.Random(seed), defaultdict(list)
    for agent in sorted(of_agent):
        runs = of_agent[agent]
        for file, k in rng.sample(runs, min(each, len(runs))) if each else runs:
            rows[file].append(k)
    return {file: sorted(rows[file]) for file in files}


def version(each: int) -> str:
    """Finished parts of another version of the program, or of another draw, must not be mixed in."""
    program = [*sorted((ROOT / "wait_for_nothing").glob("*.py")), Path(__file__)]
    return hashlib.sha256(str(each).encode() + b"".join(p.read_bytes() for p in program)).hexdigest()[:10]


def one_file(source: Path, target: Path, wanted: list[int]) -> int:
    import pyarrow.parquet as pq

    if target.exists():
        return 0
    columns = ["trajectory_id", "agent_config_id", "canonical_model", "scaffold", "instance_id", "run_index", "resolved", "trajectory"]
    partial, wanted, first = target.with_suffix(".tmp"), set(wanted), 0
    with open(partial, "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
        for batch in pq.ParquetFile(source, memory_map=True).iter_batches(batch_size=8, columns=columns):
            here = [k for k in range(len(batch)) if first + k in wanted]
            first += len(batch)
            for record in batch.take(here).to_pylist() if here else []:
                writer.writerow(row(record))
    os.replace(partial, target)
    return len(wanted)


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("data", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("--workers", type=int, default=1)
    args.add_argument("--each", type=int, default=0, help="runs of every agent, 0 means all")
    given = args.parse_args()
    files = sorted(given.data.rglob("*.parquet"))
    if not files:
        sys.exit(f"no parquet files in {given.data}")
    parts = given.out.with_suffix(f".{version(given.each)}.parts")
    parts.mkdir(parents=True, exist_ok=True)
    targets = [parts / ("_".join(f.relative_to(given.data).parts) + ".csv") for f in files]
    wanted = draw(files, given.each)
    with ProcessPoolExecutor(given.workers) as pool:
        for name, count in zip(files, pool.map(one_file, files, targets, [wanted[f] for f in files]), strict=True):
            print(name.name, count, flush=True)
    rows = []
    for target in targets:
        with open(target, newline="", encoding="utf-8") as part:
            rows += list(csv.reader(part))
    rows.sort(key=lambda r: (r[1], r[4], int(r[5]), r[0]))
    with open(given.out, "w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(rows)
    print(len(rows), "runs in", given.out)


if __name__ == "__main__":
    main()
