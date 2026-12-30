"""Builds small runs for the tests. A run is a list of messages, a message is a list of (command, answer)."""

from wait_for_nothing.runs import Call, Run, _looks


def sh(command, answer="ok then", **more):
    return {"tool": "Bash", "input": {"command": command}, "answer": answer, **more}


def tool(name, answer="ok then", failed=False, **given):
    return {"tool": name, "input": given, "answer": answer, "failed": failed}


def run_of(task, *messages, said=(), told=()):
    run = Run("test", "model", task, said=list(said), told=list(told))
    for turn, message in enumerate(messages, 1):
        for c in message:
            run.calls.append(Call(len(run.calls) + 1, turn, c["tool"], c["input"], c["answer"], c.get("failed", False), _looks(c["tool"], c["input"])))
    return run
