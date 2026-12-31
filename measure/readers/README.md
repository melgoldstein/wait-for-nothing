# Are the verdicts right? The readers' check

**The question.** For two look-ups in a row, A and then B, the program says "B needed the answer to A" or "B did not
need it". Do careful readers who know nothing about the program say the same?

**The check.** Fresh Claude models get the task, everything the agent did and saw before A, then A, its answer and B.
They look for the source of every part of B and say "used", "not used" or "unclear". They do not know that there is a
program, what it said, or what we hope for.

**Fixed before the first reader started** (see the date of this commit):

1. 100 pairs, drawn by a program (`make_cases.py`) from `python_spring2026`, the part of the recordings that was not used
   while the rules were written: first an agent, then one of its runs, then a pair in it, all by chance. Only pairs with at
   most 100,000 letters before A (task, calls and answers, without the words that the agent wrote). The pairs are not sorted by verdict, so the shares are what a user would meet.
2. Every pair is read by two readers. If they do not agree, a third one decides. "Unclear" counts against the program.
3. The same pairs are given to three simpler programs (`simple_rules.py`):
   - *always free*: look-ups in a row never need each other,
   - *new name*: B needed A when B holds a name that A's answer showed first,
   - *shared name*: B needed A when any name of B stands in A's answer.
4. **The rules are not good enough if** fewer than 80% of our "did not need it" verdicts are confirmed, or if *always
   free* is confirmed as often as ours (95% range of the difference includes zero, bootstrap over tasks, 10,000 draws).
5. If one of the simpler programs is as right as ours and finds as much, we say so on the first screen of the README.

**An earlier round for building.** The rules were written and repaired with 80 pairs from the other part of the recordings
(`multilingual_2026_07`): 60 drawn by the verdict of the first rules (40 free, 20 needed, two readers each) and 20 with places
in a file (one reader each). The pass mark for going on was set before: 80% of the 40 free verdicts confirmed. It was 90%
(36 of 40). Everything is in `building_round.json`. These numbers do not count as proof, because the rules were changed after them.

## Result (29 December 2026)

40 fresh readers (Claude Opus 5.6 inside Claude Code), 5 pairs on each desk, and one more reader for the
three pairs without a majority, with two others mixed in. What we told them, word for word: [order.md](order.md).
The first two readers agreed in 97 of 100 pairs. They say: in 63 of 100 pairs the second look-up did not need the first answer.

| Rule | calls free | confirmed | finds | agrees with the readers |
|---|---|---|---|---|
| **ours** | 61 | **87%** (78 to 95) | 84% (74 to 94) | 82% (74 to 90) |
| new name | 78 | 77% (67 to 86) | 95% (89 to 100) | 79% (71 to 87) |
| always free | 100 | 63% (52 to 73) | 100% | 63% (52 to 73) |
| shared name | 22 | 59% (39 to 79) | 21% (11 to 32) | 41% (31 to 52) |

- **The check is passed:** 87% is over 80%, and 24 points (15 to 34) better than *always free*.
- *New name* is the opponent to take seriously. It is ten lines long. Its "did not need it" is wrong in 18 of 78 cases, ours
  in 8 of 61: 10 points of difference (3 to 18). But it finds more of the free pairs, and overall it agrees with the readers
  about as often as we do (3 points, -6 to 12). Only ours gets the share right: 61 free pairs against 63 of the readers,
  where *new name* says 78.
- In the 8 cases where we were wrong, the agent mostly read on where an answer was cut off, or picked the one file with a hit
  out of names that it knew already. In 10 cases we were too careful: 3 times the program took the next step for a reaction to an
  empty or failed answer, 3 times it asked for a place in a file, 4 times it tied the step to a word or to the folder.
- 17 of the 100 pairs come from Claude Code and Cursor, whose recordings do not show which calls were sent together. Without them
  the program calls 51 pairs free, and 88% of these are confirmed (79 to 96).

`key.json` holds the verdicts of the programs, `votes.json` every vote with its reason, `scores.json` all numbers.
