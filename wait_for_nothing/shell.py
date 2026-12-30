"""Reads one shell command: does it only look, or can it change something?

Agents write long lines such as  cd /repo && grep -rn "a|b" src | head -20.
split() cuts such a line into its simple commands. only_looks() says yes only
when every part is a program that is known to read, with arguments that cannot
make it write. When in doubt, the answer is no: a look-up that we take for a
change makes a run look less wasteful, never more.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Part:
    """One simple command: its words without quotes, and the files it writes to."""

    words: list[str] = field(default_factory=list)
    writes: list[str] = field(default_factory=list)
    piped: bool = False  # it reads what the part before it prints


class Unclear(ValueError):
    """The line uses something that this small reader does not follow."""


KEYWORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "!", "{", "}", "time"}
DUPLICATE = re.compile(r"&(\d|-)(?=[\s;|&<>()]|$)")
STRANGE = re.compile(r"\$\(|\$'|\$\{(?!\w+\})|[<>]\(")  # $(command)  $'text'  ${x:-y}  <(command)


def split(line: str) -> list[Part]:
    """Cut a shell line into simple commands. Raises Unclear instead of guessing."""
    parts: list[Part] = []
    part = Part()
    word: list[str] | None = None  # None: between words
    target = False  # the next word is the file of a redirect that writes
    skip = False  # the next word is the file of a redirect that reads
    i, n = 0, len(line)

    def put(text: str) -> None:
        nonlocal word
        if word is None:
            word = []
        word.append(text)

    def end_word() -> None:
        nonlocal word, target, skip
        if word is None:
            return
        text = "".join(word)
        word = None
        if target:
            part.writes.append(text)
        elif not skip:
            part.words.append(text)
        target = skip = False

    def end_part(pipe: bool = False) -> None:
        nonlocal part
        end_word()
        if target or skip:
            raise Unclear("redirect without a file")
        if part.words or part.writes:
            parts.append(part)
            part = Part()
        part.piped |= pipe

    while i < n:
        c = line[i]
        if c == "\\" and i + 1 < n:
            if line[i + 1] != "\n":
                put(line[i + 1])
            i += 2
        elif c == "'":
            end = line.find("'", i + 1)
            if end < 0:
                raise Unclear("open quote")
            put(line[i + 1 : end])
            i = end + 1
        elif c == '"':
            text, i = _double_quoted(line, i + 1)
            put(text)
        elif c == "`" or STRANGE.match(line, i):
            raise Unclear("a command inside a command")
        elif line.startswith("<<", i):
            raise Unclear("text block")
        elif c == "#" and word is None:
            end = line.find("\n", i)
            i = n if end < 0 else end
        elif c in " \t\r":
            end_word()
            i += 1
        elif c in ";\n()":
            end_part()
            i += 1
        elif c == "|":
            end_part(pipe=line[i : i + 2] != "||")
            i += 2 if line[i : i + 2] in ("||", "|&") else 1
        elif c == "&" and line[i : i + 2] == "&>":
            end_word()
            target = True
            i += 3 if line[i : i + 3] == "&>>" else 2
        elif c == "&":
            if line[i : i + 2] != "&&":
                raise Unclear("work in the background")
            end_part()
            i += 2
        elif c in "<>":
            if word is not None and "".join(word).isdigit():
                word = None  # the 2 in 2>file
            end_word()
            i += 1
            if c == ">":
                if line[i : i + 1] in (">", "|"):
                    i += 1
                copy = DUPLICATE.match(line, i)
                if copy:  # 2>&1 writes no file
                    i = copy.end()
                    continue
                target = True
            else:
                skip = True
        else:
            put(c)
            i += 1
    end_part()
    return parts


def _double_quoted(line: str, i: int) -> tuple[str, int]:
    out = []
    while i < len(line):
        c = line[i]
        if c == '"':
            return "".join(out), i + 1
        if c == "`" or c == "$" and line[i : i + 2] != "$'" and STRANGE.match(line, i):
            raise Unclear("a command inside a command")
        if c == "\\" and i + 1 < len(line):
            follower = line[i + 1]
            out.append(follower if follower in '"\\$`' else "" if follower == "\n" else c + follower)
            i += 2
            continue
        out.append(c)
        i += 1
    raise Unclear("open quote")


# Programs that only read, whatever their arguments are. Not sleep: a line that waits for time to pass must keep its place.
READERS = set(
    "cat head grep egrep fgrep zgrep ls dir wc stat pwd which whereis type nl tac cut tr column diff cmp comm basename "
    "dirname realpath readlink echo printf true false test [ : cd pushd popd jq du df uname whoami id printenv md5sum "
    "sha256sum strings od hexdump seq exit".split()
)
# Programs that start another one: their own options, and the options that take a value.
PREFIXES = {
    "command": (r"-[pvV]", ()),
    "env": (r"-i|\w+=.*", ()),
    "sudo": (r"-[EHn]", ()),
    "timeout": (r"-[kv]|\d+[smh]?|--foreground|--preserve-status", ()),
    "nice": (r"-n|-?\d+", ()),
    "xargs": (r"-[0rt]+|-[nPLs]\d+|-[Id]\S+|--null|--no-run-if-empty", ("-n", "-I", "-P", "-L", "-d", "-a", "-s")),
}
SYSTEM_FOLDER = re.compile(r"^(/usr(/local)?)?/bin/")  # any other folder can hold a script with the name of a reader
ASSIGNMENT = re.compile(r"\w+=.*", re.S)
RISKY = re.compile(r"\w*PATH=|LD_|BASH_ENV=|ENV=|\w*PAGER=(?!cat$|$)|GIT_(?!PAGER)")  # settings that can start a program
FIND_CHANGES = {"-delete", "-ok", "-okdir", "-execdir", "-fprint", "-fprint0", "-fprintf", "-fls"}
GIT_READERS = set("log show diff status blame grep ls-files ls-tree rev-parse describe shortlog cat-file rev-list merge-base name-rev".split())
GIT_OPTION = re.compile(r"--no-pager|-P|--(git-dir|work-tree)=.*")
GIT_SETTING = re.compile(r"(color\.\w+|core\.quote[pP]ath|safe\.directory)=.*|core\.pager=(cat)?")
VERSION = (["--version"], ["-V"], ["-v"], ["version"], ["-version"])


def program(words: list[str]) -> list[str]:
    """The command without the words that can stand before it: if, then, VAR=1 ..."""
    first = next((k for k, w in enumerate(words) if w not in KEYWORDS and not ASSIGNMENT.fullmatch(w)), len(words))
    return words[first:]


def _reads(words: list[str]) -> bool:
    """True when this command, and every command that it starts, is known to read only."""
    todo = [words]
    while todo:
        whole = todo.pop()
        words = program(whole)
        if any(RISKY.match(w) for w in whole[: len(whole) - len(words)]):
            return False
        if not words or words[0] == "for":  # the body of a loop follows as its own parts
            continue
        name, args = SYSTEM_FOLDER.sub("", words[0]), words[1:]
        if name in PREFIXES:
            alone, with_value = PREFIXES[name]
            while args and (args[0] in with_value or re.fullmatch(alone, args[0], re.S)):
                if RISKY.match(args[0]):
                    return False
                args = args[2 if args[0] in with_value else 1 :]
            if args:
                todo.append([*args, "x", "x"] if name == "xargs" else args)  # xargs adds words that we do not see
            elif name != "xargs":
                return False
        elif name == "find":
            if FIND_CHANGES & set(args):
                return False
            todo += _started_by_find(args)
        elif name in RULES:
            if not RULES[name](args):
                return False
        elif name not in READERS:
            return False
    return True


def _has(args: list[str], letters: str, *long: str) -> bool:
    """Is one of these options there? Short ones can stand together: sort -uo FILE."""
    return any(a.startswith(long) if a.startswith("--") else a[:1] == "-" and bool(set(letters) & set(a[1:])) for a in args)


def _one_file(args: list[str]) -> bool:
    """uniq and xxd write to their second file."""
    return sum(a == "-" or not a.startswith("-") for a in args) < 2


def _started_by_find(args: list[str]) -> list[list[str]]:
    found = []
    for k, a in enumerate(args):
        if a == "-exec":
            end = next((x for x in range(k + 1, len(args)) if args[x] == ";" or args[x] == "+" and args[x - 1] == "{}"), len(args))
            found.append(args[k + 1 : end])
    return found


SED_PLACE = r"(?:\d+(?:~\d+)?|\$|/(?:\\.|[^/\\\n])+/[IM]*)"
SED_STEP = re.compile(  # places and then p, d, q ... or s/old/new/flags with any sign for the slash. No w, no e: they write and run
    rf"[;\s}}]*(?:(?:{SED_PLACE}(?:\s*,\s*[+~]?{SED_PLACE})?\s*!?\s*)?"
    r"(?:\{|(?:[pdDPgGhHlnNxz=]|[qQ]\d*|:\s*\w+|[bt]\s*\w*|s([^\w\s\\])(?:\\.|(?!\1).)*\1(?:\\.|(?!\1).)*\1[gpIiMm\d]*)\s*(?=[;\n}]|$)))?",
    re.S,
)


def _sed_reads(args: list[str]) -> bool:
    scripts, others, rest = [], [], list(args)
    while rest:
        a = rest.pop(0)
        if re.fullmatch(r"-[nErsuz]+|--(quiet|silent|regexp-extended|separate|unbuffered|null-data|posix)", a):
            continue
        if joined := re.fullmatch(r"(?:-[nErsuz]*e|--expression=?)(.*)", a, re.S):
            scripts.append(joined[1] or (rest.pop(0) if rest else "?"))
        elif a.startswith("-") and a != "-":
            return False  # -i, -f and everything unknown
        else:
            others.append(a)
    return bool(scripts or others) and all(map(_harmless_sed, scripts or others[:1]))


def _harmless_sed(script: str) -> bool:
    at = 0
    while at < len(script):
        end = SED_STEP.match(script, at).end()
        if end == at:
            return False
        at = end
    return True


# a text, a comment, or a pattern between slashes (not a division: that follows a value). All in one pass, because each can hold the signs of the others
AWK_PIECE = re.compile(r""""(?:\\.|[^"\\])*"|#[^\n]*|(^|[(,~!&|{};\n])\s*/(?:\\.|\[(?:\\.|[^\]\n])*\]|[^/\\\n\[])+/""")


