#!/usr/bin/env python3
"""prereject ledger — write the prediction down before the result arrives.

  ledger.py predict <review.json> [--ledger PATH]
      Records the program, score and standing from a review. Prints the id.
  ledger.py outcome <id> pass|fail [--stage document|interview|final] [--ledger PATH]
      Records the real result for that id.
  ledger.py show [--ledger PATH]
      Prints every entry and how often a high score actually passed.

Default ledger: ~/.prereject/ledger.json (shared across projects, never
uploaded). Standard library only. Python 3.8+.
"""
import datetime
import json
import os
import sys
import uuid

DEFAULT = os.path.join(os.path.expanduser("~"), ".prereject", "ledger.json")
STAGES = ("document", "interview", "final")
HIGH = 80


def _args(argv):
    path = DEFAULT
    rest = []
    stage = "document"
    i = 0
    while i < len(argv):
        if argv[i] == "--ledger" and i + 1 < len(argv):
            path = argv[i + 1]
            i += 2
        elif argv[i] == "--stage" and i + 1 < len(argv):
            stage = argv[i + 1]
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    return path, stage, rest


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else []


def save(path, entries):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def predict(entries, review, today=None):
    v = review.get("verdict") or {}
    sel = review.get("selection") or {}
    entry = {
        "id": uuid.uuid4().hex[:8],
        "program": str(review.get("programName") or "unnamed")[:120],
        "mode": "selection" if review.get("mode") == "selection" else "scored",
        "score": int(v.get("improvementScore") or 0),
        "standing": sel.get("verdict") or v.get("standing") or "",
        "predictedOn": (today or datetime.date.today()).isoformat(),
        "outcome": "pending",
        "stage": "",
    }
    entries.append(entry)
    return entry


def record_outcome(entries, entry_id, outcome, stage):
    if outcome not in ("pass", "fail"):
        raise ValueError("outcome must be pass or fail")
    if stage not in STAGES:
        raise ValueError("stage must be one of " + ", ".join(STAGES))
    for e in entries:
        if e["id"] == entry_id:
            e["outcome"] = outcome
            e["stage"] = stage
            return e
    raise KeyError(entry_id)


def summarize(entries):
    decided = [e for e in entries if e["outcome"] in ("pass", "fail")]
    high = [e for e in decided if e["score"] >= HIGH]
    return {
        "decided": len(decided),
        "pending": len(entries) - len(decided),
        "highDecided": len(high),
        "highPassed": sum(1 for e in high if e["outcome"] == "pass"),
    }


def show(entries):
    if not entries:
        return "Ledger is empty. Run `ledger.py predict prereject/review.json` before you submit."
    lines = ["| id | program | score | standing | predicted | result |", "|---|---|---|---|---|---|"]
    for e in entries:
        result = e["outcome"] + (" (%s)" % e["stage"] if e["stage"] else "")
        lines.append("| %s | %s | %d | %s | %s | %s |" % (e["id"], e["program"].replace("|", "/"), e["score"], e["standing"], e["predictedOn"], result))
    s = summarize(entries)
    lines.append("")
    lines.append("%d decided, %d pending." % (s["decided"], s["pending"]))
    if s["highDecided"]:
        lines.append("Scored %d+ and decided: %d. Of those, passed: %d." % (HIGH, s["highDecided"], s["highPassed"]))
    return "\n".join(lines)


def main(argv):
    path, stage, rest = _args(argv[1:])
    if not rest or rest[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    entries = load(path)
    cmd = rest[0]
    if cmd == "predict" and len(rest) == 2:
        with open(rest[1], encoding="utf-8") as f:
            e = predict(entries, json.load(f))
        save(path, entries)
        print("recorded %s: %s, score %d, %s" % (e["id"], e["program"], e["score"], e["standing"]))
        return 0
    if cmd == "outcome" and len(rest) == 3:
        e = record_outcome(entries, rest[1], rest[2], stage)
        save(path, entries)
        print("updated %s: %s at %s" % (e["id"], e["outcome"], e["stage"]))
        return 0
    if cmd == "show":
        print(show(entries))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
