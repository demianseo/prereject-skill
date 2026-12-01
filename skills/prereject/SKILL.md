---
name: prereject
description: Reject your own application before the judges do. Give it a call for applications (grant, hackathon, accelerator, competition, RFP) and your submission; it builds a panel of judges for that exact program, one per criterion, plus a hunter for the eight reasons applications get cut outside the score sheet, and returns a report where every rejection quotes your document and comes with a sentence you can paste in. Use when the user says "review my application", "will this get rejected", "pre-review my grant proposal / pitch deck / hackathon submission", "score this against the criteria", or "prereject".
argument-hint: "<call for applications (file, URL or text)> <submission file> [--strict]"
---

# prereject

Runs the whole pipeline:

1. **`prereject-intake`** — reads the call, writes `prereject/program.json`
   (first-round criteria and points, later stages separated, eligibility,
   required items, format rules, quota) and `prereject/submission.txt` with
   page or slide markers. Confirms the criteria with the user once.
2. **`prereject-panel`** — launches the judges, the hunter, the selector (for
   programs without points) and the evidence auditor (`prereject-evidence`)
   in parallel, merges them with `merge.py`, and writes
   `prereject/report.md`. Pass `--strict` through to run the panel twice and
   keep the worse result.
3. Shows the report and offers two next steps:
   - apply the fixes, then run `prereject-panel` again on the revised file;
   - before submitting, record the prediction with `prereject-ledger`.

Follow each skill's own instructions; this file only sets the order.

If the user gives only a submission and no call, ask once what it is for.
"An accelerator application" or "a city hackathon" is enough —
`prereject-intake` will infer the criteria and mark them as inferred.

## What to tell the user up front (one or two lines)

- The panel runs several sub-agents in parallel (one per criterion plus two or
  three more), so it uses more tokens than a single review.
- The score helps decide what to fix. It does not predict the result.

## Files

```
prereject/
  notice.md        the call, as given
  program.json     what is judged (intake)
  submission.txt   the document, with [Page N] / [Slide N] markers
  structure.md     characters per page or slide
  judges/NN-*.json one file per criterion
  hunter.json      rejection reasons, top fixes
  selection.json   selection programs only
  claims.json      evidence audit
  review.json      merged result (merge.py)
  report.md        what the user reads
```

`prereject/` may contain the applicant's unpublished work. Suggest adding it to
`.gitignore` if the project is a repository.
