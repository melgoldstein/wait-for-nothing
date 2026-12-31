# wait-for-nothing

An AI agent asks one thing, waits for the answer, then asks the next thing. **How often did the next step need that answer?**

**In 1,228 public recordings of 41 coding agents, 27 of 100 rounds waited for nothing** (95% range 25 to 28). Their
set-up is made for one command per message. Where a model may send several calls together, much less is wasted. A round is one trip
to the model, and each trip sends the whole conversation again. Without the needless ones, the models would have got 23% less text.

![A recorded run of Claude Opus 5. Its 35 steps fall from 35 rounds to 19.](docs/run.svg)

This program reads a recorded run. For every step it finds the earlier answers that the step really used. Then it pushes the
run together until only the necessary waiting is left.

Is the program right? Blind readers (fresh Claude models, no people) judged 100 random pairs of neighbouring look-ups (steps that
only read, list or search), from recordings that it had never seen. They confirmed **87%** of its "did not need it" verdicts (95%
range 78 to 95).

```
git clone https://github.com/melgoldstein/wait-for-nothing
cd wait-for-nothing
python -m wait_for_nothing
```

Python 3.11 or newer. No packages, no account, about a second. A page opens with the run from the picture: point at a step
and see what it had to wait for. To look at your own agent, give it a session file of Claude Code:

```
python -m wait_for_nothing ~/.claude/projects/PROJECT/SESSION.jsonl
```

The page is one file on your disk, and nothing is sent anywhere. `--no-browser` writes it without opening it.

**The biggest limits:** a model that may send several calls together waits much less for nothing. In our own 59 runs of that kind,
the program found no needless round. And it sees names, not thoughts. An answer can change the plan of an agent and leave no name
in the next step. So the 27 rounds *could* have been saved. That does not promise that a model would do it.

## Who waits most

![Share of rounds that waited for nothing, for the 13 agents of July 2026](docs/agents.svg)

We took 30 random runs of each agent from a public data set. (Two runs without a single step are left out.) An agent is a model
in a set-up: there are 41 agents, but 29 models. The 27 of 100 are a share of all rounds, so long runs weigh more. In the middle
run it is 21 of 100.

In 99.8% of the messages with a command there is only one. A model can still save rounds there, if it puts several look-ups into one
command. GPT-5.6 Sol packs 3.7 look-ups into each command that only looks, and 6.4% of its rounds wait for nothing. Qwen3.6-27B
packs 1.0, and it is 42.4%.

The chart shows the newest part of the data, July 2026. The older part has other tasks, all in Python, and lower shares
(Qwen3.6-27B: 30.4%). There Gemini 3.5 Flash packs 1.0, too, but only 10.1% of its rounds wait for nothing. One likely reason: only
33% of its commands just look (Qwen3.6-27B: 57%), and only look-ups can be saved. All 41 agents:
[results/by_agent.csv](results/by_agent.csv). (The names come from the data set. It gives its agent glm-52 the model MiMo V2.5 Pro.)

So if you build agents:

- Let the model send several calls in one message, and run them side by side.
- If your set-up takes one command per message, tell the model: "Put look-ups that do not need each other into one command."
  We did not test this sentence. Others report both: up to 30% fewer turns, and almost no effect (the first paper and the
  marv issue under [Closest projects](#closest-projects)).

## How it works

The idea comes from processors. A processor can run two instructions side by side when the second does not use the result of
the first. In 1991 David Wall took recorded programs and measured how much of them could run side by side at best
([Limits of Instruction-Level Parallelism](https://doi.org/10.1145/106972.106991)). Here an instruction is a step of the agent,
and what it uses are the names in it.

1. **Names.** For each name in a step, such as `raycluster_controller.go`, the program asks: where was it seen first? In the
   task or in the agent's own words: no need to wait. In the answer to step 7: this step had to wait for step 7.
2. **Places in a file.** `sed -n 440,520p parser.py` holds no new name. It needs the first answer that showed a line number
   from 440 to 520. Without one, it needs the last answer about this file.
3. **Reactions.** After an answer that failed, was empty or held nothing but errors, the next step counts as a reaction to it.
   And `cat parser.py` needs the last `cd`, if there was one.
4. **Order.** Only look-ups may move: read, list, search. They never move over a change or over a new message of a person.
   Edits, tests, builds, `sleep` and everything that the program does not know keep their place.
5. **Doubt.** A name that nobody wrote before is looked for inside longer names and cut into its words: `test_indexing` needs
   the answer that first showed "indexing". In doubt, the step had to wait.

One rule is mild: reading on. After `sed -n 360,439p parser.py`, the lines from 440 count as "did not need it", because the agent
could have asked for both pages at once. The page right before counts in the same way. But a page that begins at line 1 is not
remembered: the page after it counts as "had to wait". Only one of the 100 pairs below depends on this rule, and there the
readers did not agree with it. Without the rule, the main number is 26 of 100.

The rounds that were needed are the longest chain of steps that had to wait for each other.
The part to read is [needs.py](wait_for_nothing/needs.py), about 240 lines.

## Is it true?

**Test 1: do careful readers agree?** They saw the task, everything before step A, then A, its answer and step B, and had to
find out where B got its names from. They did not know that a program exists. The plan was committed before the first reader
started, with the results that would have proved us wrong ([plan and all votes](measure/readers)).

*Free* means: step B did not need the answer to A. *Right*: so many of these verdicts were confirmed by the readers. *Finds*: so many
of the pairs that the readers call free were found.

| Rule | calls free | right | finds |
|---|---|---|---|
| **this program** | 61 of 100 | **87%** | 84% |
| new name: B holds a name that A's answer showed first | 78 | 77% | 95% |
| always free: look-ups never need each other | 100 | 63% | 100% |
| shared name: B holds any name from A's answer | 22 | 59% | 21% |

The readers call 63 of the 100 pairs free. The ten-line rule *new name* is a strong opponent: it finds more, but it is wrong
in 18 of 78 cases, we are in 8 of 61. All in all both agree with the readers about equally often (82% and 79%).
After this check we repaired mistakes in the program. That changed none of its 100 verdicts
([again.py](measure/readers/again.py) asks for them again).

**Test 2: does a real model get by with fewer rounds?** Claude Opus 5.6 had to find the files to change for real issues:
half of the runs with one call per message, half without that rule ([plan and all runs](measure/one_by_one)).

| | predicted saving | real saving |
|---|---|---|
| first try, 10 issues, 58 runs | 1% | 8% (0 to 16): **no saving shown** |
| second try, 10 new issues, 60 runs | 11% | **20%** (10 to 26) |

In the first try Opus packed so many look-ups into one shell line that nothing was left to save. In the second try both groups
were told to use simple look-ups, as the models in most public recordings do. Every run of the second try still named a file
of the real change. 8 of the 30 runs with the rule broke it at least once. They stay in the count, as the plan says. Without them
the range would include zero: 10% (-5 to 19).

The runs of the second try are short: three to ten rounds. The last round only hands over the report. Without it, 14% were predicted in the second
try, and the real saving was 25% (14 to 33). The model made more calls when it was free (5.5 instead of 4.0 in each run) and wrote
22% more tokens. It read fewer: 27% without the last round, about 20% with it.

**A test that we stopped.** We hid the answer to A and let a model send its next look-ups. A hit means: it asked for B without
that answer. Our plan asked for twice as many hits in the free pairs as in the others. In ten practice runs the free pairs had 75%
hits and the others 60%, so it would have failed. We looked at why, and took test 2 instead. [Plan, practice runs and the reason](measure/hidden_answer).

## Limits

- It reads names. A change of plan, a cut-off answer or "the third file looked better" can stay invisible. A name counts as the
  agent's own when the agent has said it before, even if an answer gave it the idea. Names with one or two letters and numbers
  with fewer than five digits are skipped. And it does not know that a file can change on its own while a build is running.
- "Less text" counts the letters of the task, the calls and the answers that the model gets in a run. This includes the trip
  after the last answer, in which the agent ends its work. The words that the agent wrote between its calls are left out. Most of
  this text comes from a cache at a lower price, so a bill falls by less.
- The ranges come from drawing whole tasks again and again. So they hold for these 41 agents. If agents are drawn instead of
  tasks, the main range is 24 to 30.
- The 100 pairs have at most 100,000 letters before them, so most come from the early part of a run. 17 come from Claude Code and
  Cursor. Without them the 87% are 88%.
- The main number belongs to a set-up with one command per message. Where a model may send several calls together, much less
  is left: in the 59 runs of test 2 without the extra rule, the program finds no needless round in 155.
- The recordings of Claude Code, Cursor, Codex and Junie in the same data set do not show which calls were sent together.
  They are not in the count.
- The rules were built on the newest part of the recordings, and there the share is 32%. In the older part, which they had never
  seen, it is 23%. The 27% is both together. The 100 pairs come from the older part.
- In 3% of the trips the set-up found no call that it could read (DeepSeek V3.2: 34%, Qwen3.5-35B: 32%). They count as needed.
- Readers and test subjects were Claude models inside Claude Code. It brings its own instructions and settings, and we could not
  choose them. No people read the pairs.
- All tests pass on Windows, and on Windows and Linux in the test run on GitHub. macOS: not tested.

## Closest projects

**The closest one is a paper of November 2026,** [System Optimizations for Cost-Efficient Agent Harnesses](https://arxiv.org/abs/2611.12122).
There a model labels which earlier turns each turn of a recorded run needs. The result is of the same kind as ours: on
average 1.3 steps could run side by side in short runs, 2.7 in long ones. The paper uses the graph to cut old text. It also tells agents to
send calls together: up to 30% fewer turns, but in one test the cost rose by 2%, among other things because the model asked for
more. It also looks for later mentions of paths and numbers: 36% of the answers were never used. What is different here: names
and places decide what a step needed, not a model, so you can look up the reason for every step. We compare 41 agents. And blind
readers checked the verdicts.

Other parts of the idea are known, too:

- **Links between a call and the answer that showed its input.** [When Agents Look the Same](https://arxiv.org/abs/2604.21255)
  and [GRADE](https://arxiv.org/abs/2606.22741) also use the longest chain of such links, to compare models and to predict
  failures. [AgentTrails](https://arxiv.org/abs/2607.18816) draws the links. [TraceCompiler](https://arxiv.org/abs/2608.02680)
  finds them by values, tests them (93% precision, 94% recall on one data set) and turns runs into fixed workflows.
- **How many steps could be folded.** An [issue in marv](https://github.com/Flologix/marv/issues/215) folds neighbouring
  look-ups in 9,002 recorded steps and gets about 20% as an upper bound, 30% on SWE-bench. It does not ask which ones needed each
  other. A new sentence in the prompt hardly helped there: messages with several calls rose from 3% to 5%, and the runs had no
  fewer steps. A reminder during the run gave 5% fewer steps, nearly all of it in one of two tries.
  [SPORK](https://arxiv.org/abs/2607.03333) says in one sentence that 15 to 25% of calls could run beside the call before them,
  but not how that was counted. [TraceLab](https://github.com/uw-syfi/TraceLab) counts how many calls agents send together
  today, in 4,300 sessions of Claude Code and Codex.
- **Steps that were not needed at all.** In [CARE-PO](https://arxiv.org/abs/2611.12125) a model judges 221 runs: 68% of the calls
  could be deleted or merged with a neighbour. [RedundancyBench](https://arxiv.org/abs/2605.29893) marks redundant steps in 1,920
  runs. [OSWorld-Human](https://arxiv.org/abs/2506.16042) has a path written by hand for each of 369 desktop tasks, with groups of
  actions that fit one screenshot: the best agents take 2.7 to 4.3 times more steps than necessary. We ask something else: a step
  may be useful, but did it have to wait?
- **Why rounds matter.** [TurnCost](https://arxiv.org/abs/2610.15093) computes the cost of 600 public runs: the number of turns
  explains 84% of the differences (variance of the log cost). It does not say which turns were needed.
- **Doing it live.** [LLMCompiler](https://github.com/SqueezeAILab/LLMCompiler) plans calls first and runs independent ones side
  by side. [TomasuLLM](https://arxiv.org/abs/2609.38201) starts calls out of order and gives an upper bound for the gain in time
  (1.3 to 1.7 times). These change the agent. This program reads runs that already happened.
- **Shorter training data.** [Dependency-Aware Trajectory Refinement](https://arxiv.org/abs/2609.18417) asks a model which rounds
  are independent and merges them.

We made 82 searches ([the list](docs/searches.md)). We did not find a count of used against needed rounds that gives a reason for
every step and tests whether its verdicts are right.

## Check the numbers yourself

| Command | What it does |
|---|---|
| `uv run pytest` | tests, about a minute. Without [uv](https://docs.astral.sh/uv/): `python -m pip install pytest`, then `python -m pytest` |
| `uv run python tests/break_it.py` | takes 10 to 30 minutes: breaks the rules in 147 ways, one after the other. Each time a test must fail |
| `python measure/readers/score.py` | test 1 from the stored votes |
| `python measure/readers/again.py DATA` | asks the program again for its 100 verdicts (needs pyarrow and the data) |
| `python measure/one_by_one/score.py 2` | test 2 from the stored runs (`1` for the first try) |
| `python measure/summary.py` | the main numbers and the chart from [results/rounds.csv](results/rounds.csv) |
| `python measure/count.py DATA results/rounds.csv --each 30` | counts the 1,228 runs again (needs pyarrow, 0.7 GB of data and some minutes) |

DATA is a copy of [nebius/SWE-rebench-leaderboard-trajectories](https://huggingface.co/datasets/nebius/SWE-rebench-leaderboard-trajectories)
(CC-BY-4.0) by Ibragim Badertdinov and Alexander Golubev ([their paper](https://arxiv.org/abs/2611.17440)). The demo run and the
names in the results come from there. All notices: [THIRD_PARTY.md](THIRD_PARTY.md).

## Who made this

Claude Opus 5.6 wrote the code, the tests and this text, working in Claude Code for Mel Goldstein, in December 2026. In the
published runs, the user name and all folder paths are replaced by `<folder>`, `<other folder>` or `<list of folders>`. MIT licence.
