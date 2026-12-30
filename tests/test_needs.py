import time

import pytest
from make import run_of, sh, tool

from wait_for_nothing.needs import Memory, files_in, lines_shown, names_in, needs, places


def test_a_name_from_an_answer_must_wait_for_that_answer():
    run = run_of("fix the bug", [sh("ls", "alpha.py beta.py")], [sh("cat README", "hello")], [sh("cat alpha.py")])
    assert set(needs(run)[3]) == {1}
    assert "alpha.py" in needs(run)[3][1]


def test_only_the_first_answer_with_the_name_counts():
    run = run_of("fix the bug", [sh("ls", "alpha.py")], [sh("ls -la", "alpha.py")], [sh("cat alpha.py")])
    assert set(needs(run)[3]) == {1}


def test_a_name_from_the_task_does_not_wait():
    run = run_of("the bug is in alpha.py", [sh("ls", "alpha.py beta.py")], [sh("cat alpha.py")])
    assert needs(run)[2] == {}


def test_a_name_from_the_model_itself_does_not_wait():
    run = run_of("fix the bug", [sh("ls", "beta.py")], [sh("grep -rn frobnicate .")])
    assert needs(run)[2] == {}


def test_a_name_that_the_model_said_before_any_answer_does_not_wait():
    run = run_of("fix the bug", [sh("ls", "frobnicate beta")], [sh("grep -rn frobnicate .")], said=[(0, "I look for frobnicate")])
    assert needs(run)[2] == {}


def test_words_of_the_model_after_the_answer_do_not_hide_the_answer():
    run = run_of("fix the bug", [sh("ls", "frobnicate beta")], [sh("grep -rn frobnicate .")], said=[(1, "I see frobnicate")])
    assert set(needs(run)[2]) == {1}


def test_later_words_of_a_person_count_like_the_task():
    run = run_of("fix the bug", [sh("ls", "beta")], [sh("ls src", "alpha.py")], [sh("cat alpha.py")], told=[(1, "look at alpha.py")])
    assert needs(run)[3] == {}


def test_a_new_name_made_from_a_learned_word_must_wait():
    run = run_of("fix the bug", [sh("ls", "indexing.py")], [sh("cat test_indexing.py")])
    assert set(needs(run)[2]) == {1}


@pytest.mark.parametrize(
    "shown, asked",
    [
        ("indexing.py", "TestIndexing"),
        ("class IndexingTools", "test_indexing"),
        ("INDEXING", "my_indexing"),
        ("\u0444\u0430\u0439\u043b_a", "b_\u0444\u0430\u0439\u043b"),
    ],
)
def test_words_are_cut_at_capital_letters_on_both_sides(shown, asked):
    run = run_of("fix the bug", [sh("ls", shown)], [sh(f"grep -rn {asked} .")])
    assert set(needs(run)[2]) == {1}


def test_capital_letters_make_no_new_name():
    run = run_of("the class is Zebra", [sh("ls", "zebra")], [sh("grep -rn ZEBRA .")])
    assert needs(run)[2] == {}


def test_a_name_that_was_only_seen_inside_a_longer_name_must_wait():
    run = run_of(
        "find the source file",
        [sh("ls", "beta")],
        [sh("cat tests", "TestFindSourceFile")],
        [sh("ls -la", "MyFindSourceFile")],
        [sh("grep -rn FindSourceFile .")],
    )
    assert set(needs(run)[4]) == {2}


def test_a_place_needs_the_first_answer_with_a_line_number_in_it():
    run = run_of(
        "the bug is in alpha.py",
        [sh("grep -n foo alpha.py", "12:foo\n880:foo")],
        [sh("grep -n bar alpha.py", "885:bar")],
        [sh("cat other.txt", "nothing here")],
        [sh("sed -n '870,900p' alpha.py", "...")],
    )
    assert set(needs(run)[4]) == {1}


def test_line_numbers_of_another_file_do_not_count():
    run = run_of(
        "the bug is in alpha.py or beta.py",
        [sh("grep -rn foo .", "./beta.py:880:foo\n./alpha.py:12:foo")],
        [sh("grep -n bar alpha.py", "885:bar")],
        [sh("cat other.txt", "nothing here")],
        [sh("sed -n '870,900p' alpha.py", "...")],
    )
    assert set(needs(run)[4]) == {2}


