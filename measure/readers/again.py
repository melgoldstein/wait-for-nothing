"""Asks the program again for its verdict on every pair of key.json. Needs the data (see count.py) and pyarrow.

    python measure/readers/again.py DATA_FOLDER

Run it after a change of the rules. If a verdict changes, the readers' check is no proof for the new rules.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from simple_rules import RULES  # noqa: E402

from wait_for_nothing.needs import needs  # noqa: E402
from wait_for_nothing.runs import from_swe_rebench  # noqa: E402


def main() -> int:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("data", type=Path)
    files = sorted((args.parse_args().data / "python_spring2026").glob("*.parquet"))
    if not files:
        sys.exit("no parquet files in the folder python_spring2026 of this place")
    import pyarrow.parquet as pq

    key = json.loads(Path(__file__).with_name("key.json").read_text(encoding="utf-8"))
    changed = found = 0
    mild = []  # pairs that only the mild rule about the next page calls free
    for source in files:
        names = pq.read_table(source, columns=["trajectory_id"]).column(0).to_pylist()
        for pair in (k for k in key if k["recording"] in names):
            record = pq.read_table(source, columns=["trajectory"], filters=[("trajectory_id", "==", pair["recording"])]).to_pylist()[0]
            run = from_swe_rebench(json.loads(record["trajectory"]))
            a, b = run.calls[pair["a"] - 1], run.calls[pair["b"] - 1]
            now = {rule: "used" if needed_it(run, a, b) else "not used" for rule, needed_it in RULES.items()}
            found += 1
            if a.number not in needs(run)[b.number] and a.number in needs(run, strict=True)[b.number]:
                mild.append(pair["case"])
            if now != pair["says"] or not (a.looks and b.looks):
                changed += 1
                print(pair["case"], "was", pair["says"], "now", now)
    print(f"{found} of {len(key)} pairs found, {changed} verdicts changed")
    print("free only because the next page of a file does not have to wait:", ", ".join(mild) or "none")
    return bool(changed or found < len(key))


if __name__ == "__main__":
    sys.exit(main())
