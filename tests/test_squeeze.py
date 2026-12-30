import random

from make import run_of, sh

from wait_for_nothing.needs import needs
from wait_for_nothing.squeeze import early, recorded_rounds, squeeze, text_sent


def rounds(run):
    tight = squeeze(run)
    return [tight.round_of[c.number] for c in run.calls], tight


def test_look_ups_that_need_nothing_move_together():
    run = run_of("fix alpha.py and beta.py", [sh("cat alpha.py", "x")], [sh("cat beta.py", "y")])
    got, tight = rounds(run)
    assert got == [1, 1]
    assert (tight.before, tight.after, tight.for_nothing) == (2, 1, 1)


def test_a_look_up_never_moves_over_a_change():
    run = run_of("fix alpha.py and beta.py", [sh("cat alpha.py")], [sh("pytest -q")], [sh("cat beta.py")])
    assert rounds(run)[0] == [1, 2, 3]


def test_changes_keep_their_order():
    run = run_of("fix alpha.py", [sh("touch a1")], [sh("touch b1")], [sh("touch c1")])
    assert rounds(run)[0] == [1, 2, 3]


def test_a_change_waits_for_all_look_ups_before_it():
    run = run_of("fix alpha.py", [sh("ls", "gamma.py")], [sh("cat gamma.py")], [sh("touch b1")])
    assert rounds(run)[0] == [1, 2, 3]


def test_what_was_asked_together_stays_together():
    run = run_of("fix alpha.py", [sh("touch a1"), sh("touch b1"), sh("cat alpha.py")], [sh("cat alpha.py")])
    assert rounds(run)[0] == [1, 1, 1, 2]


def test_a_change_asked_together_with_a_look_up_does_not_wait_for_it():
    run = run_of("fix alpha.py", [sh("cat alpha.py"), sh("touch b1")], [sh("touch c1")])
    assert rounds(run)[0] == [1, 1, 2]


def test_nothing_moves_over_a_new_message_of_a_person():
    run = run_of("explain alpha.py", [sh("cat alpha.py")], [sh("cat beta.py")], [sh("cat gamma.py")], [sh("cat alpha.py")], told=[(2, "and now gamma.py")])
    assert rounds(run)[0] == [1, 1, 2, 2]


def test_names_the_look_ups_that_could_have_gone_out_earlier():
    run = run_of("alpha.py beta.py", [sh("cat alpha.py")], [sh("cat beta.py")], [sh("touch a")], [sh("cat alpha.py")])
    assert [(call.number, partner) for call, partner in early(run, squeeze(run))] == [(2, 1)]


def test_sent_text_counts_every_round_again():
    run = run_of("12345", [sh("ls", "abc")], [sh("ls", "abc")])
    assert text_sent(run, {1: 1, 2: 2}) == 5 + (5 + 5) + (5 + 10)
    assert text_sent(run, {1: 1, 2: 1}) == 5 + (5 + 10)
    assert text_sent(run_of("12345"), {}) == 5
    run.calls[0].added = "note"
    assert text_sent(run, {1: 1, 2: 2}) == 5 + (5 + 10) + (5 + 15)


def random_run(rng):
    names = [f"name{i}" for i in range(9)]
    messages = []
    for _ in range(rng.randint(1, 9)):
        message = []
        for _ in range(rng.choice([1, 1, 1, 2, 3])):
            word, shown = rng.choice(names), rng.sample(names, rng.randint(0, 3))
            command = rng.choice(["cat {}", "grep -rn {} .", "cat {}", "touch {}", "cd {}"]).format(word)
            message.append(sh(command, " ".join(shown), failed=rng.random() < 0.1))
        messages.append(message)
    return run_of("name0 name1", *messages)


def longest_chain(run):
    """The same number in another way: the longest path through all pairs that must keep their order."""
    needed, calls = needs(run), run.calls
    last = {}
    for b in calls:
        best = 1
        for a in calls[: b.number - 1]:
            if a.turn == b.turn:
                if not (a.looks and b.looks):
                    best = max(best, last[a.number])
                continue
            if a.number in needed[b.number] or not b.looks or not a.looks:
                best = max(best, last[a.number] + 1)
        last[b.number] = best
    return last


def test_random_runs_keep_all_rules_and_cannot_be_shorter():
    rng = random.Random(12)
    shorter = 0
    for _ in range(3000):
        run = random_run(rng)
        tight, was = squeeze(run), recorded_rounds(run)
        for b in run.calls:
            assert tight.round_of[b.number] <= was[b.number]
            for a in run.calls[: b.number - 1]:
                order = not (a.looks and b.looks)
                if a.number in tight.needed[b.number] or (order and a.turn < b.turn):
                    assert tight.round_of[a.number] < tight.round_of[b.number]
                elif order:
                    assert tight.round_of[a.number] <= tight.round_of[b.number]
        assert tight.after == max(longest_chain(run).values())
        shorter += tight.after < tight.before
    assert shorter > 1000
