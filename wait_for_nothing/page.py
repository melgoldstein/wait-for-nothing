"""Draws a run as a staircase and lets it fall to the rounds that it needed.

One row per call, one column per round. picture() makes the drawing alone (for
the README, it moves by itself). page() adds a button, the reasons and a table.
"""

from __future__ import annotations

import json
import re
from html import escape
from importlib.resources import files

from .runs import Call, Run, command_of
from .squeeze import Squeezed, recorded_rounds, text_sent

ROW, TOP, LEFT, LABEL = 15, 58, 14, 330


def plain(text: str) -> str:
    """In one line and without signs that a picture file must not hold."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def short(call: Call, length: int = 52) -> str:
    """One readable line for a call."""
    line = command_of(call.tool, call.input)
    if line is None:
        parts = [str(v) for k, v in call.input.items() if k in ("file_path", "path", "pattern", "query") and v]
        line = f"{call.tool.lower()} " + " ".join(parts)
    line = plain(line)
    return line if len(line) <= length else line[: length - 1] + "…"


def picture(run: Run, tight: Squeezed, moving: bool = True, width: int = 900) -> str:
    was = recorded_rounds(run)
    column = min(22.0, (width - 2 * LEFT - LABEL) / max(tight.before, 1))
    height = TOP + ROW * len(run.calls) + 34
    x = lambda r: LEFT + (r - 1) * column  # noqa: E731
    y = lambda k: TOP + (k - 1) * ROW  # noqa: E731
    bar = max(column - 2, 2)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" class="run{" moving" if moving else ""}" '
        f'role="img" aria-label="{tight.before} rounds were used, {tight.after} were needed" font-family="system-ui, sans-serif">',
        f"<style>{_style(moving)}</style>",
        f'<rect class="paper" width="{width}" height="{height}" rx="8"/>',
        f'<text class="head was" x="{LEFT}" y="26">{tight.before} rounds, one after another</text>',
        f'<text class="head now" x="{LEFT}" y="26">{tight.after} rounds were needed, {tight.for_nothing} waited for nothing</text>',
    ]
    for r in range(1, tight.before + 1):
        if r == 1 or r % 5 == 0:
            out.append(f'<text class="tick" x="{x(r) + bar / 2:.1f}" y="{TOP - 8}">{r}</text>')
        out.append(f'<line class="grid" x1="{x(r) - 1:.1f}" x2="{x(r) - 1:.1f}" y1="{TOP - 3}" y2="{height - 28}"/>')
    edge = x(tight.after + 1) - 1
    out.append(f'<rect class="saved" x="{edge:.1f}" y="{TOP - 3}" width="{x(tight.before + 1) - 1 - edge:.1f}" height="{height - 25 - TOP}"/>')
    for call in run.calls:
        k, old, new = call.number, was[call.number], tight.round_of[call.number]
        kind = "look" if call.looks else "change"
        shift = (new - old) * column
        out.append(
            f'<g class="call {kind}" data-call="{k}" tabindex="-1">'
            f'<rect class="hit" x="0" y="{y(k)}" width="{width}" height="{ROW}"/>'
            f'<rect class="ghost" x="{x(old):.1f}" y="{y(k) + 2}" width="{bar:.1f}" height="{ROW - 4}" rx="2"/>'
            f'<rect class="block" x="{x(old):.1f}" y="{y(k) + 2}" width="{bar:.1f}" height="{ROW - 4}" rx="2" style="--d:{shift:.1f}px;--n:{k}"/>'
            f'<text class="line" x="{width - LABEL + 6}" y="{y(k) + ROW - 4}">{escape(short(call))}</text></g>'
        )
    foot = height - 9
    out.append(
        f'<rect class="key look" x="{LEFT}" y="{foot - 9}" width="10" height="10" rx="2"/>'
        f'<text class="note" x="{LEFT + 15}" y="{foot}">look-up</text>'
        f'<rect class="key change" x="{LEFT + 74}" y="{foot - 9}" width="10" height="10" rx="2"/>'
        f'<text class="note" x="{LEFT + 89}" y="{foot}">change, test or anything unknown</text>'
        f'<text class="note" x="{width - LABEL + 6}" y="{foot}">{escape(plain(run.model))}, a recorded run</text></svg>'
    )
    return "\n".join(out)


def _style(moving: bool) -> str:
    base = """
