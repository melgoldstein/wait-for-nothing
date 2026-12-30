"""python -m wait_for_nothing [SESSION.jsonl]"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from importlib.resources import files
from pathlib import Path

from .page import page, picture, plain, short
from .runs import Run, from_claude_code, from_swe_rebench
from .squeeze import Squeezed, early, recorded_rounds, squeeze, text_sent


def summary(run: Run, tight: Squeezed) -> str:
    was = recorded_rounds(run)
    sent, needed = text_sent(run, was), text_sent(run, tight.round_of)
    were = "was" if tight.after == 1 else "were"
    lines = [f"{plain(run.model)}: {len(run.calls)} calls in {tight.before} rounds. {tight.after} {were} needed, {tight.for_nothing} waited for nothing."]
    if tight.for_nothing:
        lines.append(f"Without them, {100 * (1 - needed / sent):.0f}% less text goes to the model. The first of them:")
        lines += [f"  round {was[c.number]:>3} could go together with step {partner:>3}: {short(c, 80)}" for c, partner in early(run, tight)[:6]]
    return "\n".join(lines)


def _path(text: str) -> Path:
    return Path(text).expanduser()  # PowerShell hands over ~ as it is


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="replace", newline="\n")


def main(arguments: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # a Windows pipe does not know every letter
    parser = argparse.ArgumentParser(
        prog="wait-for-nothing", description="Shows how many rounds of an agent run waited for an answer that the next step did not use."
    )
    parser.add_argument(
        "session", nargs="?", type=_path, help="a session file of Claude Code (.jsonl). Without it: a recorded run that comes with this project"
    )
    parser.add_argument("--out", type=_path, default=Path("wait-for-nothing.html"), help="where to write the page")
    parser.add_argument("--picture", type=_path, help="also write the moving picture alone (.svg)")
    parser.add_argument("--no-browser", action="store_true", help="write the page, but do not open it")
    given = parser.parse_args(arguments)
    try:
        if given.session:
            run = from_claude_code(given.session.read_text(encoding="utf-8"), given.session.stem)
        else:
            run = from_swe_rebench(json.loads(files(__package__).joinpath("demo-run.json").read_text(encoding="utf-8")))
        tight = squeeze(run)
    except (OSError, ValueError, RecursionError) as problem:
        print(f"cannot read {given.session}: {problem}", file=sys.stderr)
        return 2
    if run.skipped:
        print(f"{run.skipped} line(s) of this file are no JSON and were left out", file=sys.stderr)
    if not run.calls:
        print("this file holds no tool calls", file=sys.stderr)
        return 2
    try:
        _write(given.out, page(run, tight))
        if given.picture:
            _write(given.picture, picture(run, tight))
    except OSError as problem:
        print(f"cannot write {problem.filename}: {problem.strerror}", file=sys.stderr)
        return 2
    print(summary(run, tight))
    print(f"Page: {given.out.resolve()}")
    if not given.no_browser:
        webbrowser.open(given.out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
