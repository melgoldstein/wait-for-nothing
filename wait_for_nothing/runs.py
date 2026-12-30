"""Reads recorded agent runs and brings them into one simple form."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .shell import only_looks

LOOK_TOOLS = {
    "read",
    "grep",
    "glob",
    "ls",
    "list",
    "search",
    "open",
    "view",
    "notebookread",
    "codebase_search",
    "file_search",
    "list_dir",
    "websearch",
    "webfetch",
}
SHELL_TOOLS = {"bash", "bash_terminal", "shell", "powershell", "terminal", "run_terminal_cmd"}


ESCAPE = re.compile(r"\\[bBwWsSdDnrt](?=\w)")
WINDOWS_PATH = re.compile(r"""\b[A-Za-z]:\\|(?:^|["'=])\.{1,2}\\""")  # in C:\repo\new the \n is no escape


@dataclass
class Call:
    number: int  # 1, 2, 3 ... in the order of the run
    turn: int  # the message of the model that asked for it
    tool: str
    input: dict
    answer: str = ""
    failed: bool = False
    looks: bool = False  # True: it only reads
    added: str = ""  # what Claude Code wrote below the answer, for example the text of a skill

    @property
    def text(self) -> str:
        """Everything the model wrote for this call, without the free description."""
        return "\n".join(_flat(v) for k, v in self.input.items() if k != "description")

    @property
    def words(self) -> str:
        r"""The same text for finding names. In a search pattern such as \bname\b or def\sname the name is name."""
        return re.sub(r"\S+", lambda m: m[0] if WINDOWS_PATH.search(m[0]) else ESCAPE.sub(" ", m[0]), self.text)

    @property
    def shown(self) -> str:
        """Everything that the model saw after this call."""
        return f"{self.answer}\n{self.added}" if self.added else self.answer


@dataclass
class Run:
    name: str
    model: str
    task: str = ""
    calls: list[Call] = field(default_factory=list)
    said: list[tuple[int, str]] = field(default_factory=list)  # (after call number, words of the model)
    told: list[tuple[int, str]] = field(default_factory=list)  # (after call number, later words of a person)
    skipped: int = 0  # lines of the file that could not be read

    @property
    def turns(self) -> int:
        return len({c.turn for c in self.calls})


def _flat(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_flat(v) for v in value)
    if isinstance(value, dict):
        return "\n".join(_flat(v) for v in value.values())
    return "" if value is None else str(value)


def _content(messages) -> str:
    return "\n".join(_flat(m.get("content")) for m in messages or [])


def command_of(tool: str, given: dict) -> str | None:
    """The shell line of a call, or None when the tool is not a shell."""
    if tool.lower() not in SHELL_TOOLS:
        return None
    line = given.get("command", given.get("cmd", ""))
    if isinstance(line, list):  # ["bash", "-lc", "ls"]
        line = line[-1] if line else ""
    return str(line)


def _looks(tool: str, given: dict) -> bool:
    line = command_of(tool, given)
    if line is None:
        return tool.lower() in LOOK_TOOLS
    if tool.lower() == "powershell" and "\\" in line:  # there it is a plain letter, for the reader of shell lines it is not
        return False
    return only_looks(line)


def _call(number: int, turn: int, tool: str, given) -> Call:
    given = given if isinstance(given, dict) else {"input": given}
    return Call(number, turn, tool, given, looks=_looks(tool, given))


def from_swe_rebench(record: dict) -> Run:
    """One record of nebius/SWE-rebench-leaderboard-trajectories (its `trajectory` column, parsed)."""
    person = record.get("participant") or {}
    run = Run(record["trajectory_id"], str(person.get("model") or person.get("key") or "unknown"))
    run.task = _content(record.get("prompts"))
    by_id: dict[str, Call] = {}
    turn, waiting = 0, True  # waiting: the next call starts a new message
    for event in record["events"]:
        kind = event["type"]
        if kind == "prompt":  # at the start it repeats the prompts of the record
            if run.calls:
                run.told.append((len(run.calls), _content(event.get("messages"))))
            elif not run.task:
                run.task = _content(event.get("messages"))
        elif kind in ("assistant_message", "assistant_analysis"):
            run.said.append((len(run.calls), _flat(event.get("content"))))
        elif kind == "tool_call":
            turn, waiting = turn + waiting, False
            call = _call(len(run.calls) + 1, turn, str(event.get("tool")), event.get("input") or {})
            run.calls.append(call)
            by_id[event.get("tool_call_id")] = call
        elif kind == "tool_result":
            waiting = True
            call = by_id.get(event.get("tool_call_id"))
            if call:
                call.answer = _flat(event.get("content"))
                call.failed = event.get("exit_code") not in (None, 0) or event.get("status") not in (None, "success")
    return run


def from_claude_code(text: str, name: str = "session") -> Run:
    """The text of a session file of Claude Code (one JSON object per line)."""
    run = Run(name, "unknown")
    rows, run.skipped = _main_rows(text)
    by_id: dict[str, Call] = {}
    turn, speaker = 0, None
    for row in rows:
        message, person = row["message"], row["type"] == "user"
        this_message = message.get("id") or object()  # one message can stand on several lines
        for block in _blocks(message.get("content")):
            kind, words = block.get("type"), _flat(block.get("text"))
            if kind == "text" and not person:
                run.said.append((len(run.calls), words))
            elif kind == "text" and row.get("isMeta") and run.calls:
                run.calls[-1].added += "\n" * bool(run.calls[-1].added) + words
            elif kind == "text" and (run.calls or run.task or row.get("isMeta")):
                run.told.append((len(run.calls), words))
            elif kind == "text":
                run.task = words
            elif kind == "tool_use" and not person:
                run.model = _flat(message.get("model")) or run.model
                if this_message != speaker:
                    turn, speaker = turn + 1, this_message
                call = _call(len(run.calls) + 1, turn, _flat(block.get("name")), block.get("input") or {})
                run.calls.append(call)
                by_id[_flat(block.get("id"))] = call
            elif kind == "tool_result" and _flat(block.get("tool_use_id")) in by_id:
                call = by_id[_flat(block.get("tool_use_id"))]
                # a picture is an answer without names: [image]
                call.answer = "\n".join(_flat(b["text"]) if "text" in b else f"[{_flat(b.get('type'))}]" for b in _blocks(block.get("content")))
                call.failed = bool(block.get("is_error"))
    return run


def _main_rows(text: str) -> tuple[list[dict], int]:
    """The messages of the agent itself, and the number of lines that are no JSON (the last one of a session that still runs)."""
    rows, skipped = [], 0
    for line in text.lstrip("\ufeff").split("\n"):
        try:
            row = json.loads(line) if line.strip() else None
        except (ValueError, RecursionError):
            skipped += 1
            continue
        if isinstance(row, dict) and row.get("type") == "attachment" and isinstance(row.get("attachment"), dict):
            extra = row["attachment"]  # a message that came while the agent worked, or something that Claude Code added
            row = {**row, "type": "user", "isMeta": "prompt" not in extra, "message": {"content": _flat(extra.get("prompt", extra))}}
        if isinstance(row, dict) and row.get("type") in ("user", "assistant") and isinstance(row.get("message"), dict):
            rows.append(row)
    # a helper that the agent started is a run of its own, unless the file holds only that helper
    return [r for r in rows if not r.get("isSidechain")] or rows, skipped


def _blocks(content) -> list[dict]:
    """The content of a message as a list of blocks. Plain text is one block."""
    parts = content if isinstance(content, list) else [content]
    return [{"type": "text", "text": p} if isinstance(p, str) else p for p in parts if isinstance(p, (str, dict)) and p]
