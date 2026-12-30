"""Which earlier answers did a call need?

A processor can run two instructions side by side when the second does not use
the result of the first. Here an instruction is a tool call, and its operands
are the names in it. For each name we ask: where could the model know it from?

  * from the task, or from its own head      it did not have to wait
  * first seen in the answer to call 7       it had to wait for call 7

Text is not as clean as registers. So wherever the text leaves a doubt, the
rules decide that the call had to wait (with one exception, the next page):

  * a name that nobody wrote before is looked for inside longer names (find_file
    needs the answer that first showed test_find_file) and is cut into its words
    (test_indexing needs the answer that first showed "indexing")
  * a place in a file (lines 1440 to 1500) needs the first answer that showed a
    line number in there. Without one, the page right after or before an earlier
    place needs nothing (unless that one began at line 1), and any other place
    needs the last answer about this file
  * a call after a failed or empty answer, or one with nothing but errors, is a reaction to it
  * a shell line that does not begin with an absolute cd needs the call that last changed the folder
"""

from __future__ import annotations

import re
from collections import defaultdict

from .runs import Call, Run, command_of
from .shell import Unclear, program, split

TOKEN = re.compile(r"\w(?:[\w.\-]*\w)?")
NAME = re.compile(r"[^\W\d]\w*")
WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[^\W\d_A-Za-z]+")
ENDING = re.compile(r"\w\.[A-Za-z]\w{0,9}$")
PLACE = re.compile(r"(?<![\w.])(\d{1,9})\s*,\s*(?:(\+?)(\d{1,9})|\$)\s*p|-n\s*\+(\d{1,9})|NR\s*(?:>=?|==)\s*(\d{1,9})")  # 440,520p  440,+80p  -n +440  NR>=440
ONE_LINE = re.compile(r"(?<![\w.,:+$])(\d{1,9})\s*p\b")  # sed -n 440p
START_FIELDS = ("offset", "start_line", "line_start", "start", "line_number", "line")
END_FIELDS = ("end_line", "line_end", "end")
NAMED_LINE = re.compile(r"""(?<![\w.\-])([\w.\-]+?\.[A-Za-z]\w{0,9})(?:[:(]|-(?=\d+-)|", line )(\d{1,6})\b""")  # a.py:12  a.py-12-  "a.py", line 12
BARE_LINE = re.compile(r"^[ \t]*(\d{1,6})(?=[:\-\t→]|[ \t]+\S)|^@@ -(\d+)", re.M)  # 12:  12-  @@ -12,7
FAR = 200  # a place without an end reaches this many lines
NEXT_PAGE = 2  # reading on starts at most this many lines from the end of the page before
NOTHING_FOUND = re.compile(
    r"(no (matches|files|results)( were)? found\.?(\s+found 0 total occurrences.*)?|\(?no (content|output)\)?.*|0 matches.*"
    r"|<system-reminder>warning: the file exists but the contents are empty\.?</system-reminder>"
    r"|\(?(bash|command|tool) (completed|ran) with(out| no) output.*)?",
    re.I,
)
ERROR = re.compile(r"^fatal: |(no such file or directory|not found)\.?$", re.I)
SHORTEST = 3  # names with fewer letters say nothing
NUMBER = 5  # a number with so many digits is a name, such as a commit. A shorter one is mostly a line or a count

TASK, OWN = 0, -1


def tokens_in(text: str) -> set[str]:
    return set(TOKEN.findall(text))


def names_as_written(text: str) -> set[str]:
    """All names in a text: whole file names and the plain names inside them."""
    return {n for t in tokens_in(text) for n in (t, *NAME.findall(t)) if len(n) >= (NUMBER if n.isdigit() else SHORTEST)}


def names_in(text: str) -> set[str]:
    return {n.lower() for n in names_as_written(text)}