def test_a_place_without_a_line_number_needs_the_last_answer_about_the_file():
    run = run_of(
        "the bug is in alpha.py",
        [sh("cat alpha.py", "foo")],
        [sh("wc -c alpha.py", "many")],
        [sh("cat other.txt", "nothing here")],
        [sh("sed -n '870,900p' alpha.py", "...")],
    )
    assert set(needs(run)[4]) == {2}


def test_a_place_in_an_unknown_file_needs_the_answer_before():
    run = run_of("fix alpha.py", [sh("cat other.txt", "nothing here")], [sh("sed -n '870,900p' alpha.py", "...")])
    assert set(needs(run)[2]) == {1}


@pytest.mark.parametrize("place, waits", [("401,500", False), ("402,500", False), ("403,500", True), ("200,299", False), ("390,450", True), ("700,800", True)])
def test_the_next_page_does_not_wait_but_every_other_place_does(place, waits):
    run = run_of("fix alpha.py", [sh("sed -n '300,400p' alpha.py", "foo")], [sh(f"sed -n '{place}p' alpha.py", "bar")])
    assert set(needs(run)[2]) == ({1} if waits else set())
    assert set(needs(run, strict=True)[2]) == {1}


def test_the_page_before_does_not_wait_for_a_reading_tool_either():
    shown = "".join(f"{n:6}\tfoo\n" for n in range(300, 400))
    first = tool("Read", shown, file_path="alpha.py", offset=300, limit=100)
    run = run_of("fix alpha.py", [first], [tool("Read", file_path="alpha.py", offset=200, limit=100)])
    assert needs(run)[2] == {}


def test_after_the_first_page_the_next_one_waits():
    run = run_of("fix alpha.py", [sh("sed -n '1,200p' alpha.py", "foo")], [sh("sed -n '201,400p' alpha.py", "bar")])
    assert set(needs(run)[2]) == {1}


@pytest.mark.parametrize(
    "call, expected",
    [
        (sh("sed -n '1,80p' a.py"), []),
        (sh("sed -n '80,90p' a.py"), [({"a.py"}, 80, 90)]),
        (sh("sed -n '80,+9p' a.py"), [({"a.py"}, 80, 89)]),
        (sh("sed -n '80,$p' a.py"), [({"a.py"}, 80, 280)]),
        (sh("cat -n a.py | sed -n '80,90p'"), [({"a.py"}, 80, 90)]),
        (sh("sed -n '1,9p' a.py; sed -n '70,75p' b.py && sed -n '80,90p' c.py"), [({"b.py"}, 70, 75), ({"c.py"}, 80, 90)]),
        (sh("sed -n '80,90p' a.py > $(mktemp)"), [({"a.py"}, 80, 90)]),
        (sh("tail -n +300 a.py"), [({"a.py"}, 300, 500)]),
        (sh("awk 'NR>=50' a.py"), [({"a.py"}, 50, 250)]),
        (sh("sed -n '880p' a.py"), [({"a.py"}, 880, 880)]),
        (sh("sed -n '55p;107p;186,215p' a.py"), [({"a.py"}, 186, 215), ({"a.py"}, 55, 55), ({"a.py"}, 107, 107)]),
        (sh("grep -n 440p a.py"), []),
        (sh("awk 'NR==300' a.py"), [({"a.py"}, 300, 500)]),
        (sh("awk 'NR>300' a.py"), [({"a.py"}, 300, 500)]),
        (sh("head -50 a.py"), []),
        (sh("grep -n -A 20 foo a.py | head -30"), []),
        (tool("Read", file_path="a.py", limit=100), []),
        (tool("Read", file_path="a.py", offset=1), []),
        (tool("Read", file_path="a.py", offset=400, limit=20), [({"a.py"}, 400, 419)]),
        (tool("Read", file_path="a.py", offset=400), [({"a.py"}, 400, 600)]),
        (tool("Read", file_path="a.py", offset="400", limit="20"), [({"a.py"}, 400, 419)]),
        (tool("Read", file_path="a.py", offset="x", limit=[1]), []),
        (tool("view", path="a.py", line_start=300, line_end=310), [({"a.py"}, 300, 310)]),
        (tool("view", path="a.py", line_number=300, end=310), [({"a.py"}, 300, 310)]),
        (tool("view", path="a.py", line=300), [({"a.py"}, 300, 500)]),
        (tool("open", path="a.py", start_line=40, end_line=50), [({"a.py"}, 40, 50)]),
        (tool("view", path="a.py", view_range=[1, 50]), []),
        (tool("view", path="a.py", view_range=[40, 50]), [({"a.py"}, 40, 50)]),
        (tool("view", path="a.py", view_range=[40, -1]), [({"a.py"}, 40, 40)]),
    ],
)
def test_what_counts_as_a_place(call, expected):
    assert places(run_of("x", [call]).calls[0]) == expected


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("12:foo\n13-bar\n   14\tbaz", {"a.py": {12, 13, 14}}),
        ("   300 foo", {"a.py": {300}}),
        ("src/b.py:12:foo\nsrc/b.py-13-bar", {"a.py": set(), "b.py": {12, 13}}),
        ("at B.py(12)", {"a.py": set(), "b.py": {12}}),
        ('File "src/b.py", line 77, in foo', {"a.py": set(), "b.py": {77}}),
        ("@@ -40,7 +40,9 @@ def foo", {"a.py": {40}}),
        ("   41\u2192def foo", {"a.py": {41}}),
        ("nothing with numbers 55", {"a.py": set()}),
    ],
)
def test_line_numbers_belong_to_a_file(answer, expected):
    assert lines_shown(run_of("x", [sh("cat a.py", answer)]).calls[0]) == expected


