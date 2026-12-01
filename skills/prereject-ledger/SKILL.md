---
name: prereject-ledger
description: Records prereject's prediction for an application before it is submitted, then the real result when it arrives, and shows how often a high score actually passed. Keeps the tool honest: the score is a fixing aid, and the ledger is how you find out whether it predicts anything for you. Use when the user says "record this before I submit", "I got the result", "I got rejected / accepted", "how accurate has this been".
argument-hint: "predict | outcome <id> pass|fail | show"
---

# prereject-ledger

The ledger lives at `~/.prereject/ledger.json`, shared across projects and
never uploaded. Script: `<this skill's directory>/scripts/ledger.py`.

## Before submitting

`python3 <script> predict prereject/review.json` — prints an id. Tell the user
to keep it (it also appears in `show`).

## When the result arrives

`python3 <script> outcome <id> pass|fail --stage document|interview|final`

If the user does not know the id, run `show` and match by program name.

## Checking the record

`python3 <script> show` — every entry, plus how many applications scored 80+
and how many of those actually passed.

Read the numbers back plainly. If high scores have been failing, say so: it
means the panel is too generous for this kind of program, and the user should
weigh the rejections more than the score.

## Why this exists

The people who built prereject recorded their own predictions. Their first
two decided entries both scored high internally (88/100 and 92/105) and
were both cut at the first stage. A review that never meets real results
drifts optimistic. Writing the prediction down first is the only way to see it.
