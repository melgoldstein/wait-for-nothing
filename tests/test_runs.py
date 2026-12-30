import json
import os
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

from wait_for_nothing.__main__ import main
from wait_for_nothing.needs import needs
from wait_for_nothing.runs import LOOK_TOOLS, SHELL_TOOLS, Call, _looks, from_claude_code, from_swe_rebench
from wait_for_nothing.squeeze import recorded_rounds, squeeze, text_sent

RECORD = {
    "trajectory_id": "t1",
    "participant": {"model": "m1"},
    "prompts": [{"role": "user", "content": "fix alpha.py"}],
    "events": [
        {"type": "prompt", "messages": [{"role": "user", "content": "fix alpha.py"}]},
        {"type": "assistant_message", "content": "I look"},
        {"type": "tool_call", "tool_call_id": "a", "tool": "Bash", "input": {"command": "ls", "description": "List beta.py"}},
        {"type": "tool_call", "tool_call_id": "b", "tool": "Read", "input": {"file_path": "alpha.py"}},
        {"type": "tool_result", "tool_call_id": "b", "content": "text of b", "exit_code": None, "status": "success"},
        {"type": "tool_result", "tool_call_id": "a", "content": "text of a", "exit_code": 2, "status": "success"},
        {"type": "tool_call", "tool_call_id": "c", "tool": "shell", "input": {"command": ["bash", "-lc", "rm x"]}},
        {"type": "tool_result", "tool_call_id": "c", "content": [{"type": "text", "text": "gone"}], "status": "error"},
    ],
}


def test_reads_the_public_recordings():
    run = from_swe_rebench(RECORD)
    assert [(c.number, c.turn, c.tool, c.answer, c.failed, c.looks) for c in run.calls] == [
        (1, 1, "Bash", "text of a", True, True),
        (2, 1, "Read", "text of b", False, True),
        (3, 2, "shell", "text\ngone", True, False),
    ]
    assert run.said == [(0, "I look")]
    assert "beta" not in run.calls[0].text
    assert (run.name, run.model, run.task) == ("t1", "m1", "fix alpha.py")  # the task stands there twice and counts once


def test_the_task_can_stand_beside_the_events():
    assert from_swe_rebench({"trajectory_id": "t", "prompts": [{"content": "fix beta.py"}], "events": []}).task == "fix beta.py"


def test_words_after_an_answer_do_not_hide_it():
    call = lambda i, line: {"type": "tool_call", "tool_call_id": i, "tool": "bash", "input": {"command": line}}  # noqa: E731
    result = lambda i, text: {"type": "tool_result", "tool_call_id": i, "content": text}  # noqa: E731
    words = {"type": "assistant_message", "content": "zeta.py looks right"}
    events = [call("a", "ls /src"), result("a", "x"), call("b", "ls /lib"), result("b", "zeta.py"), words, call("c", "cat zeta.py")]
    run = from_swe_rebench({"trajectory_id": "t", "events": events})
    assert run.said == [(2, "zeta.py looks right")] and set(needs(run)[3]) == {2}
    rows = [line("assistant", [use("a", path="/src")]), answer("a", "x"), line("assistant", [use("b", path="/lib")]), answer("b", "zeta.py")]
    run = from_claude_code("\n".join([*rows, line("assistant", [{"type": "text", "text": "zeta.py looks right"}, use("c", path="zeta.py")])]))
    assert run.said == [(2, "zeta.py looks right")] and set(needs(run)[3]) == {2}


def test_reads_other_forms_of_the_public_recordings():
    events = [
        {"type": "prompt", "messages": [{"role": "user", "content": "fix beta.py"}]},
        {"type": "assistant_analysis", "content": "hm"},
        {"type": "tool_call", "tool_call_id": "a", "tool": "run_terminal_cmd", "input": {"cmd": "ls"}},
        {"type": "prompt", "messages": [{"role": "user", "content": "and gamma.py"}]},
    ]
    run = from_swe_rebench({"trajectory_id": "t", "events": events})
    assert (run.task, run.said, run.told, run.calls[0].looks) == ("fix beta.py", [(0, "hm")], [(1, "and gamma.py")], True)


@pytest.mark.parametrize("name", "Read Grep Glob LS List Search open view NotebookRead codebase_search file_search list_dir WebSearch WebFetch".split())
def test_tools_that_only_look(name):
    assert _looks(name, {}) and name.lower() in LOOK_TOOLS and len(LOOK_TOOLS) == 14


@pytest.mark.parametrize("name", sorted(SHELL_TOOLS))
def test_shell_tools(name):
    assert (_looks(name, {"command": ["bash", "-lc", "ls"]}), _looks(name, {"cmd": ["bash", "-lc", "rm a"]})) == (True, False)
    assert (_looks(name, {"command": "ls"}), _looks(name, {"command": "rm a"})) == (True, False)


