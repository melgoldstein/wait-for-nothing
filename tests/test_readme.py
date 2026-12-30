"""The numbers of the README must be the numbers of the stored results."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())


def stored(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def percent(share):
    return f"{100 * share:.0f}"


def says(*texts):
    for text in texts:
        assert text in README, text


def test_the_count():
    s = stored("results/summary.json")
    low, high = map(percent, s["waited_for_nothing_95"])
    says(
        f"In {s['runs']:,} public recordings of {s['agents']} coding agents, {percent(s['waited_for_nothing'])} of 100 rounds waited for nothing**",
        f"(95% range {low} to {high}). Their set-up",
        f"would have got {percent(s['less_text_sent'])}% less text",
        f"and there the share is {percent(s['waited_for_nothing_in_the_part_that_the_rules_were_built_on'])}%",
        f"had never seen, it is {percent(s['waited_for_nothing_in_the_part_that_the_rules_never_saw'])}%. The {percent(s['waited_for_nothing'])}% is both",
        f"In {percent(s['rounds_with_a_broken_call'] / s['rounds'])}% of the trips the set-up found no call",
        f"So the {percent(s['waited_for_nothing'])} rounds *could* have been saved",
        f"counts the {s['runs']:,} runs again",
        f"In the middle run it is {percent(s['median_run'])} of 100",
        f"If agents are drawn instead of tasks, the main range is {' to '.join(map(percent, s['waited_for_nothing_95_when_agents_are_drawn']))}.",
        f"the main number is {percent(s['waited_for_nothing_if_the_next_page_has_to_wait'])} of 100",
    )
    with open(ROOT / "results" / "by_agent.csv", newline="", encoding="utf-8") as lines:
        agents = {r["agent"]: r for r in csv.DictReader(lines)}
    newest = {r["model"]: r for r in agents.values() if r["scaffold"] == "swelike"}
    says(f"there are {len(agents)} agents, but {len({r['model'] for r in agents.values()})} models")
    for name, model in {"GPT-5.6 Sol": "gpt-5.6-sol", "Qwen3.6-27B": "qwen3.6-27b"}.items():
        says(f"{name} packs {float(newest[model]['look_ups_per_command']):.1f}")
    says("look-ups into each command that only looks")
    says(
        f"{100 * float(newest['gpt-5.6-sol']['waited_for_nothing']):.1f}% of its rounds",
        f"and it is {100 * float(newest['qwen3.6-27b']['waited_for_nothing']):.1f}%",
    )
    with open(ROOT / "results" / "rounds.csv", newline="", encoding="utf-8") as lines:
        rows = list(csv.DictReader(lines))
    more = sum(int(r["calls"]) + int(r["broken"]) - int(r["rounds"]) for r in rows)  # calls beside another call
    readable = sum(int(r["rounds"]) - int(r["broken"]) for r in rows)
    says(f"In {100 - 100 * more / readable:.1f}% of the messages with a command there is only one")
    says(f"for the {len(newest)} agents of July 2026")
    first, second = sorted(agents.values(), key=lambda a: -float(a["broken_calls"]))[:2]
    assert (first["model"], second["model"]) == ("deepseek-v3.2", "qwen3.5-35b-a3b")
    says(f"(DeepSeek V3.2: {percent(float(first['broken_calls']))}%, Qwen3.5-35B: {percent(float(second['broken_calls']))}%)")
    assert agents["swelike-py/glm-52"]["model"] == "mimo-v2.5-pro"
    flash, older = agents["swelike-py/gemini-3-5-flash-tools"], agents["swelike-py/qwen-36-27b"]
    looks = [percent(float(a["commands_that_only_look"])) for a in (flash, older)]
    says(
        f"(Qwen3.6-27B: {100 * float(older['waited_for_nothing']):.1f}%). There Gemini",
        f"packs {float(flash['look_ups_per_command']):.1f}, too, but only {100 * float(flash['waited_for_nothing']):.1f}% of its",
        f"only {looks[0]}% of its commands just look (Qwen3.6-27B: {looks[1]}%)",
    )


def test_the_readers():
    s = stored("measure/readers/scores.json")
    ours = s["rules"]["ours"]
    low, high = map(percent, ours["confirmed_range_95"])
    says(f'**{percent(ours["confirmed"])}%** of its "did not need it" verdicts (95% range {low} to {high})')
    for name, rule in {"**this program**": "ours", "new name:": "new name", "always free:": "always free", "shared name:": "shared name"}.items():
        r = s["rules"][rule]
        row = next(line for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines() if line.startswith(f"| {name}"))
        numbers = [cell.strip(" *%") for cell in row.split("|")[2:5]]
        assert numbers == [str(r["called_free"]) + (" of 100" if rule == "ours" else ""), percent(r["confirmed"]), percent(r["found"])]
    says(
        f"({percent(ours['agree'])}% and {percent(s['rules']['new name']['agree'])}%)",
        f"The readers call {s['readers_say']['not used']} of the {s['pairs']} pairs free",
    )


def test_the_one_by_one_runs():
    for number, line in (
        (1, "| first try, 10 issues, {runs} runs | {predicted}% | {real}% ({low} to {high})"),
        (2, "| second try, 10 new issues, {runs} runs | {predicted}% | **{real}%** ({low} to {high})"),
    ):
        runs = stored(f"measure/one_by_one/scores_{number}.json")["runs"]
        s = stored(f"measure/one_by_one/scores_{number}.json")["with_the_closing_call"]
        low, high = map(percent, s["real_range_95"])
        says(line.format(runs=sum(runs.values()), predicted=percent(s["predicted_saving"]), real=percent(s["real_saving"]), low=low, high=high))
    free = [r for n in (1, 2) for r in stored(f"measure/one_by_one/scores_{n}.json")["each"] if r["arm"] == "free"]
    assert sum(r["used"] - r["needed"] for r in free) == 0
    says(f"In our own {len(free)} runs of that kind, the program found no needless round")
    says(f"in the {len(free)} runs of test 2 without the extra rule, the program finds no needless round in {sum(r['used'] for r in free)}")


def test_the_closing_call():
    text = (ROOT / "measure" / "one_by_one" / "README.md").read_text(encoding="utf-8")
    for number, name in ((1, "first try, 58 runs"), (2, "second try, 60 runs")):
        s = stored(f"measure/one_by_one/scores_{number}.json")
        real = [f"{percent(x['real_saving'])}% ({' to '.join(percent(v) + '%' for v in x['real_range_95'])})" for x in (s["with_the_closing_call"], s)]
        assert f"| {name} | {percent(s['with_the_closing_call']['predicted_saving'])}% | {real[0]} | {real[1]} |" in text
    low, high = map(percent, s["real_range_95"])
    says(f"{percent(s['predicted_saving'])}% were predicted in the second try, and the real saving was {percent(s['real_saving'])}% ({low} to {high})")


def test_the_runs_that_broke_their_rule():
    s = stored("measure/one_by_one/scores_2.json")
    says(f"{s['runs_of_one_with_more_than_one_call_in_a_message']} of the {s['runs']['one']} runs with the rule broke it")
    kept = s["without_these_runs"]
    low, high = map(percent, kept["with_the_closing_call"]["real_range_95"])
    says(f"Without them the range would include zero: {percent(kept['with_the_closing_call']['real_saving'])}% ({low} to {high})")
    low, high = map(percent, kept["real_range_95"])
    text = " ".join((ROOT / "measure" / "one_by_one" / "README.md").read_text(encoding="utf-8").split())
    assert f"would include zero: {percent(kept['real_saving'])}% ({low}% to {high}%)" in text
    assert f"it is {percent(kept['real_saving_issue_by_issue'])}% without them" in text
    assert f"read about {percent(s['less_read_with_the_closing_call_at_most'])}% less text with it, and not {percent(s['less_read'])}%" in text


def test_the_searches_and_the_tokens():
    lines = (ROOT / "docs" / "searches.md").read_text(encoding="utf-8").splitlines()
    says(f"We made {sum(line.startswith('- ') for line in lines)} searches")
    s = stored("measure/one_by_one/scores_2.json")
    mean = s["mean"]
    more = percent(mean["free"]["wrote"] / mean["one"]["wrote"] - 1)
    says(f"({mean['free']['calls']:.1f} instead of {mean['one']['calls']:.1f} in each run) and wrote {more}% more tokens.")
    says(f"It read fewer: {percent(s['less_read'])}% without the last round, about {percent(s['less_read_with_the_closing_call_at_most'])}% with it.")


def test_the_broken_rules():
    from break_it import BREAKS

    says(f"breaks the rules in {len(BREAKS)} ways, one after the other")
