"""Turns the counted rounds into the numbers and the chart of the README.

    python measure/summary.py [results/rounds.csv]

Writes results/summary.json, results/by_agent.csv and docs/agents.svg.
"""

from __future__ import annotations

import csv
import json
import random
import statistics
import sys
from collections import defaultdict
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEWEST = "swelike"  # the set-up of the newest part of the data set, July 2026
INK, SOFT, GRID, BLUE = "#191919", "#666", "#e7e7e7", "#257de0"


def share(rows: list[dict], used: str = "rounds", needed: str = "needed") -> float:
    return 1 - sum(r[needed] for r in rows) / sum(r[used] for r in rows)


def range_95(rows: list[dict], measure, draw: str = "task", draws: int = 2_000, seed: int = 1) -> list[float]:
    """Draws whole tasks again and again: runs of one task are not independent."""
    rng, groups = random.Random(seed), defaultdict(list)
    for r in rows:
        groups[r[draw]].append(r)
    # sums per task are enough for a share, so 2,000 draws stay fast
    fields = ("rounds", "needed", "sent", "sent_needed")
    drawn = [{f: sum(r[f] for r in group) for f in fields} for group in groups.values()]
    values = sorted(measure(rng.choices(drawn, k=len(drawn))) for _ in range(draws))
    return [round(values[int(draws * q)], 3) for q in (0.025, 0.975)]


def agents(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[r["agent"], r["model"], r["scaffold"]].append(r)
    found = [
        {
            "agent": agent,
            "model": model,
            "scaffold": scaffold,
            "runs": len(group),
            "rounds_per_run": round(sum(r["rounds"] for r in group) / len(group), 1),
            "waited_for_nothing": round(share(group), 3),
            **dict(zip(("low_95", "high_95"), range_95(group, share), strict=True)),
            "look_ups_per_command": round(sum(r["look_ups"] for r in group) / sum(r["looks"] for r in group), 2),
            "commands_that_only_look": round(sum(r["looks"] for r in group) / sum(r["calls"] for r in group), 3),
            "broken_calls": round(sum(r["broken"] for r in group) / sum(r["rounds"] for r in group), 3),
        }
        for (agent, model, scaffold), group in groups.items()
    ]
    return sorted(found, key=lambda a: (a["waited_for_nothing"], a["agent"]))


def chart(rows: list[dict]) -> str:
    """One bar per agent: rounds that waited for nothing. The column on the right tells how many look-ups one command holds."""
    left, right, top, row, width = 178, 170, 72, 25, 860
    most = 0.6
    x = lambda v: left + v / most * (width - left - right)  # noqa: E731
    height = top + row * len(rows) + 34
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="system-ui, sans-serif" role="img" '
        f'aria-label="Share of rounds that waited for nothing, for {len(rows)} agents">',
        f'<rect width="{width}" height="{height}" rx="8" fill="#fff"/>',
        f'<text x="{left}" y="27" font-size="16" font-weight="600" fill="{INK}">Rounds that waited for nothing</text>',
        f'<text x="{left}" y="46" font-size="12" fill="{SOFT}">share of all rounds, 30 runs of each agent. Thin lines: 95% range</text>',
        f'<text x="{width - 24}" y="46" font-size="12" fill="{SOFT}" text-anchor="end">look-ups in one command</text>',
    ]
    for tick in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
        out.append(f'<line x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="{top - 8}" y2="{height - 30}" stroke="{GRID}"/>')
        out.append(f'<text x="{x(tick):.1f}" y="{height - 13}" font-size="11" fill="{SOFT}" text-anchor="middle">{tick:.0%}</text>')
    for k, a in enumerate(rows):
        y, end = top + k * row, x(a["waited_for_nothing"])
        bar = f"M{left} {y + 3}H{end - 4:.1f}q4 0 4 4v{row - 14}q0 4 -4 4H{left}z" if end - left > 6 else f"M{left} {y + 3}H{end:.1f}v{row - 6}H{left}z"
        out.append(f'<text x="{left - 10}" y="{y + 17}" font-size="13" fill="{INK}" text-anchor="end">{escape(a["model"])}</text>')
        out.append(f'<path d="{bar}" fill="{BLUE}"/>')
        low, high = x(a["low_95"]), x(a["high_95"])
        out.append(f'<path d="M{low:.1f} {y + 12.5}H{high:.1f}M{low:.1f} {y + 9}v7M{high:.1f} {y + 9}v7" stroke="{INK}" stroke-width="1.2" fill="none"/>')
        out.append(f'<text x="{max(end, high) + 7:.1f}" y="{y + 17}" font-size="12" fill="{INK}">{a["waited_for_nothing"]:.1%}</text>')
        out.append(f'<text x="{width - 24}" y="{y + 17}" font-size="12" fill="{INK}" text-anchor="end">{a["look_ups_per_command"]:.1f}</text>')
    return "\n".join([*out, "</svg>"]) + "\n"


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "rounds.csv"
    numbers = ("calls", "looks", "look_ups", "rounds", "needed", "needed_strict", "sent", "sent_needed", "broken")
    if not source.is_file():
        sys.exit(f"there is no file {source}")
    with open(source, newline="", encoding="utf-8") as lines:
        rows = [{**r, **{f: int(r[f]) for f in numbers}} for r in csv.DictReader(lines)]
    empty = [r for r in rows if not r["rounds"]]
    rows = [r for r in rows if r["rounds"]]
    by_agent = agents(rows)
    waits = sorted(share([r]) for r in rows)
    built_on, held_out = ([r for r in rows if (r["scaffold"] == NEWEST) == newest] for newest in (True, False))
    result = {
        "runs": len(rows),
        "runs_without_a_call": len(empty),
        "agents": len(by_agent),
        "tasks": len({r["task"] for r in rows}),
        "rounds": sum(r["rounds"] for r in rows),
        "rounds_needed": sum(r["needed"] for r in rows),
        "waited_for_nothing": round(share(rows), 3),
        "waited_for_nothing_95": range_95(rows, share),
        "waited_for_nothing_95_when_agents_are_drawn": range_95(rows, share, "agent"),
        "waited_for_nothing_in_the_part_that_the_rules_were_built_on": round(share(built_on), 3),
        "waited_for_nothing_in_the_part_that_the_rules_never_saw": round(share(held_out), 3),
        "waited_for_nothing_if_the_next_page_has_to_wait": round(share(rows, needed="needed_strict"), 3),
        "rounds_with_a_broken_call": sum(r["broken"] for r in rows),
        "less_text_sent": round(share(rows, "sent", "sent_needed"), 3),
        "less_text_sent_95": range_95(rows, lambda r: share(r, "sent", "sent_needed")),
        "median_run": round(statistics.median(waits), 3),
        "a_quarter_of_the_runs_has_at_least": round(waits[len(waits) * 3 // 4], 3),
        "lowest_agent": [by_agent[0]["agent"], by_agent[0]["waited_for_nothing"]],
        "highest_agent": [by_agent[-1]["agent"], by_agent[-1]["waited_for_nothing"]],
    }
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "summary.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    with open(ROOT / "results" / "by_agent.csv", "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, by_agent[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(by_agent)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "agents.svg").write_text(chart([a for a in by_agent if a["scaffold"] == NEWEST]), encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