def test_unknown_tools_and_powershell_with_backslashes_count_as_changes():
    assert not _looks("Edit", {})
    assert not _looks("PowerShell", {"command": "ls C:\\src\\; rm C:\\build"})


def line(kind, content, **message):
    return json.dumps({"type": kind, "message": {"role": kind, "content": content, **message}})


@pytest.fixture
def session(tmp_path):
    path = tmp_path / "session.jsonl"
    use = lambda i, **given: {"type": "tool_use", "id": i, "name": "Read", "input": given}  # noqa: E731
    path.write_text(
        "\n".join(
            [
                json.dumps({"type": "summary", "summary": "x"}),
                line("user", "fix alpha.py"),
                line("assistant", [{"type": "text", "text": "I look"}], id="m1", model="claude-x"),
                line("assistant", [use("a", file_path="alpha.py")], id="m1", model="claude-x"),
                line("assistant", [use("b", file_path="beta.py")], id="m1", model="claude-x"),
                line("user", [{"type": "tool_result", "tool_use_id": "a", "content": "gamma.py"}]),
                line("user", [{"type": "tool_result", "tool_use_id": "b", "content": [{"type": "text", "text": "no"}], "is_error": True}]),
                line("user", [{"type": "text", "text": "and delta.py"}]),
                line("assistant", [use("c", file_path="delta.py")], id="m2", model="claude-x"),
            ]
        ),
        encoding="utf-8",
    )
    return path


def test_reads_a_claude_code_session(session):
    run = from_claude_code(session.read_text(encoding="utf-8"))
    assert (run.model, run.task, run.turns) == ("claude-x", "fix alpha.py", 2)
    assert [(c.turn, c.answer, c.failed) for c in run.calls] == [(1, "gamma.py", False), (1, "no", True), (2, "", False)]
    assert run.said == [(0, "I look")]
    assert run.told == [(2, "and delta.py")]


def use(name, **given):
    return {"type": "tool_use", "id": name, "name": "Read", "input": given}


def answer(name, content):
    return line("user", [{"type": "tool_result", "tool_use_id": name, "content": content}])


def test_helpers_of_the_agent_are_runs_of_their_own():
    helper = lambda text: json.dumps({**json.loads(text), "isSidechain": True})  # noqa: E731
    rows = [line("user", "go"), line("assistant", [use("a")], id="m1"), helper(line("assistant", [use("b")], id="s1")), line("assistant", [use("c")], id="m2")]
    assert [c.turn for c in from_claude_code("\n".join(rows)).calls] == [1, 2]
    assert len(from_claude_code("\n".join(helper(r) for r in rows)).calls) == 3


def test_a_message_that_goes_on_after_another_one_is_a_new_message():
    rows = [line("assistant", [use("a")], id="m1"), line("assistant", [use("b")], id="m2"), line("assistant", [use("c")], id="m1")]
    run = from_claude_code("\n".join(rows))
    assert [c.turn for c in run.calls] == [1, 2, 3]
    assert squeeze(run).after <= run.turns


def test_an_answer_between_two_lines_of_one_message_does_not_cut_it():
    rows = [line("assistant", [use("a")], id="m1"), answer("a", "x"), line("assistant", [use("b")], id="m1"), answer("b", "y")]
    assert [c.turn for c in from_claude_code("\n".join(rows)).calls] == [1, 1]


def test_calls_without_a_message_number_stand_together_in_their_line():
    rows = [line("assistant", [use("a"), use("b")]), line("assistant", [use("c")])]
    assert [c.turn for c in from_claude_code("\n".join(rows)).calls] == [1, 1, 2]


def test_two_messages_of_a_person_before_the_first_call():
    run = from_claude_code("\n".join([line("user", "fix alpha.py"), line("user", "and beta.py"), line("assistant", [use("a")])]) + "\n")
    assert (run.task, run.told, run.skipped) == ("fix alpha.py", [(0, "and beta.py")], 0)


def test_a_picture_is_an_answer_and_nothing_is_none():
    run = from_claude_code(
        "\n".join([line("assistant", [use("a")]), answer("a", [{"type": "image"}, {"type": "text", "text": "x"}]), line("assistant", [use("b")])])
    )
    assert [c.answer for c in run.calls] == ["[image]\nx", ""]


def test_text_that_claude_code_adds_belongs_to_the_answer_before():
    note = json.dumps({**json.loads(line("user", [{"type": "text", "text": "see gamma.py"}])), "isMeta": True})
    run = from_claude_code("\n".join([note, line("user", "go"), line("assistant", [use("a")]), answer("a", "x"), note, note]))
    assert (run.task, run.told, run.calls[0].shown) == ("go", [(0, "see gamma.py")], "x\nsee gamma.py\nsee gamma.py")


