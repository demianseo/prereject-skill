---
name: prereject-evidence
description: Audits the five claims in an application that will weigh most with judges (results, customers, numbers, product readiness, team) and checks whether each has proof attached. Turns every claim without proof into a concrete task to do before the deadline — collect a confirmation email, record a demo, cite the source — rather than a wording change. Use when the user says "what proof do I need", "is this claim backed up", "what can I still do before the deadline", or as part of prereject.
argument-hint: "(uses prereject/program.json and prereject/submission.txt)"
---

# prereject-evidence

Rewording a claim moves the score a little. Attaching proof moves it a lot.
This skill finds the claims that are only words and says what to go and get.

When `prereject-panel` runs, it launches this auditor alongside the judges.
Run this skill on its own when the user only wants the evidence check.

## Steps

1. Require `prereject/program.json` and `prereject/submission.txt`. If they
   are missing, run `prereject-intake` first.
2. Launch one **general-purpose** sub-agent (fresh context, not a fork) with
   the brief in `<this skill's directory>/references/claims-auditor.md`, the
   placeholders filled with absolute paths, and output `prereject/claims.json`.
3. Read `prereject/claims.json` and show the user the claims whose proof is
   `none` or `weak`, each with its task, ordered `none` first. Claims with
   `present` proof get a single line: "N claims already carry proof."

## Rules

- A task must be something the applicant can do before the deadline. "Get
  10,000 users" is not a task; "export last month's sign-up count from the
  admin panel and cite it on page 2" is.
- Do not mark proof `present` because a claim sounds plausible.
