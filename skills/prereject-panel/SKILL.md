---
name: prereject-panel
description: The core of prereject. Builds a review panel for one specific program — one independent judge sub-agent per scoring criterion, a rejection hunter that looks for the eight reasons applications get cut outside the score sheet (eligibility, missing items, self-defeating sentences, overclaiming, unsupported numbers, being forgettable…), and a selector for programs without points. Each member works in a fresh context and writes JSON; a script merges them with worst-case rules and writes a report where every rejection comes with a quote and a sentence the applicant can paste in. Use when the user says "review my application", "why would this get rejected", "score this against the criteria", "pre-review my grant / hackathon / accelerator submission".
argument-hint: "[--strict] (runs the whole panel twice and keeps the worse result)"
---

# prereject-panel

Requires `prereject/program.json` and `prereject/submission.txt` (from
`prereject-intake`). If either is missing, run `prereject-intake` first.

The panel's job is to find why this submission gets rejected — before the
real judges do. It does not help the submission pass, and it never predicts
the result.

## Step 1 — prepare

1. Read `prereject/program.json`. Count the criteria (N).
2. Resolve absolute paths for these files; members receive paths, not pasted
   text:
   - RULES = `<this skill's directory>/references/rejection-rules.md`
   - PROGRAM = `prereject/program.json`
   - SUBMISSION = `prereject/submission.txt`
   - STRUCTURE = `prereject/structure.md` (may not exist)
3. `mkdir -p prereject/judges`. Remove stale `prereject/judges/*.json`,
   `hunter.json`, `selection.json`, `claims.json` and `review.json` from an
   earlier run, so old verdicts cannot leak into this one.

## Step 2 — launch the whole panel in ONE message

Launch these as **general-purpose** sub-agents, all in a single message so
they run in parallel. Never use a fork or any agent that inherits this
conversation — each member must judge cold, without seeing your opinion or
the other members.

- **N judges** — one per criterion, brief from `references/judge.md`, output
  `prereject/judges/NN-<slug>.json` (`NN` = 01, 02 … in criterion order).
- **1 hunter** — brief from `references/hunter.md`, output `prereject/hunter.json`.
- **1 selector** — only when `mode` is `"selection"`, brief from
  `references/selector.md`, output `prereject/selection.json`.
- **1 evidence auditor** — if the sibling skill directory
  `../prereject-evidence/` exists, brief from
  `../prereject-evidence/references/claims-auditor.md`, output
  `prereject/claims.json`.

Each brief file has a template; fill in the absolute paths and the criterion
before sending. The brief must stand alone — the member cannot see this
conversation.

Tell the user how many members are running and roughly how many tokens a
panel takes (N + 2 or 3 sub-agents, each reading the submission once).

## Step 3 — check, then merge

1. Check every expected file exists and is valid JSON. If a member failed,
   relaunch only that member once. If it fails again, continue without it
   and say so in the report.
2. Run `python3 <this skill's directory>/scripts/merge.py assemble prereject`.
   It writes `prereject/review.json`:
   - improvement score = points-weighted average of the judges (plain average
     when points are missing),
   - rejections from judges and hunter merged on code + location, the higher
     severity kept, the worst 5 kept,
   - standing computed, never chosen by a model: `cut-risk` if the score is
     under 60, any serious E1, or two or more serious rejections; `top` only
     at 80+ with no serious rejection and no criterion in the bottom tier;
     otherwise `borderline`.
3. Run `python3 <this skill's directory>/scripts/merge.py report prereject/review.json prereject/report.md`.

### --strict

Run Steps 2–3 twice into `prereject/run-1/` and `prereject/run-2/` (copy
`program.json`, `submission.txt` and `structure.md` into each), then
`merge.py worst prereject/run-1/review.json prereject/run-2/review.json prereject/review.json`
and render the report. The lower score, the worse standing and the union of
rejections win. Use it before a deadline that matters; it doubles the cost.

## Step 4 — present

Show the user `prereject/report.md` in this order: standing, the three fixes,
the rejections with their paste-ready sentences, evidence to prepare, the
per-criterion table. Then say plainly:

- the score is for fixing the document, not a prediction of the result;
- the panel is one model family judging in fresh contexts — the web version at
  https://prereject.aithor.biz adds a second model family (GPT) and keeps
  the lower score.

Offer next steps: apply the fixes and run the panel again, or record the
prediction with `prereject-ledger` before submitting.

## Rules

- Do not edit a member's JSON to make the result look better or worse. If a
  member's output is wrong, relaunch it.
- Do not add rejections yourself after the merge. Your opinion is not on the
  panel.
- Never tell the user the submission "will pass" or "will fail".