def test_a_message_that_came_while_the_agent_worked_and_other_additions():
    extra = lambda **what: json.dumps({"type": "attachment", "attachment": what})  # noqa: E731
    rows = [line("user", "go"), line("assistant", [use("a")]), answer("a", "x"), extra(type="queued_command", prompt="look at gamma.py")]
    run = from_claude_code("\n".join([*rows, line("assistant", [use("b")]), answer("b", "y"), extra(type="edited_text_file", snippet="delta.py")]))
    assert (run.told, [c.shown for c in run.calls]) == ([(1, "look at gamma.py")], ["x", "y\nedited_text_file\ndelta.py"])


def test_a_note_does_not_fill_an_empty_answer_and_is_not_lost():
    note = json.dumps({"type": "attachment", "attachment": {"type": "todo_reminder", "content": "see zetafile.py"}})
    start, end = [line("user", "fix alpha.py"), line("assistant", [use("a", pattern="frob")])], [line("assistant", [use("b", file_path="alpha.py")])]
    for rows in ([answer("a", "No matches found"), note], [note, answer("a", "No matches found")]):
        run = from_claude_code("\n".join([*start, *rows, *end]))
        assert run.calls[0].answer == "No matches found" and "zetafile.py" in run.calls[0].shown
        assert squeeze(run).after == 2


def test_the_escapes_of_a_search_pattern_are_no_part_of_a_name():
    words = lambda text: Call(1, 1, "Grep", {"pattern": text}).words  # noqa: E731
    assert words(r"\bname\b") == r" name\b"
    assert words(r"def\sname") == "def name"
    assert words(r"C:\repo\new\beta.py") == r"C:\repo\new\beta.py"
    assert words(r"type .\new\beta.py") == r"type .\new\beta.py"
    both = Call(1, 1, "Grep", {"pattern": r"\bname\b", "path": r"C:\repo\new"})
    assert both.words == " name\\b\nC:\\repo\\new"