def _awk_reads(args: list[str]) -> bool:
    """Only -F and -v, and a program without output files, pipes and calls."""
    while args and args[0][:2] in ("-F", "-v"):
        args = args[2 if len(args[0]) == 2 else 1 :]
    if not args or args[0].startswith("-"):
        return False
    rest = AWK_PIECE.sub(lambda m: (m[1] or "") + " T ", args[0])
    return not re.search(r"system|getline|[>@]|(?<!\|)\|(?!\|)", rest)


def _git_reads(args: list[str]) -> bool:
    while args and args[0].startswith("-"):
        if args[0] == "-C" or args[0] == "-c" and GIT_SETTING.fullmatch("".join(args[1:2])):
            args = args[2:]
        elif GIT_OPTION.fullmatch(args[0]):
            args = args[1:]
        else:
            return args in VERSION
    if not args:
        return True
    verb, more = args[0], args[1:]
    if verb == "branch":
        return all(a in ("-a", "-r", "-v", "-vv", "--all", "--list", "--show-current", "--contains") for a in more)
    if verb == "stash":
        return more[:1] in (["list"], ["show"]) and not _has(more, "", "--ou", "--ext")
    if verb == "tag":
        return not more or more[0] in ("-l", "--list")
    if verb == "remote":
        return more in ([], ["-v"]) or more[0] in ("show", "get-url")
    if verb == "grep" and _has(more, "O", "--op"):
        return False
    return verb in GIT_READERS and not _has(more, "", "--ou", "--ext")