.paper{fill:#fff}.head{font-size:17px;font-weight:600;fill:#191919}.tick,.note{font-size:10.5px;fill:#666}.tick{text-anchor:middle}
.grid{stroke:#e7e7e7}.line{font:9.5px ui-monospace,Consolas,monospace;fill:#666}.hit{fill:transparent}
.look .block,.key.look{fill:#257de0}.change .block,.key.change{fill:#f47230}.ghost{fill:none;stroke:#c2c2c2;opacity:0}.saved{fill:#efefef;opacity:0}
"""
    if not moving:
        return (
            base
            + """
.block{transition:transform .9s cubic-bezier(.4,0,.2,1);transition-delay:calc(var(--n)*9ms)}
.now{opacity:0}.tight .now{opacity:1}.tight .was{opacity:0}
.tight .block{transform:translateX(var(--d))}.tight .ghost{opacity:1}.tight .saved{opacity:1}
.call.on .hit{fill:#257de01a}.call.need .hit{fill:#f2a60040}.call{cursor:pointer;outline:none}"""
        )
    return (
        base
        + """
.block{animation:fall 9s cubic-bezier(.5,0,.2,1) infinite;animation-delay:calc(var(--n)*12ms)}
.ghost,.saved,.now{animation:show 9s linear infinite}.was{animation:hide 9s linear infinite}
@keyframes fall{0%,22%{transform:none}36%,92%{transform:translateX(var(--d))}100%{transform:none}}
@keyframes show{0%,28%{opacity:0}35%,91%{opacity:1}95%,100%{opacity:0}}
@keyframes hide{0%,22%{opacity:1}27%,96%{opacity:0}100%{opacity:1}}
@media (prefers-reduced-motion:reduce){.block{animation:none;transform:translateX(var(--d))}
.ghost,.saved,.now{animation:none;opacity:1}.was{animation:none;opacity:0}}"""
    )


def page(run: Run, tight: Squeezed) -> str:
    was = recorded_rounds(run)
    calls = [
        {
            "n": c.number,
            "tool": c.tool,
            "kind": "look-up" if c.looks else "change",
            "text": command_of(c.tool, c.input) or "\n".join(f"{k}: {v}" for k, v in c.input.items()),
            "answer": c.shown[:900],
            "was": was[c.number],
            "now": tight.round_of[c.number],
            "needs": {str(n): sorted(why)[:8] for n, why in sorted(tight.needed[c.number].items())},
        }
        for c in run.calls
    ]
    sent, sent_tight = text_sent(run, was), text_sent(run, tight.round_of)
    looks = sum(c.looks for c in run.calls)
    values = {
        "TITLE": f"{tight.before} rounds used, {tight.after} needed",
        "BEFORE": tight.before,
        "AFTER": tight.after,
        "NOTHING": tight.for_nothing,
        "SHARE": f"{100 * tight.for_nothing / max(tight.before, 1):.0f}%",
        "SENT": f"{100 * (1 - sent_tight / max(sent, 1)):.0f}%",
        "CALLS": f"{len(run.calls)} calls, {looks} of them only looked",
        "MODEL": run.model,
        "TASK": run.task.strip()[:1200],
        "PICTURE": picture(run, tight, moving=False, width=1040),
        "DATA": json.dumps(calls, ensure_ascii=False).replace("<", "\\u003c"),
    }
    template = files(__package__).joinpath("page.html").read_text(encoding="utf-8")
    raw = ("PICTURE", "DATA")  # they are escaped already
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m[1]]) if m[1] in raw else escape(str(values[m[1]])), template)
