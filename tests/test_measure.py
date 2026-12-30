"""The programs behind the numbers of the README."""

import csv
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    spec = importlib.util.spec_from_file_location(path.replace("/", "_"), ROOT / "measure" / f"{path}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


readers, one_by_one, count, summary = load("readers/score"), load("one_by_one/score"), load("count"), load("summary")


@pytest.mark.parametrize(
    ("votes", "word"),
    [(["used", "used"], "used"), (["used", "not used"], "unclear"), (["used", "not used", "not used"], "not used"), (["used"], "unclear")],
)
def test_two_readers_decide(votes, word):
    assert readers.decision(votes) == word


def test_the_score_of_a_rule():
    says = lambda a, b: {"says": {"x": a}, "readers": b}  # noqa: E731
    rows = [says("not used", "not used"), says("not used", "used"), says("not used", "unclear"), says("used", "not used"), says("used", "used")]
    assert readers.scores(rows, "x") == {"called_free": 3, "confirmed": 1 / 3, "found": 1 / 2, "agree": 2 / 5}


def test_ranges_draw_whole_tasks():
    rows = [{"task": t, "right": t == "a"} for t in "ab" for _ in range(50)]
    assert readers.spread(rows, lambda drawn: sum(r["right"] for r in drawn) / len(drawn), draws=400) == [0, 1]
    counted = [{"task": t, "rounds": 10, "needed": 10 if t == "a" else 0, "sent": 1, "sent_needed": 1} for t in "ab" for _ in range(50)]
    assert summary.range_95(counted, summary.share, draws=400) == [0, 1]
    runs = [{"issue": i, "arm": arm, "used": 4 if arm == "one" or i == "1" else 2, "needed": 4} for i in "12" for arm in ("one", "free") for _ in range(9)]
    assert one_by_one.ranges(runs, draws=400) == [[0, 0], [0, 0.5]]


def test_the_two_savings():
    rows = [{"arm": "one", "used": 4, "needed": 3}, {"arm": "one", "used": 6, "needed": 5}, {"arm": "free", "used": 4, "needed": 1}]
    assert one_by_one.savings(rows) == pytest.approx((1 - 4 / 5, 1 - 4 / 5))


def test_a_run_that_looks_outside_of_its_folder_is_refused(tmp_path):
    assert one_by_one.outside("cd <folder>; ls ~/.local/bin")
    assert one_by_one.outside("ls <other folder>/x")
    assert one_by_one.outside("ls /ucrt64/bin")
    assert not one_by_one.outside("cd <folder>/src && grep -rn /etc/cdi . ; cat ../a.py; which python")
    good = ROOT / "measure" / "one_by_one" / "runs_2" / "one_20_3.jsonl"
    assert one_by_one.measured(good, ["package.json"])["calls"] > 1
    bad = tmp_path / "one_20_3.jsonl"
    call = {"role": "assistant", "id": "x", "content": [{"type": "tool_use", "id": "x", "name": "Bash", "input": {"command": "ls ~/.local"}}]}
    bad.write_text(good.read_text(encoding="utf-8") + json.dumps({"type": "assistant", "message": call}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="left its folder"):
        one_by_one.measured(bad, [])


@pytest.mark.parametrize("name", ["readers/scores.json", "one_by_one/scores_1.json", "one_by_one/scores_2.json"])
def test_the_published_scores_are_up_to_date(name, monkeypatch, capsys):
    module, path = (readers if "readers" in name else one_by_one), ROOT / "measure" / name
    old = path.read_text(encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["score.py", *([name[-6]] if "one_by_one" in name else [])])
    try:
        module.main()
        assert json.loads(path.read_text(encoding="utf-8")) == json.loads(old)
    finally:
        path.write_text(old, encoding="utf-8", newline="\n")


def test_parts_of_another_draw_are_not_mixed_in():
    assert count.version(0) != count.version(30)
    assert count.version(30) == count.version(30)


def test_counts_a_data_folder(tmp_path):
    pa, pq = pytest.importorskip("pyarrow"), pytest.importorskip("pyarrow.parquet")
    from test_runs import RECORD

    row = lambda k, scaffold: {  # noqa: E731
        "trajectory_id": f"t{k}", "agent_config_id": f"agent{k % 2}", "canonical_model": "m", "scaffold": scaffold, "instance_id": "i", "run_index": k,
        "resolved": True, "trajectory": json.dumps({**RECORD, "trajectory_id": f"t{k}", "events": [*RECORD["events"], *broken]}),
    }  # fmt: skip
    broken = [{"type": "tool_result", "status": "error", "error": {"type": "tool_call_not_invoked"}}]
    run = count.from_swe_rebench(RECORD)
    everything = len(run.task) + sum(len(c.text) + len(c.answer) for c in run.calls)  # the broken call at the end sends all of it again
    (tmp_path / "data").mkdir()
    pq.write_table(pa.Table.from_pylist([*(row(k, "swelike") for k in range(20)), row(20, "codex")]), tmp_path / "data" / "x.parquet")
    for each, runs in (("3", 6), ("0", 20)):
        command = [sys.executable, str(ROOT / "measure" / "count.py"), str(tmp_path / "data"), str(tmp_path / "rounds.csv"), "--each", each]
        subprocess.run(command, check=True, capture_output=True)
        with open(tmp_path / "rounds.csv", newline="", encoding="utf-8") as lines:
            rows = list(csv.DictReader(lines))
        assert len(rows) == runs
        assert {(r["calls"], r["looks"], r["look_ups"], r["rounds"], r["needed"], r["broken"]) for r in rows} == {("3", "2", "2", "3", "3", "1")}
        assert {int(r["sent"]) for r in rows} == {count.text_sent(run, count.recorded_rounds(run)) + everything}


def test_the_strict_count_lets_the_next_page_wait():
    page = lambda i, place: {"type": "tool_call", "tool_call_id": i, "tool": "bash", "input": {"command": f"sed -n {place}p alpha.py"}}  # noqa: E731
    text = lambda i: {"type": "tool_result", "tool_call_id": i, "content": "text"}  # noqa: E731
    events = [{"type": "prompt", "messages": [{"content": "fix alpha.py"}]}, page("a", "300,400"), text("a"), page("b", "401,500"), text("b")]
    names = ("trajectory_id", "agent_config_id", "canonical_model", "scaffold", "instance_id", "run_index", "resolved")
    row = count.row({**dict.fromkeys(names, "x"), "trajectory": json.dumps({"trajectory_id": "t", "events": events})})
    assert (row["rounds"], row["needed"], row["needed_strict"]) == (2, 1, 2)


def test_the_run_files_hold_nothing_of_this_computer():
    files = sorted((ROOT / "measure" / "one_by_one").glob("runs_*/*.jsonl"))
    assert len(files) == 118
    private = re.compile(r"one_by_one|system-reminder|\.claude|AppData|C:[/\\]+Users[/\\]+(?![/\\]|user\b)|/c/Users", re.I)
    for path in files:
        assert not private.search(path.read_text(encoding="utf-8")), path.name