RULES = {
    "sed": _sed_reads,
    "git": _git_reads,
    "sort": lambda args: not _has(args, "o", "--o", "--com"),
    "tail": lambda args: not _has(args, "fF", "--f"),  # tail -f waits, too
    "uniq": _one_file,
    "xxd": lambda args: _one_file(args) and not _has(args, "r", "--r"),
    "date": lambda args: all(re.fullmatch(r"\+.*|-[uR]|-I\w*|--utc|--iso-8601(=\w+)?", a, re.S) for a in args),
    "hostname": lambda args: all(re.fullmatch(r"-[fiIsdA]", a) for a in args),
    "tree": lambda args: not _has(args, "o", "--output"),
    "file": lambda args: not _has(args, "C", "--c"),
    "rg": lambda args: not _has(args, "", "--pre", "--hostname"),
    "ag": lambda args: not _has(args, "", "--pager"),
    **dict.fromkeys(("awk", "gawk", "mawk"), _awk_reads),
    **dict.fromkeys(("pip", "pip3", "conda"), lambda args: args[:1] in (["list"], ["show"], ["freeze"]) and not _has(args, "", "--log")),
    **dict.fromkeys(("python", "python3", "node", "go", "cargo", "npm", "rustc", "java", "uv"), lambda args: args in VERSION),
}
HARMLESS_TARGETS = {"/dev/null", "/dev/stdout", "/dev/stderr"}
NO_LOOK_UP = {"", "for", "cd", "pushd", "popd", "pwd", "echo", "printf", "true", "false", ":", "test", "[", "exit"}


def only_looks(line: str) -> bool:
    """True when every part of the line is known to read only."""
    try:
        parts = split(line)
    except Unclear:
        return False
    if parts and not any(program(p.words) for p in parts):
        return False  # it only sets variables, and the next line may use them
    return all(_reads(p.words) and set(p.writes) <= HARMLESS_TARGETS for p in parts)


def look_ups(line: str) -> int:
    """How many look-ups one line holds. A pipe is one look-up, a loop is one. cd, echo and the like are none."""
    names = [(program(p.words) or [""])[0] for p in split(line) if not p.piped]
    return sum(name not in NO_LOOK_UP for name in names)
