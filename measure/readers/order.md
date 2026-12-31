# What a reader was told

Word for word. Only the number of the desk changed. `<folder>` stands for the real path. Every reader was a fresh Claude Opus 5.6
subagent inside Claude Code with high effort. It had to answer with a list: case, verdict, and one or two sentences as a reason.

---

Work only in your folder. Do not use the internet, a browser or a connected service.
Your folder: <folder>/desks/01
It holds five cases from recorded runs of coding agents. In each case folder there are four files:
- 1_before.txt: the task, and everything that the agent did and saw before call A. It can be long: search in it, you do not have to read all of it.
- 2_call_A.txt: call A.
- 3_answer_A.txt: the answer to call A.
- 4_call_B.txt: call B, the next call of the same agent.

The question for each case: did call B use something that only the answer to call A gave?
Look at every part of call B: file names, folders, words that it searches for, line numbers. For each part find out where the agent could have it from: the task, an earlier answer, its own earlier words, general knowledge (usual commands and usual names) or only the answer to call A. It also counts as used when call B makes sense only as a reaction to what the answer to A said, for example because that answer was empty or an error.
Say "used" if call B needed the answer to call A. Say "not used" if the agent could have sent exactly this call B at the same moment as call A, before it saw the answer. Say "unclear" only if you really cannot tell.
