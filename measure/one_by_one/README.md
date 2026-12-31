# Does the prediction come true? The one-by-one test

**The question.** The program looks at a run in which the model asked for one thing at a time, and says: this run used 12
rounds, but it needed only 7. Is that true in practice? If the same model may ask for several things at once, does it
really get by with about so many rounds?

**The test.** Fresh Claude models get a real issue of a real project and a copy of its source code, and have to say which
files must change. Half of them get one more sentence.

| Arm | Extra sentence |
|---|---|
| `one` | Send exactly one tool call in each message, and wait for its answer before you send the next one. |
| `free` | none |

**Fixed before the first run** (see the dates of the commits):

1. Ten issues, three runs for each issue and arm: 60 runs. The issues were chosen by a rule, not by hand
   (`issues.json`): the tasks of the `python_spring2026` part in alphabetical order, without the variants that end with
   `_interface`, one per project, at most 1,500 files in the project, and the real change touches one to four Python files
   outside of tests, documentation and examples. The first ten.
2. The model is Claude Opus 5.6 inside Claude Code, as a subagent with medium effort. Claude Code's own instructions
   (which we cannot switch off) already tell the model that it may send independent calls together.
3. Predicted saving: 1 - (needed rounds of arm `one`) / (used rounds of arm `one`), over all its runs.
   Real saving: 1 - (used rounds of arm `free`) / (used rounds of arm `one`).
4. **The idea is wrong if** one of these is true:
   - the 95% range of the real saving includes zero (bootstrap over the ten issues, 10,000 draws),
   - the program promises too much: the predicted saving is more than 15 points higher than the real one.
5. We also report: how many runs named a file that the real change touched, text read and written by the model, minutes,
   and how many runs of arm `one` broke their rule. They stay in the count.
6. A run that left its folder, used the internet or stopped at a usage limit does not count and is started again.
   We say how often this happened.

## The first try did not show a saving

| | `one` | `free` |
|---|---|---|
| runs that count | 29 | 29 |
| rounds used, mean | 2.72 | 2.48 |
| rounds needed, as the program says | 2.69 | |
| calls, mean | 2.79 | 2.93 |
| named a file of the real change | 27 of 29 | 27 of 29 |
| text read by the model, tokens | 163,000 | 150,000 |
| text written by the model, tokens | 1,004 | 1,004 |
| minutes | 0.28 | 0.26 |

Predicted saving 1% (95% range 0% to 4%), real saving 9% (-1% to 18%). Opus 5.6 packs many look-ups into one shell line
(`sed ...; sed ...; grep ...`). So with one call per message it needed hardly more rounds than without the rule. The range of
the real saving includes zero, so by point 4 this try showed nothing: there was nothing to save. The runs are in `runs_1`.

- 2 of the 29 runs of arm `one` broke their rule and sent more than one call in some message.
- Two runs do not count, because they looked into folders outside of their own. One belongs to arm `one`. It was started
  again and did the same. The other one belongs to arm `free`. We noticed that only after the second try, so it was not started
  again. With it (6 rounds) the real saving is 5% (-2% to 13%), and the result is the same. Both runs are not published, because their
  answers hold text from places outside of their folder.

## The second try

In most public recordings a call holds one simple look-up. So the second try asks for that. Everything else stays as above,
with a new set of issues: the next ten by the same rule. **Fixed before its first run:**

1. Both arms get this sentence: "Every tool call holds one simple look-up: one file or one search. Never put several
   look-ups into one call, for example with ; or && or a loop."
2. Points 1 to 6 count again without a change.
3. We also report how many calls broke the sentence. They stay in the count.

## Result of the second try

| | `one` | `free` |
|---|---|---|
| runs that count | 30 | 30 |
| rounds used, mean | 3.70 | 2.77 |
| rounds needed, as the program says | 3.17 | |
| calls, mean | 3.97 | 5.50 |
| named a file of the real change | 30 of 30 | 30 of 30 |
| text read by the model, tokens | 225,000 | 165,000 |
| text written by the model, tokens | 768 | 937 |
| minutes | 0.23 | 0.21 |

The program predicted a saving of 14% (95% range 4% to 24%). The real saving was 25% (14% to 33%). So the test is passed:
the range of the real saving does not include zero, and the program did not promise too much. It promised too little. One
reason is in the table: a model that may send several calls together also asks for more things at once, just in case.

- 8 of the 30 runs of arm `one` sent more than one call in some message. They stay in the count, as planned. Without them the range
  would include zero: 13% (-7% to 25%). Most of the 8 belong to the issues with the longest runs. If each issue is compared only
  with itself, it is 21% without them.
- No call of this try broke the sentence about simple look-ups. (In the first try there were 1 to 1.3 such calls per run.)
- All 60 runs stayed in their folder.
- The runs are short: two to nine rounds, mostly two to four. Long runs with edits and tests were not tested in this way.

## Two decisions that were not in the plan

**The closing call.** A subagent of Claude Code ends with a call that only hands over its report. The plan did not mention it. The
tables above leave it out, because it is no step of the work. But the commit before the second try still counted it, and the first
commit without it came after the runs. So the numbers *with* this call are the result by the plan, and the main README shows
these. With it the runs have one round more, and the savings are smaller. The files do not hold it. It sends the whole
conversation again, so the free runs of the second try read about 20% less text with it, and not 27%. (Only in two runs of the first try it stood in one
message with other calls and cost no extra round. `score.py` names them.)

| | predicted | real | real without the closing call |
|---|---|---|---|
| first try, 58 runs | 1% | 8% (0% to 16%) | 9% (-1% to 18%) |
| second try, 60 runs | 11% | 20% (10% to 26%) | 25% (14% to 33%) |

**A mistake that we repaired.** In the published runs the real folder names are replaced by `<folder>`. A shell reads `<` and
`>` as signs, so the program first took every shell line with a folder for a change. `score.py` now puts a plain name there.
(`python -m wait_for_nothing` does not do this. So it shows 4 needed rounds instead of 3 for `runs_1/one_06_3.jsonl`.) This
changed the prediction of the first try from 0% to 1%, and nothing in the second.

**What is in the run files.** The task, the model's visible words, its calls with their answers, times and token counts. The
name of the user and all folder paths are replaced: `<folder>` is the folder of the run, `<other folder>` any other place on the
same computer, `<list of folders>` its search path. The closing call and a note of Claude Code about it are left out. The issue texts and the source code in the answers belong to the projects in
`issues.json`.