def test_a_file_in_a_search_pattern_is_the_file():
    assert lines_shown(run_of("x", [sh(r"ls | grep -n '\bbeta.py'", "12:beta.py")]).calls[0]) == {"beta.py": {12}}


@pytest.mark.parametrize(
    "answer, failed",
    [
        ("", False),
        ("  \n", False),
        ("No matches found", False),
        (" No matches found\n", False),
        ("No matches found\n\nFound 0 total occurrences across 0 files.", False),
        ("<system-reminder>Warning: the file exists but the contents are empty.</system-reminder>", False),
        ("No files found", False),
        ("No results were found.", False),
        ("(no output)", False),
        ("no content", False),
        ("0 matches", False),
        ("(Bash completed with no output)", False),
        ("Tool ran without output or errors", False),
        ("grep: a.py: No such file or directory\n", False),
        ("ls: cannot access 'x': No such file or directory\nbash: line 1: rg: command not found", False),
        ("fatal: not a git repository", False),
        ("boom", True),
    ],
)
def test_a_call_after_an_empty_or_failed_answer_is_a_reaction(answer, failed):
    run = run_of("fix alpha.py", [tool("Grep", answer, failed, pattern="foo")], [sh("cat alpha.py")])
    assert set(needs(run)[2]) == {1}


def test_after_a_message_with_two_calls_both_answers_count():
    run = run_of("fix alpha.py", [sh("cat zz", "x", failed=True), sh("cat beta.py", "text")], [sh("cat alpha.py")])
    assert set(needs(run)[3]) == {1}
    run = run_of("fix alpha.py", [sh("cat beta.py", "text"), sh("ls", "text")], [sh("sed -n 80,90p alpha.py")])
    assert set(needs(run)[3]) == {2}


@pytest.mark.parametrize("answer", ["a line", "ls: x: No such file or directory\na line"])
def test_a_normal_answer_causes_no_reaction(answer):
    run = run_of("fix alpha.py", [tool("Grep", answer, pattern="foo")], [sh("cat alpha.py")])
    assert needs(run)[2] == {}


def test_a_name_that_was_seen_whole_is_not_looked_for_inside_longer_names():
    run = run_of("fix", [sh("ls", "test_parser_long")], [sh("ls x", "parser")], [sh("grep parser")])
    assert needs(run)[3] == {2: {"parser"}}


def test_a_line_that_cannot_be_read_can_change_the_folder():
    run = run_of("fix alpha.py", [sh("cd /src && x=$(ls)")], [sh("cat alpha.py")])
    assert set(needs(run)[2]) == {1}