def words_in(text: str) -> set[str]:
    """The words that names are made of: test_indexing and TestIndexing both give test and indexing."""
    return {w.lower() for name in set(NAME.findall(text)) for w in WORD.findall(name) if len(w) >= SHORTEST}


class Memory:
    """Remembers for every name, every word and every place in a file where it was seen first."""

    def __init__(self) -> None:
        self.tokens: set[str] = set()
        self.names: dict[str, int] = {}
        self.words: dict[str, int] = {}
        self.lists: list[tuple[int, str]] = []  # the new names of each text in one line, oldest first
        self.about: dict[str, set[int]] = defaultdict(set)  # file -> calls that name it, in the call or in its answer
        self.pages: dict[str, list[tuple[int, int]]] = defaultdict(list)  # file -> places that the model asked for
        self.answered: dict[int, Call] = {}
        self.lines: dict[int, dict[str, set[int]]] = {}  # call -> line numbers of each file in its answer

    def add(self, text: str, source: int) -> None:
        fresh = tokens_in(text) - self.tokens
        self.tokens |= fresh
        fresh_text = " ".join(fresh)
        fresh_names = names_in(fresh_text) - self.names.keys()
        self.names.update(dict.fromkeys(fresh_names, source))
        self.lists.append((source, " ".join(fresh_names)))
        for word in words_in(fresh_text):
            self.words.setdefault(word, source)

    def add_answer(self, call: Call) -> None:
        self.add(call.shown, call.number)
        self.answered[call.number] = call
        for name in files_in(call.words) | files_in(call.shown):
            self.about[name].add(call.number)

    def sources(self, text: str) -> dict[int, set[str]]:
        """For each earlier call: the names in this text that its answer showed first."""
        found = defaultdict(set)
        for written in names_as_written(text):
            name = written.lower()
            if name in self.names:
                found[self.names[name]].add(name)
                continue
            found[next((source for source, names in self.lists if name in names), OWN)].add(name)
            for word in words_in(written):
                found[self.words.get(word, OWN)].add(name)
        return {source: names for source, names in found.items() if source > 0}

    def source_of_place(self, files: set[str], first: int, last: int, strict: bool = False) -> int | None:
        """The call whose answer this place in a file needs. None: nothing is known about the file."""
        about = sorted({number for name in files for number in self.about[name]})
        for number in about:
            if number not in self.lines:
                self.lines[number] = lines_shown(self.answered[number])
            if any(first <= line <= last for name in files for line in self.lines[number].get(name, ())):
                return number
        if not strict and any(min(abs(first - end), abs(last - start)) <= NEXT_PAGE for name in files for start, end in self.pages[name]):
            return OWN
        return max(about, default=None)


def places(call: Call) -> list[tuple[set[str], int, int]]:
    """The parts of files that a call asks for: file names, first line, last line. The beginning of a file does not count."""
    line, found = command_of(call.tool, call.input), []
    if line is None:
        view = call.input.get("view_range")
        given = {"start": view[0], "end": view[1]} if isinstance(view, list) and len(view) == 2 else call.input
        number = {k: int(v) for k, v in given.items() if isinstance(v, int) or isinstance(v, str) and v.isdecimal() and len(v) < 10}
        first = next((number[k] for k in START_FIELDS if k in number), 0)
        last = next((number[k] for k in END_FIELDS if k in number), first + (number["limit"] - 1 if number.get("limit") else FAR))
        found.append((files_in(call.words), first, last))
    else:
        try:
            parts = [" ".join(p.words) for p in split(line)]
        except Unclear:
            parts = [line]
        files: set[str] = set()
        for part in parts:  # in "cat -n a.py | sed -n 80,90p" the file stands in the part before
            files = files_in(part) or files
            for first, plus, last, tail, row in PLACE.findall(part):
                start = int(first or tail or row)
                found.append((files, start, start + int(last) if plus else int(last or start + FAR)))
            if part.startswith("sed "):
                found += [(files, int(line), int(line)) for line in ONE_LINE.findall(part)]
    return [(files, first, max(first, last)) for files, first, last in found if first > 1]


