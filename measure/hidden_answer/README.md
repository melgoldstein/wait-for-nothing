# Can the model really ask earlier? The hidden answer test

**The question.** `needs.py` looks at a finished run and says: this look-up did not need the answer before it.
That is easy to say afterwards. Could a real model have asked for it at that moment, without the answer?

**The test.** We take a recorded run and stop it at two look-ups in a row, A and then B. A fresh model gets everything
up to A, but instead of A's answer it reads: "still running". It may send off up to five more look-ups now. Then we
count whether B is among them.

**Fixed before the first measurement** (see the date of this commit):

1. Two groups of pairs. *Free*: the program says that B could have gone out together with A or earlier.
   *Chained*: the program says that B needed A's answer. Both groups come from the same agents and the same places in the
   runs (A is one of the steps 2 to 15, and everything before it has at most 40,000 letters).
2. A program decides if B is among the suggestions, not a person (`score.py`): a suggestion hits B when it names one of
   the files that B opened. If B names no file, it must name one of the words that B searched for, or else the folder.
3. Every model run gets four pairs from four different tasks, two of each group, in random order. At least 30 runs.
4. **The idea is wrong if** one of these is true:
   - free pairs are not hit at least twice as often as chained pairs,
   - the 95% range of the difference includes zero (bootstrap over tasks, 10,000 draws),
   - fewer than one in four free pairs are hit. Then the waiting may be useless afterwards, but no model could know it.
5. Chance: every pair is also scored against the suggestions for other pairs. This is how often B is hit by luck.
6. The final cases come from the part of the data that was not used while the rules were written: `python_spring2026`.
   The rules were written on `multilingual_2026_07`.

## We stopped this test (29 December 2026)

Before the 30 runs that count, ten practice runs were made with 40 pairs from `multilingual_2026_07`, to see whether the test
works at all. It does not:

| | free pairs | chained pairs |
|---|---|---|
| B was among the suggestions | 15 of 20 = 75% (95% range 55% to 93%) | 12 of 20 = 60% (38% to 81%) |
| by luck (suggestions for another task) | 6% | 2% |

Point 4 asks for at least twice as many hits in the free pairs. 75% against 60% is far from that, so with these numbers the
test would have failed. We looked at the 12 hits in chained pairs. In 6 of them the file of B was known before A, and only
something else came from the answer, mostly the place in the file. Point 2 counts the file and cannot see that. In 3 the model
guessed a file name that only the answer had shown. The other 3 are searches for words. So a hit does not say that the answer
to A was not needed, and this test cannot tell the two groups apart.

We did not run the 30 runs. We took another test instead, in which the model really does the work with fewer rounds
([one_by_one](../one_by_one)). This is a change of plan after a bad practice result, so you should know about it.

`practice.json` holds the 40 pairs with the suggestions. The programs that drew and scored them are in commit 5404863
(`git show 5404863:measure/hidden_answer/score.py`). They used the first version of the rules.