def test_a_file_that_nobody_can_follow_ends_with_a_message(tmp_path, capsys):
    path, deep = tmp_path / "x.jsonl", "[" * 600 + "]" * 600
    path.write_text(line("assistant", [use("a", file_path="DEEP")]).replace('"DEEP"', deep), encoding="utf-8")
    assert main([str(path), "--no-browser", "--out", str(tmp_path / "p.html")]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_signs_that_steer_a_terminal_are_not_printed(tmp_path, capsys):
    path = tmp_path / "x.jsonl"
    path.write_text(line("assistant", [use("a")], model="\x1b[2Jm"), encoding="utf-8")
    assert main([str(path), "--no-browser", "--out", str(tmp_path / "p.html")]) == 0
    assert "\x1b" not in capsys.readouterr().out


def test_broken_lines_are_skipped_and_counted(session, capsys, tmp_path):
    session.write_text("\ufeff" + session.read_text(encoding="utf-8") + '\n{"type":"user","mess\n' + "[" * 100_000, encoding="utf-8")
    assert main([str(session), "--out", str(tmp_path / "p.html"), "--no-browser"]) == 0
    caught = capsys.readouterr()
    assert "3 calls in 2 rounds" in caught.out
    assert "2 line(s)" in caught.err


def test_strange_rows_do_no_harm():
    odd = [
        {"type": "tool_use"},
        {"type": "tool_use", "id": 5, "name": None, "input": [1]},
        {"type": "text", "text": None},
        7,
        None,
        "hello",
        {"type": "tool_result"},
    ]
    rows = ["null", "5", "[1]", '{"type": "user", "message": 4}', line("assistant", odd), line("user", odd), line("user", {"type": "text", "text": "x"})]
    assert len(from_claude_code("\n".join(rows)).calls) == 2


def test_a_line_ends_only_at_a_line_feed(session):
    text = session.read_text(encoding="utf-8").replace("gamma.py", "gamma\u2028\x85.py")
    assert from_claude_code(text).calls[0].answer == "gamma\u2028\x85.py"


def test_command_line_writes_the_page(session, tmp_path, capsys):
    out = tmp_path / "page.html"
    assert main([str(session), "--out", str(out), "--no-browser"]) == 0
    assert "3 calls in 2 rounds" in capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    assert "{{" not in text
    assert text.count('class="call ') == 3


def test_the_picture_of_the_readme_is_up_to_date(tmp_path):
    assert main(["--out", str(tmp_path / "page.html"), "--picture", str(tmp_path / "run.svg"), "--no-browser"]) == 0
    made = (tmp_path / "run.svg").read_text(encoding="utf-8")
    assert made == (Path(__file__).parents[1] / "docs" / "run.svg").read_text(encoding="utf-8")


def test_demo_shows_the_recorded_run(tmp_path, capsys):
    assert main(["--out", str(tmp_path / "page.html"), "--no-browser"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "claude-opus-5: 35 calls in 35 rounds. 19 were needed, 16 waited for nothing."
    assert lines[1].startswith("Without them, 31% less text goes to the model.")
    assert lines[2] == '  round   3 could go together with step   2: grep -rn "GetCustomAnnotations" --include=*.go pkg/ | head -30'
    assert len(lines) == 2 + 6 + 1


def test_the_page_shows_the_numbers_of_the_run(session, tmp_path):
    out = tmp_path / "page.html"
    text = session.read_text(encoding="utf-8")
    third = [line("assistant", [use("d", file_path="alpha.py")], id="m3", model="claude-x"), line("assistant", [use("e", file_path="gamma.py")], id="m4")]
    session.write_text("\n".join([text, answer("c", "text"), third[0], answer("d", "text"), third[1]]), encoding="utf-8")
    assert main([str(session), "--out", str(out), "--no-browser"]) == 0
    page = out.read_text(encoding="utf-8")
    run = from_claude_code(session.read_text(encoding="utf-8"))
    tight = squeeze(run)
    assert (tight.before, tight.after) == (4, 2)
    assert "<h1>This agent used 4 rounds. It needed 2.</h1>" in page
    assert "In 2 rounds the agent waited" in page
    assert "<b>50%</b><span>of the rounds" in page
    calls = json.loads(re.search(r"^const calls = (.*), svg = ", page, re.M)[1])
    assert [(c["was"], c["now"], c["kind"], sorted(c["needs"])) for c in calls] == [
        (1, 1, "look-up", []),
        (1, 1, "look-up", []),
        (2, 2, "look-up", ["2"]),
        (3, 2, "look-up", []),
        (4, 2, "look-up", ["1"]),
    ]
    assert calls[0]["answer"] == "gamma.py"
    was, now = text_sent(run, recorded_rounds(run)), text_sent(run, tight.round_of)
    assert f"<b>{100 * (1 - now / was):.0f}%</b><span>less text" in page


def test_dangerous_text_from_a_run_stays_text(tmp_path, session):
    bad = "</script><script>alert(1)</script>{{DATA}}\\u001b\\ud83d"
    text = session.read_text(encoding="utf-8")
    for word in ("alpha.py", "gamma.py", "claude-x", '"Read'):
        text = text.replace(word, '"' + bad if word[0] == '"' else bad)
    session.write_text(text, encoding="utf-8")
    out, drawing = tmp_path / "page.html", tmp_path / "run.svg"
    assert main([str(session), "--out", str(out), "--picture", str(drawing), "--no-browser"]) == 0
    page = out.read_text(encoding="utf-8")
    assert "<script>alert" not in page
    assert page.count("const calls") == page.count('"answer":') // 3 == 1
    assert ElementTree.fromstring(drawing.read_text(encoding="utf-8")).tag.endswith("svg")


def test_missing_folders_are_made_and_bad_places_end_with_a_message(tmp_path, capsys):
    out = tmp_path / "new folder" / "x" / "page.html"
    assert main(["--out", str(out), "--no-browser"]) == 0
    assert out.is_file()
    assert main(["--out", str(tmp_path), "--no-browser"]) == 2
    assert "cannot write" in capsys.readouterr().err


def test_the_program_knows_the_home_folder(capsys):
    assert main(["~/no-such-folder/x.jsonl", "--no-browser"]) == 2
    assert "~" not in capsys.readouterr().err


def test_letters_that_the_terminal_does_not_know_stop_nothing(tmp_path):
    session = tmp_path / "s.jsonl"
    rows = [line("assistant", [use("a", file_path="alpha.py")], id="m1"), line("assistant", [use("b", file_path="\u2192 \u4f60.py")], id="m2")]
    session.write_text("\n".join([rows[0], answer("a", "text"), rows[1]]), encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    command = [sys.executable, "-m", "wait_for_nothing", str(session), "--no-browser", "--out", str(tmp_path / "p.html")]
    done = subprocess.run(command, env=env, cwd=Path(__file__).parents[1], capture_output=True)
    assert done.returncode == 0
    assert b"round   2 could go together with step   1: read ? ?.py" in done.stdout


def test_missing_file_ends_with_a_message(tmp_path, capsys):
    assert main([str(tmp_path / "nothing.jsonl"), "--no-browser"]) == 2
    assert "cannot read" in capsys.readouterr().err