def files_in(text: str) -> set[str]:
    """Names that look like files: a dot with a short ending, such as parser.py."""
    return {t.lower() for t in tokens_in(text) if "." in t and ENDING.search(t[-12:])}


def lines_shown(call: Call) -> dict[str, set[int]]:
    """For every file that a call or its answer names: the line numbers that the answer shows."""
    asked = files_in(call.words)
    shown: dict[str, set[int]] = {name: set() for name in asked | files_in(call.shown)}
    for name, number in NAMED_LINE.findall(call.shown):
        shown.setdefault(name.lower(), set()).add(int(number))
    bare = {int(a or b) for a, b in BARE_LINE.findall(call.shown)}
    for name in asked:
        shown[name] |= bare
    return shown


def nothing_found(answer: str) -> bool:
    """An empty answer, or one with nothing but errors: behind "| head" an error does not count as a failure."""
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    return all(ERROR.search(line) for line in lines) or bool(NOTHING_FOUND.fullmatch(answer.strip()))


def folders(line: str) -> list[str]:
    """The folders that a shell line goes to. The first is "" when the line begins with something else than cd."""
    try:
        commands = [program(part.words) for part in split(line)]
    except Unclear:
        commands = [program(piece.split()) for piece in re.split(r"[;&|\n()]+", line)]
    commands = [words for words in commands if words]
    went = [(words[1:] or ["~"])[0] if words[0] == "cd" else "." for words in commands if words[0] in ("cd", "pushd", "popd")]
    return went if commands and commands[0][0] == "cd" else ["", *went]


ABSOLUTE = re.compile(r"[/~]|\$HOME\b|[A-Za-z]:")


def needs(run: Run, strict: bool = False) -> dict[int, dict[int, set[str]]]:
    """{call: {earlier call that it needed: why}}. Only answers that were there in time can count. Strict: the next page has to wait, too."""
    memory = Memory()
    memory.add(run.task, TASK)
    said, told = _by_call(run.said), _by_call(run.told)
    result: dict[int, dict[int, set[str]]] = {}
    waiting: list[Call] = []  # calls of the current message: their answers are not there yet
    last_folder = 0
    previous: list[Call] = []

    for call in run.calls:
        if waiting and waiting[-1].turn != call.turn:
            for done in waiting:
                memory.add_answer(done)
            previous, waiting = waiting, []
        for after in range(call.number - 1, -1, -1):
            if after not in said and after not in told:
                break
            for text in told.pop(after, []):
                memory.add(text, TASK)
            for text in said.pop(after, []):
                memory.add(text, OWN)

        why = defaultdict(set)
        for source, found in memory.sources(call.words).items():
            why[source] |= found
        asked = places(call)
        for files, first, last in asked:
            source = memory.source_of_place(files, first, last, strict)
            if source is None and previous:
                source = previous[-1].number
            why[source or 0].add("a place in the file")
        for before in previous:
            if before.failed or nothing_found(before.answer):
                why[before.number].add("a reaction to an empty or failed answer")
        line = command_of(call.tool, call.input)
        went = folders(line) if line is not None else []
        if last_folder and went and not ABSOLUTE.match(went[0]):
            same_message = run.calls[last_folder - 1].turn == call.turn  # then it had to wait for what the folder had to wait for
            for source in result[last_folder] if same_message else [last_folder]:
                why[source].add("the folder")
        result[call.number] = {source: names for source, names in why.items() if source > 0}

        memory.add(call.words, OWN)
        for files, first, last in asked:
            for name in files:
                memory.pages[name].append((first, last))
        waiting.append(call)
        if any(went):
            last_folder = call.number
    return result


def _by_call(texts: list[tuple[int, str]]) -> dict[int, list[str]]:
    out = defaultdict(list)
    for number, text in texts:
        out[number].append(text)
    return out
