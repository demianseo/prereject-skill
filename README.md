# prereject

**Reject your own application before the judges do.**

Five Claude skills that read a call for applications — a grant, a hackathon,
an accelerator, a competition, an RFP — build a review panel for *that exact
program*, and go through your submission the way its judges will. You get back
the reasons it could be cut, each quoting your document, each with a sentence
you can paste in to fix it.

Free, MIT, no signup, no API key. Runs inside Claude Code with the tokens you
already have.

```
> /prereject examples/call.md examples/submission.md

prereject report — Riverside Climate Build Week 2026
At risk of being cut · Improvement score 19 / 100

Fix these 3 first
1. Our team has five members: Mina Park (hardware, lives in the Riverside
   valley), Leo Chen (app), ... [name of the sixth person] supports us as an
   outside advisor and is not a team member.
...

[serious] Unsupported number — found independently by 5 reviewers
> "the global smart-irrigation market will reach $4.2B by 2028, growing 18%
> a year" has no source. "saves 40% of water" has no test behind it ...
Paste this instead: Our one installed sensor at [orchard name] has run for
[number] weeks; compared with [baseline method] it used [measured number]%
less water, measured by [meter or method]. ...
```

That is a real run on the fictional application in [`examples/`](examples/),
which has five flaws planted on purpose: a six-person team where the limit is
five, a missing demo link, "fully working" next to "the app is in development",
unsourced numbers, and "honestly, we're not sure how we'll make money". The
panel caught all five. Full output: [`examples/report.md`](examples/report.md).

## What's in the box

| Skill | What it does |
|---|---|
| `prereject` | Runs the whole thing: intake → panel → report. Start here. |
| `prereject-intake` | Reads the call. Extracts the **first-round** criteria and points, moves interview and demo-day criteria aside, records eligibility, required items, format rules and the number of places. Turns `.docx` / `.pptx` into text with page and slide markers. |
| `prereject-panel` | One judge sub-agent per criterion, a rejection hunter, and a selector for programs that pick a fixed number of applicants without points. Each works in a fresh context. A script merges them with worst-case rules. |
| `prereject-evidence` | Finds the five claims that matter most and checks whether proof is attached. Missing proof becomes a task to do before the deadline, not a rewrite. |
| `prereject-ledger` | Writes the prediction down before you submit and the real result when it comes, so you can see whether high scores actually pass for you. |

### The eight reasons applications get cut

The hunter looks outside the score sheet:

| | |
|---|---|
| **E1** Eligibility | You break a condition of the call. |
| **E2** Wrong register | Pitching an idea where they asked for a track record, or the reverse. |
| **E3** Format / length | Missing section, over the limit, text crammed onto one page. |
| **E4** Missing element | Something that must be in the document is not. |
| **E5** Self-defeating sentence | "Honestly, we're not sure yet…" |
| **E6** Overclaiming | Not built yet but written as done. "No competitors." |
| **E7** Unsupported number | A market size, growth rate or target with no source. |
| **E8** Forgettable | Nothing wrong, but no reason to pick it either. |

Every rejection needs a quote from your document. Every fix is a finished
sentence, with `[slots]` where only you know the number — it never invents one.

### The arithmetic is not left to the model

Models judge; `merge.py` does the arithmetic. The score is the points-weighted
average of the judges. Duplicate rejections are merged and the more severe one
is kept. The standing (`top` / `borderline` / `cut-risk`) comes from fixed
rules — a serious eligibility problem is `cut-risk` whatever the score says.
`--strict` runs the whole panel twice and keeps the worse result.

## Install

**Plugin (recommended)**

```
/plugin marketplace add demianseo/prereject-skill
/plugin install prereject@prereject
```

**Manual:** copy every `skills/prereject*` folder into `~/.claude/skills/`
(all projects) or a project's `.claude/skills/`. Keep them together — the panel
reads the evidence auditor from its sibling folder.

Needs Python 3.8+ for the merge, extract and ledger scripts (standard library
only, no network).

## Use

```
/prereject <call: file, URL or pasted text> <your submission file>
/prereject-panel --strict          # twice, keep the worse result
/prereject-ledger predict          # before you submit
/prereject-ledger outcome <id> fail --stage document
```

Inputs: `.pdf`, `.docx`, `.pptx`, `.txt`, `.md` or pasted text. Everything is
written to `./prereject/` in your project — add it to `.gitignore`, it holds
your unpublished work.

Cost: a panel is one sub-agent per criterion plus two or three more, each
reading your document once. A five-criterion call is about seven sub-agents.

## What it will not do

- **Predict whether you win.** The score is for deciding what to fix. The
  people who built this recorded their own predictions: the first two decided
  entries scored 88/100 and 92/105 internally and were both cut at the first
  stage. That is why `prereject-ledger` exists.
- **Read `.hwp`.** Use the web version.
- **Cross-check with a second model family.** Every judge is Claude, each in
  its own context. That reduces anchoring between judges; it does not remove
  blind spots the model family shares.

## Web version

**[prereject.aithor.biz](https://prereject.aithor.biz)** — a simpler browser
version for people who don't use Claude Code: free, no signup, 3 reviews an
hour. Paste the call, drop in a PDF, DOCX, PPTX, HWPX or HWP file, get the
report. It is a single-model review, not the panel. Files are parsed in the
browser; the extracted text goes through the server to the OpenAI API and is
not stored. The interface and reports are in Korean.

## License

MIT. Made by [AITHOR](https://prereject.aithor.biz).
