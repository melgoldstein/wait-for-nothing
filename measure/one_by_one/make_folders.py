"""Makes one folder per run: the source code of the project and nothing else.

    python measure/one_by_one/make_folders.py TREES OUT 1     (or 2 for the second try)

TREES/<task>/ is the project at the commit before the change (`base` in issues.json), without its git history.
OUT/tasks.json holds the text that each run gets.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

TASK = """Work only in your folder. Do not use the internet, a browser or a connected service.
Your folder: {folder}
It holds the source code of a project, as it was before somebody solved the issue below. Find out which existing Python source files have to change to solve it. Tests, documentation and examples do not count. Only look, change nothing in the project.
When you know it, write the file answer.json into your folder, in this form: {{"files": ["path/one.py"]}}. Name at most three paths, the most important one first. Then answer with the single word done.{simple}{extra}

THE ISSUE
{issue}"""  # noqa: E501
SIMPLE = "\nEvery tool call holds one simple look-up: one file or one search. Never put several look-ups into one call, for example with ; or && or a loop."
ONE = "\nSend exactly one tool call in each message, and wait for its answer before you send the next one."
RUNS = 3


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("trees", type=Path)
    args.add_argument("out", type=Path)
    args.add_argument("which", type=int, choices=[1, 2])
    given = args.parse_args()
    trees, out, which = given.trees, given.out.resolve(), given.which
    issues = json.loads(Path(__file__).with_name("issues.json").read_text(encoding="utf-8"))
    tasks = {}
    for number, issue in enumerate(issues, 1):
        if issue["try"] != which:
            continue
        for arm, extra in (("one", ONE), ("free", "")):
            for run in range(1, RUNS + 1):
                name = f"{arm}_{number:02d}_{run}"
                folder = out / name
                # links instead of copies: the runs only read, and we check afterwards that no file has changed
                shutil.copytree(trees / issue["task"], folder, copy_function=os.link)
                tasks[name] = TASK.format(folder=folder.as_posix(), simple=SIMPLE if which == 2 else "", extra=extra, issue=issue["text"])
    (out / "tasks.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(tasks), "folders in", out)


if __name__ == "__main__":
    main()
