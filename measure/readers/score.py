"""Compares the verdicts of the rules with the readers.

    python measure/readers/score.py [KEY.json VOTES.json]

VOTES.json is a list of {"desk", "case", "verdict", "reason"}. Writes scores.json next to this file.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent


def decision(votes: list[str]) -> str:
    """What at least two readers say. No majority counts as unclear."""
    word, count = Counter(votes).most_common(1)[0]
    return word if count >= 2 else "unclear"


def scores(rows: list[dict], rule: str) -> dict[str, float]:
    free = [r for r in rows if r["says"][rule] == "not used"]
    right = sum(r["readers"] == "not used" for r in free)
    really_free = sum(r["readers"] == "not used" for r in rows)
    return {
        "called_free": len(free),
        "confirmed": right / len(free) if free else float("nan"),  # of our "did not need it", how many are true
        "found": right / really_free if really_free else float("nan"),  # of all free pairs, how many we find
        "agree": sum(r["readers"] == r["says"][rule] for r in rows) / len(rows),
    }


def difference(rows: list[dict], other: str, part: str) -> float:
    return scores(rows, "ours")[part] - scores(rows, other)[part]


def spread(rows: list[dict], value, draws: int = 10_000, seed: int = 1) -> list[float]:
    """95% range. We draw whole tasks, because two pairs of one task are alike."""
    rng, by_task = random.Random(seed), defaultdict(list)
    for r in rows:
        by_task[r["task"]].append(r)
    tasks = list(by_task.values())
    drawn = (value([r for t in rng.choices(tasks, k=len(tasks)) for r in t]) for _ in range(draws))
    good = sorted(v for v in drawn if v == v)
    return [round(good[int(len(good) * q)], 3) for q in (0.025, 0.975)]


def main() -> None:
    key_file, votes_file = (Path(sys.argv[1]), Path(sys.argv[2])) if len(sys.argv) > 2 else (HERE / "key.json", HERE / "votes.json")
    votes = defaultdict(list)
    for vote in json.loads(votes_file.read_text(encoding="utf-8")):
        votes[vote["case"]].append(vote["verdict"])
    rows = [{**k, "readers": decision(votes[k["case"]])} for k in json.loads(key_file.read_text(encoding="utf-8")) if len(votes[k["case"]]) >= 2]
    first_two = [v[:2] for v in votes.values() if len(v) >= 2]
    result = {
        "pairs": len(rows),
        "readers_say": dict(Counter(r["readers"] for r in rows)),
        "first_two_readers_agree": round(sum(a == b for a, b in first_two) / len(first_two), 3),
        "rules": {},
    }
    for rule in rows[0]["says"]:
        result["rules"][rule] = {k: round(v, 3) for k, v in scores(rows, rule).items()} | {
            f"{part}_range_95": spread(rows, lambda drawn, rule=rule, part=part: scores(drawn, rule)[part]) for part in ("confirmed", "found", "agree")
        }
    result["ours_minus"] = {
        other: {
            part: [round(difference(rows, other, part), 3), *spread(rows, lambda drawn, other=other, part=part: difference(drawn, other, part))]
            for part in ("confirmed", "agree")
        }
        for other in rows[0]["says"]
        if other != "ours"
    }
    # Claude Code and Cursor (17 pairs): their recordings do not show which calls were sent together
    exact = [r for r in rows if r["agent"].startswith("swelike")]
    result["only_exact_recordings"] = {
        rule: {k: round(v, 3) for k, v in scores(exact, rule).items()}
        | {"confirmed_range_95": spread(exact, lambda drawn, rule=rule: scores(drawn, rule)["confirmed"])}
        for rule in ("ours", "always free")
    } | {
        "pairs": len(exact),
        "ours_minus_always_free": [
            round(difference(exact, "always free", "confirmed"), 3),
            *spread(exact, lambda drawn: difference(drawn, "always free", "confirmed")),
        ],
    }
    result["each"] = [{f: r[f] for f in ("case", "agent", "task", "a", "b", "says", "readers")} for r in rows]
    (HERE / "scores.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "each"}, indent=1))


if __name__ == "__main__":
    main()