def test_files_have_a_short_ending():
    assert files_in("a.parquet x.py 3.5 v1.2.3 a.verylongending") == {"a.parquet", "x.py"}


def test_calls_of_one_message_do_not_wait_for_each_other():
    run = run_of("fix the bug", [sh("ls", "alpha.py"), sh("cat beta.py", "alpha.py")], [sh("cat alpha.py")])
    assert needs(run)[2] == {}
    assert set(needs(run)[3]) == {1}


@pytest.mark.parametrize("line", ["cat alpha.py", "ls; cd /b && cat alpha.py", "cd pkg && cat alpha.py", "cd - && ls", 'grep -E "ab|cd /x" alpha.py'])
def test_a_line_without_an_absolute_folder_needs_the_last_change_of_folder(line):
    for change in ("ls && cd src", "if cd src; then ls; fi", "A=1 cd src"):
        run = run_of("fix alpha.py in src and pkg", [sh("cd /a")], [sh(change)], [sh("cat README", "hello")], [sh(line)])
        assert set(needs(run)[4]) == {2}


@pytest.mark.parametrize("line", ["cd /b && cat alpha.py", "cd ~ && ls", "cd && ls", "cd $HOME/x", "cd C:/x"])
def test_a_line_that_goes_to_an_absolute_folder_needs_no_other_folder(line):
    run = run_of("fix alpha.py", [sh("cd /a")], [sh("pushd src")], [sh(line)])
    assert needs(run)[3] == {}


def test_only_shell_lines_depend_on_the_folder():
    run = run_of("fix alpha.py", [sh("pushd src")], [tool("Read", file_path="alpha.py")], [sh("cat alpha.py")])
    assert needs(run)[2] == {}
    assert set(needs(run)[3]) == {1}


def test_a_line_waits_for_what_the_folder_of_its_own_message_needed():
    run = run_of("fix alpha.py", [sh("ls", "zeta")], [sh("cd zeta"), sh("cat alpha.py")])
    assert set(needs(run)[3]) == {1}


@pytest.mark.parametrize("name", ["73455", "7345512", "\u7b14\u8bb0\u672c.md", "caf\u00e9_menu", "\u0444\u0430\u0439\u043b"])
def test_long_numbers_and_letters_of_other_languages_are_names(name):
    run = run_of("look around", [sh("git log", f"x {name} y")], [sh(f"git show {name}")])
    assert set(needs(run)[2]) == {1}


@pytest.mark.parametrize("line", [r'grep -rn "\bfrobnicate\b" src', r'rg "\bfrobnicate\(" src', r"grep -rE 'def\sfrobnicate' src"])
def test_a_name_in_a_search_pattern_is_the_name(line):
    run = run_of("fix the bug in src", [sh("cat src/alpha.py", "def frobnicate(x): return x")], [sh(line)])
    assert set(needs(run)[2]) == {1}


def test_short_numbers_are_no_names():
    run = run_of("look around", [sh("wc -l a.py", "1440 a.py")], [sh("head -n 1440 b.py")])
    assert needs(run)[2] == {}


def test_huge_numbers_do_no_harm():
    nines = "9" * 5000
    for line in (f"sed -n '{nines},9p' a.py", f"sed -n 9,{nines}p a.py", f"tail -n +{nines} a.py", f"sed -n {nines}p a.py", f"awk 'NR=={nines}' a.py"):
        places(run_of("x", [sh(line)]).calls[0])


def test_names_are_found_whole_and_in_parts():
    assert names_in("cat src/parser_v2.py 1234 ab") == {"cat", "src", "parser_v2.py", "parser_v2"}
    assert files_in("src/parser.py v1 README foo.bar.json 1.25") == {"parser.py", "foo.bar.json"}


def test_long_text_without_spaces_is_read_quickly():
    memory, start = Memory(), time.perf_counter()
    memory.add("a" * 200_000 + "." * 200_000 + "-" * 200_000, 1)
    assert memory.sources("nothing") == {}
    needs(run_of("x", [sh("ls", " " * 200_000 + "x")], [sh("ls")]))
    assert time.perf_counter() - start < 20
