"""Breaks one rule after the other and checks that a test notices it.

    python tests/break_it.py

Works on a copy in a temporary folder. The real files are never touched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# file, text that must be there exactly once, broken text
BREAKS = [
    # needs.py: which answer did a step need?
    ("needs.py", "names_in(fresh_text) - self.names.keys()", "names_in(text)"),
    ("needs.py", "memory.add(run.task, TASK)", "pass"),
    ("needs.py", "for word in words_in(written):", "for word in ():"),
    ("needs.py", "for word in words_in(written):", "for word in words_in(name):"),
    ("needs.py", "if name in names), OWN)", "if False), OWN)"),
    ("needs.py", "for source, names in self.lists if", "for source, names in reversed(self.lists) if"),
    ("needs.py", "(NUMBER if n.isdigit() else SHORTEST)", "SHORTEST and not n.isdigit()"),
    ("needs.py", "(NUMBER if n.isdigit() else SHORTEST)", "SHORTEST"),
    ("needs.py", 'NAME = re.compile(r"[^\\W\\d]\\w*")', 'NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")'),
    ("needs.py", 'TOKEN = re.compile(r"\\w(?:[\\w.\\-]*\\w)?")', 'TOKEN = re.compile(r"[A-Za-z0-9_](?:[A-Za-z0-9_.\\-]*[A-Za-z0-9_])?")'),
    ("needs.py", "commands = [program(part.words) for part in split(line)]", "commands = [part.words for part in split(line)]"),
    ("needs.py", "return {n.lower() for n in names_as_written(text)}", "return names_as_written(text)"),
    ("needs.py", r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|", "[A-Za-z]+|"),
    ("needs.py", r"|[^\W\d_A-Za-z]+", ""),
    ("needs.py", "return {w.lower() for name", "return {w for name"),
    ("needs.py", "return {t.lower() for t in tokens_in(text) if", "return {t for t in tokens_in(text) if"),
    ("needs.py", "shown.setdefault(name.lower(), set())", "shown.setdefault(name, set())"),
    ("needs.py", "asked = places(call)", "asked = []"),
    ("needs.py", "source = previous[-1].number", "source = 0"),
    ("needs.py", "source = previous[-1].number", "source = previous[0].number"),
    ("needs.py", "if any(first <= line <= last for", "if any(False for"),
    ("needs.py", "<= NEXT_PAGE for", "<= 1 for"),
    ("needs.py", 'number["limit"] - 1 if', 'number["limit"] if'),
    ("needs.py", "<= NEXT_PAGE for", "<= 3 for"),
    ("needs.py", "return max(about, default=None)", "return min(about, default=None)"),
    (
        "needs.py",
        "    for name in asked:\n        shown[name] |= bare",
        "    for name in shown:\n        shown[name] |= bare | {int(n) for _, n in NAMED_LINE.findall(call.answer)}",
    ),
    ("needs.py", "files = files_in(part) or files", "files = files_in(part)"),
    ("needs.py", "(?:>=?|==)", "(?:>=)"),
    ("needs.py", 'if part.startswith("sed "):', "if False:"),
    ("needs.py", 'if part.startswith("sed "):', "if True:"),
    ("needs.py", '"line_start", ', ""),
    ("needs.py", '"line_end", ', ""),
    ("needs.py", "or isinstance(v, str) and v.isdecimal() and len(v) < 10", ""),
    ("needs.py", r"|[ \t]+\S)|^@@", ")|^@@"),
    ("needs.py", "(?:[:(]|-(?=", "(?:[:]|-(?="),
    ("needs.py", "if before.failed or nothing_found(before.answer):", "if before.failed:"),
    ("needs.py", "if before.failed or nothing_found(before.answer):", "if nothing_found(before.answer):"),
    ("needs.py", "if before.failed or nothing_found(before.answer):", "if before.failed or nothing_found(before.shown):"),
    ("needs.py", "return all(ERROR.search(line) for line in lines) or bool(", "return bool("),
    ("needs.py", "return all(ERROR.search(line) for line in lines) or bool(", "return any(ERROR.search(line) for line in lines) or bool("),
    ("needs.py", "if not strict and any(", "if any("),
    ("needs.py", "NOTHING_FOUND.fullmatch(answer.strip())", "NOTHING_FOUND.fullmatch(answer)"),
    ("needs.py", 'commands = [program(piece.split()) for piece in re.split(r"[;&|\\n()]+", line)]', "commands = []"),
    ("needs.py", 'ENDING = re.compile(r"\\w\\.[A-Za-z]\\w{0,9}$")', 'ENDING = re.compile(r"\\w\\.[A-Za-z]\\w{0,3}$")'),
    ("needs.py", "found[self.names[name]].add(name)\n                continue", "found[self.names[name]].add(name)"),
    ("needs.py", "    asked = files_in(call.words)", "    asked = files_in(call.text)"),
    ("needs.py", r"\(?no (content|output)\)?.*|0 matches.*", "zzz"),
    ("needs.py", "for before in previous:", "for before in previous[-1:]:"),
    ("needs.py", "if last_folder and went and not ABSOLUTE.match(went[0]):", "if False:"),
    ("needs.py", "if last_folder and went and not ABSOLUTE.match(went[0]):", "if last_folder and went:"),
    ("needs.py", "for source in result[last_folder] if same_message else [last_folder]:", "for source in [last_folder]:"),
    ("needs.py", "last_folder = call.number", "last_folder = last_folder or call.number"),
    ("needs.py", 'if words[0] in ("cd", "pushd", "popd")]', 'if words[0] == "cd"]'),
    ("needs.py", 'return went if commands and commands[0][0] == "cd" else ["", *went]', "return went"),
    ("needs.py", "if waiting and waiting[-1].turn != call.turn:", "if waiting:"),
    ("needs.py", "        memory.add(call.words, OWN)", "        pass"),
    ("needs.py", "for text in told.pop(after, []):\n                memory.add(text, TASK)", "for text in told.pop(after, []):\n                pass"),
    ("needs.py", "for text in said.pop(after, []):\n                memory.add(text, OWN)", "for text in said.pop(after, []):\n                pass"),
    # squeeze.py: the earliest round of every step
    ("squeeze.py", "level = max(answers + 1, wall + 1, wall_here)", "level = max(wall + 1, wall_here)"),
    ("squeeze.py", "level = max(answers + 1, wall + 1, wall_here)", "level = max(answers + 1, wall_here)"),
    ("squeeze.py", "level = max(answers + 1, wall + 1, wall_here)", "level = max(answers + 1, wall + 1)"),
    ("squeeze.py", "level = wall_here = top + 1", "level = wall_here = wall + 1"),
    ("squeeze.py", "level = wall_here = top + 1", "level = top + 1"),
    ("squeeze.py", "turn, top, wall = call.turn, max(top, top_here), max(wall, wall_here)", "turn, top, wall = call.turn, max(top, top_here), wall_here"),
    ("squeeze.py", "if call.number - 1 in spoken:", "if False:"),
    ("squeeze.py", "added[round_of[call.number] + 1]", "added[round_of[call.number]]"),
    ("squeeze.py", "if call.looks and was[partner] < was[call.number]:", "if call.looks:"),
    ("squeeze.py", "len(call.text) + len(call.shown)", "len(call.text) + len(call.answer)"),
    # shell.py: does this line only look?
    ("shell.py", 'od hexdump seq exit"', 'od hexdump seq sleep exit"'),
    ("shell.py", '"tail": lambda args: not _has(args, "fF", "--f"),', '"tail": lambda args: True,'),
    ("shell.py", '"cat head grep', '"make tox npm npx kill chmod cat head grep'),
    ("shell.py", "merge-base name-rev", "merge-base name-rev add commit reset apply merge"),
    ("shell.py", 'return all(a in ("-a"', 'return any(a in ("-a"'),
    ("shell.py", 'HARMLESS_TARGETS = {"/dev/null",', 'HARMLESS_TARGETS = {"", "/tmp/x", "out.txt", "/dev/null",'),
    ("shell.py", """follower if follower in '"\\\\$`' else""", """follower if follower == '"' else"""),
    ("shell.py", '"echo", "printf", "true"', '"echo", "true"'),
    ("shell.py", "set(p.writes) <= HARMLESS_TARGETS", "True"),
    ("shell.py", "if FIND_CHANGES & set(args):", 'if "-delete" in args:'),
    ("shell.py", "todo += _started_by_find(args)", "pass"),
    ("shell.py", 'raise Unclear("work in the background")', "end_part()"),
    ("shell.py", 'raise Unclear("text block")', "i += 2"),
    ("shell.py", 'elif c == "#" and word is None:', "elif False:"),
    ("shell.py", 'elif c == "#" and word is None:', 'elif c == "#":'),
    ("shell.py", '(?=[\\s;|&<>()]|$)")', '")'),
    ("shell.py", r"|\$'|\$\{(?!\w+\})", ""),
    ("shell.py", 'SYSTEM_FOLDER.sub("", words[0])', 'words[0].rpartition("/")[2]'),
    ("shell.py", "if any(RISKY.match(w) for w in whole[: len(whole) - len(words)]):", "if False:"),
    ("shell.py", "                if RISKY.match(args[0]):\n                    return False\n", ""),
    ("shell.py", "return False  # -i, -f and everything unknown", "continue"),
    ("shell.py", "all(map(_harmless_sed, scripts or others[:1]))", "True"),
    ("shell.py", r"\1[gpIiMm\d]*)", r"\1[a-zA-Z\d]*)"),
    ("shell.py", r"system|getline|[>@]|(?<!\|)\|(?!\|)", "system"),
    ("shell.py", 'not args or args[0].startswith("-")', "not args"),
    ("shell.py", '-c" and GIT_SETTING.fullmatch("".join(args[1:2]))', '-c"'),
    ("shell.py", 'return not more or more[0] in ("-l", "--list")', "return True"),
    ("shell.py", 'return more in ([], ["-v"]) or more[0] in ("show", "get-url")', "return True"),
    ("shell.py", r"|#[^\n]*|", "|"),
    ("shell.py", '[*args, "x", "x"] if name == "xargs" else args', "args"),
    ("shell.py", "if parts and not any(program(p.words) for p in parts):", "if False:"),
    ("shell.py", 'return more[:1] in (["list"], ["show"]) and not _has(more, "", "--ou", "--ext")', 'return more[:1] in (["list"], ["show"])'),
    ("shell.py", 'return more[:1] in (["list"], ["show"]) and', "return"),
    ("shell.py", 'return verb in GIT_READERS and not _has(more, "", "--ou", "--ext")', "return verb in GIT_READERS"),
    ("shell.py", '"sort": lambda args: not _has(args, "o", "--o", "--com"),', '"sort": lambda args: "-o" not in args,'),
    ("shell.py", '"uniq": _one_file,', '"uniq": lambda args: True,'),
    ("shell.py", 'args[:1] in (["list"], ["show"], ["freeze"]) and', ""),
    ("shell.py", "for p in split(line) if not p.piped]", "for p in split(line)]"),
    # runs.py: reading the files
    ("runs.py", 'call.failed = event.get("exit_code") not in (None, 0) or event.get("status") not in (None, "success")', "pass"),
    ("runs.py", "turn, waiting = turn + waiting, False", "turn, waiting = turn + 1, False"),
    ("runs.py", "elif not run.task:\n                run.task = ", "else:\n                run.task += "),
    ("runs.py", 'if isinstance(row, dict) and row.get("type") == "attachment" and', "if False and"),
    ("runs.py", '"isMeta": "prompt" not in extra', '"isMeta": True'),
    ("runs.py", 'm[0] if WINDOWS_PATH.search(m[0]) else ESCAPE.sub(" ", m[0])', "m[0]"),
    ("runs.py", 'm[0] if WINDOWS_PATH.search(m[0]) else ESCAPE.sub(" ", m[0])', 'ESCAPE.sub(" ", m[0])'),
    (
        "runs.py",
        'm[0] if WINDOWS_PATH.search(m[0]) else ESCAPE.sub(" ", m[0]), self.text)',
        'm[0], self.text) if ":\\" in self.text else ESCAPE.sub(" ", self.text)',
    ),
    ("runs.py", 'run.said.append((len(run.calls), _flat(event.get("content"))))', 'run.said.append((max(len(run.calls) - 1, 0), _flat(event.get("content"))))'),
    ("runs.py", "run.said.append((len(run.calls), words))", "run.said.append((max(len(run.calls) - 1, 0), words))"),
    ("runs.py", 'run.calls[-1].added += "\\n" * bool(run.calls[-1].added) + words', "run.calls[-1].added += words"),
    ("runs.py", 'line = line[-1] if line else ""', 'line = " ".join(line)'),
    ("runs.py", 'elif kind == "tool_result" and _flat(', 'elif kind == "tool_result" and not (speaker := None) and _flat('),
    ("runs.py", 'return f"{self.answer}\\n{self.added}" if self.added else self.answer', "return self.answer"),
    ("runs.py", "if this_message != speaker:", "if True:"),
    ("runs.py", '    "open",\n', ""),
    ("runs.py", 'if k != "description")', ")"),
    ("runs.py", 'kind == "text" and (run.calls or run.task or', 'kind == "text" and (run.calls or'),
    ("runs.py", 'return [r for r in rows if not r.get("isSidechain")] or rows, skipped', "return rows, skipped"),
    ("runs.py", 'if tool.lower() == "powershell" and "\\\\" in line:', "if False:"),
    ("runs.py", "json.loads(line) if line.strip() else None", "json.loads(line)"),
    # page.py and the command line
    ("page.py", '"BEFORE": tight.before,', '"BEFORE": tight.after,'),
    ("page.py", "100 * (1 - sent_tight / max(sent, 1))", "100 * (sent_tight / max(sent, 1))"),
    ("page.py", '"now": tight.round_of[c.number],', '"now": was[c.number],'),
    ("page.py", '.replace("<", "\\\\u003c")', ""),
    ("page.py", "if m[1] in raw else escape(str(values[m[1]]))", ""),
    ("page.py", "{escape(plain(run.model))}, a recorded run", "{run.model}, a recorded run"),
    ("__main__.py", "100 * (1 - needed / sent)", "100 * (needed / sent)"),
    ("__main__.py", "(OSError, ValueError, RecursionError)", "(OSError, ValueError)"),
    ("__main__.py", "{plain(run.model)}", "{run.model}"),
    ("__main__.py", "return Path(text).expanduser()", "return Path(text)"),
    ("__main__.py", "path.parent.mkdir(parents=True, exist_ok=True)", "pass"),
    ("__main__.py", 'stream.reconfigure(errors="replace")', "pass"),
    # the programs behind the numbers
    ("../measure/readers/score.py", 'return word if count >= 2 else "unclear"', "return word"),
    ("../measure/readers/score.py", "for r in t]) for _ in range(draws))", "for r in t[:1]]) for _ in range(draws))"),
    ("../measure/one_by_one/score.py", "    if left:\n", "    if False:\n"),
    ("../measure/count.py", "hashlib.sha256(str(each).encode() + ", "hashlib.sha256("),
    ("../measure/count.py", 'if run["scaffold"].startswith("swelike"):', "if True:"),
    ("../measure/count.py", '"rounds": tight.before + len(broken),', '"rounds": tight.before,'),
    ("../measure/count.py", "squeeze(run, strict=True).after", "tight.after"),
    ("../measure/count.py", "sent_by_broken = sum(known[calls] for calls in broken)", "sent_by_broken = 0"),
]


def tests_fail(folder: Path, *choice: str) -> bool:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    command = [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *choice]
    done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode not in (0, 1):
        sys.exit(f"the tests did not run:\n{done.stdout}{done.stderr}")
    return done.returncode == 1


def main() -> int:
    unnoticed = []
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", ".venv", "data", "__pycache__", "*.html.tmp"))
        if tests_fail(copy):
            sys.exit("the tests fail before anything is broken")
        for number, (name, good, bad) in enumerate(BREAKS, 1):
            path = copy / "wait_for_nothing" / name
            text = path.read_text(encoding="utf-8")
            if text.count(good) != 1:
                sys.exit(f"break {number}: this text is in {name} {text.count(good)} times: {good}")
            path.write_text(text.replace(good, bad), encoding="utf-8", newline="\n")
            slow = "tests/test_measure.py"  # only this file tests the measuring programs, and it tests nothing else
            noticed = tests_fail(copy, slow if "measure" in name else f"--ignore={slow}")
            path.write_text(text, encoding="utf-8", newline="\n")
            print(f"{number:>2} {'noticed' if noticed else 'NOT NOTICED'}  {name}: {good.splitlines()[0].strip()[:90]}", flush=True)
            if not noticed:
                unnoticed.append(number)
    print(f"{len(BREAKS) - len(unnoticed)} of {len(BREAKS)} broken versions were noticed")
    return bool(unnoticed)


if __name__ == "__main__":
    sys.exit(main())
