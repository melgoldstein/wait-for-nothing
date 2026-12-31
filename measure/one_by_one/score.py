"""Compares the predicted saving with the real one.

    python measure/one_by_one/score.py 1     (or 2 for the second try)

runs_1 holds one session file per run: one_01_1.jsonl, free_01_1.jsonl ... Writes scores_1.json next to this file.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
FOLDER = "/runs/one"  # the files say <folder>, but a shell reads < and > as signs
sys.path.insert(0, str(HERE.parents[1]))

from wait_for_nothing.runs import Call, command_of, from_claude_code  # noqa: E402
from wait_for_nothing.shell import look_ups  # noqa: E402
from wait_for_nothing.squeeze import squeeze  # noqa: E402

# A subagent of Claude Code ends with a call that only hands over its report. The run files do not hold it. It cost one more round,
# but not in these two runs: there it stood in one message with other calls.
NO_CLOSING_ROUND = {"free_02_2", "free_02_3"}
OUTSIDE = re.compile(r"<other folder>|(?:^|[\s;|&\"'=(])(?:~|\$HOME|/(?:c|usr|bin|opt|home|root|ucrt64|mingw64|tmp)(?=[/\s]|$)|[A-Za-z]:[\\/])")


def outside(command: str) -> bool:
    """Does this call name a place outside of the folder of its run?"""
    return bool(OUTSIDE.search(command))


def several(call: Call) -> bool:
    return look_ups(command_of(call.tool, call.input) or "") > 1


def measured(path: Path, real_files: list[str]) -> dict:
    text = path.read_text(encoding="utf-8")
    left = [c.number for c in from_claude_code(text).calls if c.tool != "Write" and outside(c.text)]
    if left:
        raise ValueError(f"{path.name} left its folder in call {left}: it does not count")
    text = text.replace("<folder>", FOLDER)
    run = from_claude_code(text)
    tight = squeeze(run)
    rows = [json.loads(line) for line in text.split("\n") if line]
    usage = {r["message"]["id"]: r["message"]["usage"] for r in rows if r["type"] == "assistant"}
    times = [datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")) for r in rows]
    answer = next((c.input.get("content", "") for c in reversed(run.calls) if c.tool == "Write"), None)
    if answer is None:  # written with a shell command
        answer = next((c.text for c in reversed(run.calls) if "answer.json" in c.text), "")
    arm, issue, _ = path.stem.split("_")
    read = [u["input_tokens"] + u["cache_read_input_tokens"] + u["cache_creation_input_tokens"] for u in usage.values()]
    return {
        "run": path.stem,
        "arm": arm,
        "issue": issue,
        "calls": len(run.calls),
        "used": tight.before,
        "needed": tight.after,
        "right": any(name in answer for name in real_files),
        "read": sum(read),
        "read_in_the_last_round": read[-1],
        "wrote": sum(u["output_tokens"] for u in usage.values()),
        "minutes": round((max(times) - min(times)).total_seconds() / 60, 2),
        "calls_with_several_look_ups": sum(c.looks and several(c) for c in run.calls),
        "most_calls_in_a_message": max((sum(c.turn == t for c in run.calls) for t in {c.turn for c in run.calls}), default=0),
    }


def savings(rows: list[dict]) -> tuple[float, float]:
    one, free = [r for r in rows if r["arm"] == "one"], [r for r in rows if r["arm"] == "free"]
    used = sum(r["used"] for r in one) / len(one)
    return 1 - sum(r["needed"] for r in one) / len(one) / used, 1 - sum(r["used"] for r in free) / len(free) / used


def ranges(rows: list[dict], draws: int = 10_000, seed: int = 1) -> list[list[float]]:
    rng = random.Random(seed)
    by_issue = {i: [r for r in rows if r["issue"] == i] for i in sorted({r["issue"] for r in rows})}
    drawn = [savings([r for i in rng.choices(list(by_issue), k=len(by_issue)) for r in by_issue[i]]) for _ in range(draws)]
    return [[round(sorted(v)[int(draws * q)], 4) for q in (0.025, 0.975)] for v in zip(*drawn, strict=True)]


def with_closing_call(rows: list[dict]) -> list[dict]:
    return [r if r["run"] in NO_CLOSING_ROUND else {**r, "used": r["used"] + 1, "needed": r["needed"] + 1} for r in rows]


def issue_by_issue(rows: list[dict]) -> float:
    """The real saving when each issue is compared only with itself: means per issue, then their sums."""
    used = {arm: defaultdict(list) for arm in ("one", "free")}
    for r in rows:
        used[r["arm"]][r["issue"]].append(r["used"])
    both = used["one"].keys() & used["free"].keys()
    one, free = (sum(sum(used[arm][i]) / len(used[arm][i]) for i in both) for arm in ("one", "free"))
    return 1 - free / one


def less_read(rows: list[dict], closing: bool) -> float:
    """How much less text the free runs read. The files do not hold the closing call. It sends everything again, so it reads
    at least as much as the last round before it."""
    one, free = (
        [r["read"] + (r["read_in_the_last_round"] if closing and r["run"] not in NO_CLOSING_ROUND else 0) for r in rows if r["arm"] == arm]
        for arm in ("one", "free")
    )
    return 1 - sum(free) / len(free) / (sum(one) / len(one))


def summary(rows: list[dict]) -> dict:
    (predicted, real), (predicted_range, real_range) = savings(rows), ranges(rows)
    return {"predicted_saving": round(predicted, 4), "predicted_range_95": predicted_range, "real_saving": round(real, 4), "real_range_95": real_range}


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("which", choices=["1", "2"], help="the first or the second try")
    which = args.parse_args().which
    issues = json.loads((HERE / "issues.json").read_text(encoding="utf-8"))
    rows = [measured(p, issues[int(p.stem.split("_")[1]) - 1]["files"]) for p in sorted((HERE / f"runs_{which}").glob("*.jsonl"))]
    mean = lambda arm, field: round(sum(r[field] for r in rows if r["arm"] == arm) / sum(r["arm"] == arm for r in rows), 2)  # noqa: E731
    broke = {r["run"] for r in rows if r["arm"] == "one" and r["most_calls_in_a_message"] > 1}
    kept = [r for r in rows if r["run"] not in broke]
    result = {
        "runs": {arm: sum(r["arm"] == arm for r in rows) for arm in ("one", "free")},
        **summary(rows),
        "with_the_closing_call": summary(with_closing_call(rows)),
        "mean": {
            arm: {f: mean(arm, f) for f in ("calls", "used", "needed", "right", "read", "wrote", "minutes", "calls_with_several_look_ups")}
            for arm in ("one", "free")
        },
        "less_read": round(less_read(rows, closing=False), 4),
        "less_read_with_the_closing_call_at_most": round(less_read(rows, closing=True), 4),
        "runs_of_one_with_more_than_one_call_in_a_message": len(broke),
        "without_these_runs": {
            **summary(kept),
            "real_saving_issue_by_issue": round(issue_by_issue(kept), 4),
            "with_the_closing_call": {**summary(with_closing_call(kept)), "real_saving_issue_by_issue": round(issue_by_issue(with_closing_call(kept)), 4)},
        },
        "each": rows,
    }
    (HERE / f"scores_{which}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "each"}, indent=1))


if __name__ == "__main__":
    main()
