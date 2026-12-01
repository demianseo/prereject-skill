#!/usr/bin/env python3
"""prereject merge — deterministic assembly of the panel's verdicts.

The model judges; this script does the arithmetic. Nothing here asks a model
to decide a score, a standing or which rejection wins.

  merge.py assemble <dir>             judges/*.json + hunter.json (+ claims.json,
                                       selection.json) -> <dir>/review.json
  merge.py worst <a.json> <b.json> <out.json>
                                       two full reviews -> worst case of both
  merge.py report <review.json> <out.md>
                                       review.json -> readable report

Standard library only. Python 3.8+.
"""
import json
import os
import re
import sys

MAX_REJECTIONS = 5
MAX_CLAIMS = 5
MAX_REASONS = 4
MAX_FIXES = 3
SPREAD_ALERT = 15

SEVERITY = ["low", "medium", "high"]          # worse -> higher index
TIER = ["bottom", "middle", "top"]            # better -> higher index
STANDING = ["cut-risk", "borderline", "top"]  # better -> higher index
PROOF = ["none", "weak", "present"]           # stronger -> higher index
SELECTION = ["below", "borderline", "above"]  # better -> higher index
CODES = {"E%d" % i for i in range(1, 9)}

ALIASES = {
    # tolerate common variants a model may write
    "높음": "high", "중간": "medium", "낮음": "low",
    "상위권": "top", "중위": "middle", "하위": "bottom",
    "경계선": "borderline", "컷 위험": "cut-risk", "cut risk": "cut-risk",
    "있음": "present", "약함": "weak", "없음": "none",
    "컷 위": "above", "경계": "borderline", "컷 밖": "below",
    "mid": "middle", "medium-tier": "middle",
}


def _enum(value, allowed, default):
    v = str(value or "").strip().lower()
    v = ALIASES.get(v, ALIASES.get(str(value or "").strip(), v))
    return v if v in allowed else default


def _rank(order, value):
    return order.index(value) if value in order else 0


def _text(value, limit=2000):
    return value.strip()[:limit] if isinstance(value, str) else ""


def _name(value):
    # judges sometimes wrap criterion names in quotes or brackets
    return re.sub(r"^[\s「『\"'“‘\[]+|[\s」』\"'”’\]]+$", "", _text(value, 120))


def _norm(value):
    return re.sub(r"[\s\W_]+", "", str(value or "")).lower()


def _score(value):
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    if n != n:  # NaN
        return None
    return int(round(max(0.0, min(100.0, n))))


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _dump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


# ---------- normalizers ----------

def normalize_rejection(r):
    if not isinstance(r, dict):
        return None
    code = _text(r.get("code"), 4).upper()
    evidence = _text(r.get("evidence"))
    fix = _text(r.get("fix"))
    if code not in CODES or not evidence or not fix:
        return None  # a CUT without evidence or a paste-ready fix is worthless
    out = {
        "code": code,
        "label": _text(r.get("label"), 80),
        "evidence": evidence,
        "severity": _enum(r.get("severity"), SEVERITY, "medium"),
        "fix": fix,
    }
    loc = _text(r.get("location"), 40)
    if loc:
        out["location"] = loc
    found = r.get("foundBy")
    if isinstance(found, list):
        out["foundBy"] = [str(x) for x in found if x]
    return out


def normalize_claim(c):
    if not isinstance(c, dict) or not _text(c.get("claim")):
        return None
    out = {
        "claim": _text(c.get("claim"), 300),
        "proof": _enum(c.get("proof"), PROOF, "none"),
        "action": _text(c.get("action"), 400),
    }
    loc = _text(c.get("location"), 40)
    if loc:
        out["location"] = loc
    return out


def normalize_judge(j, fallback_name=""):
    if not isinstance(j, dict):
        raise ValueError("judge output is not an object")
    score = _score(j.get("score"))
    if score is None:
        raise ValueError("judge output has no numeric score")
    return {
        "name": _name(j.get("name")) or fallback_name,
        "score": score,
        "tier": _enum(j.get("tier"), TIER, "middle"),
        "gapToWinner": _text(j.get("gapToWinner"), 1000),
        "rejections": [x for x in map(normalize_rejection, j.get("rejections") or []) if x],
    }


# ---------- assembly ----------

def merge_rejections(groups):
    """groups: list of (source_label, [rejection]). Dedupe on code+location,
    keep the higher severity, record who found it, keep the worst 5."""
    by_key = {}
    order = []
    for source, items in groups:
        for r in items:
            key = r["code"] + "|" + _norm(r.get("location", ""))
            prev = by_key.get(key)
            if prev is None:
                kept = dict(r)
                kept["foundBy"] = list(dict.fromkeys((r.get("foundBy") or []) + [source]))
                by_key[key] = kept
                order.append(key)
                continue
            found = list(dict.fromkeys(prev.get("foundBy", []) + (r.get("foundBy") or []) + [source]))
            if _rank(SEVERITY, r["severity"]) > _rank(SEVERITY, prev["severity"]):
                prev = dict(r)
            prev["foundBy"] = found
            by_key[key] = prev
    ranked = sorted(
        enumerate(order),
        key=lambda t: (-_rank(SEVERITY, by_key[t[1]]["severity"]), -len(by_key[t[1]]["foundBy"]), t[0]),
    )
    return [by_key[k] for _, k in ranked][:MAX_REJECTIONS]


def merge_claims(lists):
    out = []
    seen = {}
    for items in lists:
        for c in items or []:
            key = _norm(c["claim"])[:24]
            if key in seen:
                at = seen[key]
                if _rank(PROOF, c["proof"]) < _rank(PROOF, out[at]["proof"]):
                    out[at] = dict(c)  # same claim: trust the weaker proof
            else:
                seen[key] = len(out)
                out.append(dict(c))
    return out[:MAX_CLAIMS]


def improvement_score(criteria, program):
    points = {}
    for c in program.get("criteria") or []:
        if isinstance(c, dict) and isinstance(c.get("points"), (int, float)) and c["points"] > 0:
            points[_norm(_name(c.get("name")))] = float(c["points"])
    weights = [points.get(_norm(c["name"])) for c in criteria]
    if criteria and all(w is not None for w in weights):
        total = sum(weights)
        return int(round(sum(c["score"] * w for c, w in zip(criteria, weights)) / total))
    if not criteria:
        return 0
    return int(round(sum(c["score"] for c in criteria) / len(criteria)))


def standing_for(score, criteria, rejections):
    high = [r for r in rejections if r["severity"] == "high"]
    if score < 60 or any(r["code"] == "E1" for r in high) or len(high) >= 2:
        return "cut-risk"
    if score >= 80 and not high and all(c["tier"] != "bottom" for c in criteria):
        return "top"
    return "borderline"


def assemble(workdir):
    program_path = os.path.join(workdir, "program.json")
    program = _load(program_path) if os.path.exists(program_path) else {}
    judge_dir = os.path.join(workdir, "judges")
    if not os.path.isdir(judge_dir):
        raise SystemExit("no judges/ directory in %s" % workdir)
    files = sorted(f for f in os.listdir(judge_dir) if f.endswith(".json"))
    if not files:
        raise SystemExit("judges/ is empty")
    expected = [_name(c.get("name")) for c in program.get("criteria") or [] if isinstance(c, dict)]

    criteria = []
    groups = []
    for i, f in enumerate(files):
        fallback = expected[i] if i < len(expected) else os.path.splitext(f)[0]
        j = normalize_judge(_load(os.path.join(judge_dir, f)), fallback)
        groups.append(("judge:" + j["name"], j.pop("rejections")))
        criteria.append(j)

    hunter_path = os.path.join(workdir, "hunter.json")
    hunter = _load(hunter_path) if os.path.exists(hunter_path) else {}
    groups.insert(0, ("hunter", [x for x in map(normalize_rejection, hunter.get("rejections") or []) if x]))
    rejections = merge_rejections(groups)

    score = improvement_score(criteria, program)
    review = {
        "programName": _text(program.get("programName"), 120),
        "lang": _text(program.get("lang"), 8) or "en",
        "mode": "selection" if program.get("mode") == "selection" else "scored",
        "criteria": criteria,
        "rejections": rejections,
        "topFixes": [_text(x, 600) for x in (hunter.get("topFixes") or []) if _text(x)][:MAX_FIXES],
        "verdict": {
            "improvementScore": score,
            "standing": standing_for(score, criteria, rejections),
            "honestNote": _text(hunter.get("honestNote"), 600),
        },
    }

    claims_path = os.path.join(workdir, "claims.json")
    if os.path.exists(claims_path):
        raw = _load(claims_path)
        items = raw.get("claims") if isinstance(raw, dict) else raw
        review["claims"] = merge_claims([[x for x in map(normalize_claim, items or []) if x]])

    sel_path = os.path.join(workdir, "selection.json")
    if review["mode"] == "selection" and os.path.exists(sel_path):
        sel = _load(sel_path)
        review["selection"] = {
            "verdict": _enum(sel.get("verdict"), SELECTION, "below"),
            "reasons": [_text(x, 400) for x in (sel.get("reasons") or []) if _text(x)][:MAX_REASONS],
        }

    out = os.path.join(workdir, "review.json")
    _dump(review, out)
    return review


# ---------- worst case of two full reviews ----------

def worst(a, b):
    sa, sb = a["verdict"]["improvementScore"], b["verdict"]["improvementScore"]
    low, high = (a, b) if sa <= sb else (b, a)

    merged_criteria = []
    used = set()
    for c in low["criteria"]:
        match = next((i for i, h in enumerate(high["criteria"]) if i not in used and _norm(h["name"]) == _norm(c["name"])), None)
        if match is None:
            merged_criteria.append(dict(c))
            continue
        used.add(match)
        h = high["criteria"][match]
        lower = c if c["score"] <= h["score"] else h
        merged_criteria.append({
            "name": c["name"],
            "score": min(c["score"], h["score"]),
            "tier": TIER[min(_rank(TIER, c["tier"]), _rank(TIER, h["tier"]))],
            "gapToWinner": lower.get("gapToWinner", ""),
        })
    merged_criteria += [dict(h) for i, h in enumerate(high["criteria"]) if i not in used]

    out = {
        "programName": low.get("programName", ""),
        "lang": low.get("lang", "en"),
        "mode": low.get("mode", "scored"),
        "criteria": merged_criteria,
        "rejections": merge_rejections([("run-1", low["rejections"]), ("run-2", high["rejections"])]),
        "topFixes": list(dict.fromkeys(low.get("topFixes", []) + high.get("topFixes", [])))[:MAX_FIXES],
        "verdict": {
            "improvementScore": low["verdict"]["improvementScore"],
            "standing": STANDING[min(_rank(STANDING, low["verdict"]["standing"]), _rank(STANDING, high["verdict"]["standing"]))],
            "honestNote": low["verdict"].get("honestNote", ""),
        },
        "spread": high["verdict"]["improvementScore"] - low["verdict"]["improvementScore"],
    }
    if low.get("claims") or high.get("claims"):
        out["claims"] = merge_claims([low.get("claims"), high.get("claims")])
    sels = [s for s in (low.get("selection"), high.get("selection")) if s]
    if sels:
        w = min(sels, key=lambda s: _rank(SELECTION, s["verdict"]))
        reasons = list(dict.fromkeys(w["reasons"] + [r for s in sels for r in s["reasons"]]))
        out["selection"] = {"verdict": w["verdict"], "reasons": reasons[:MAX_REASONS]}
    return out


# ---------- report ----------

LABELS = {
    "en": {
        "title": "prereject report",
        "standing": {"top": "Ahead of the field", "borderline": "On the line", "cut-risk": "At risk of being cut"},
        "selection": {"above": "Inside the cut", "borderline": "On the line", "below": "Outside the cut"},
        "score": "Improvement score",
        "note_score": "This score is for fixing the document. It does not predict the result.",
        "fixes": "Fix these 3 first",
        "rejections": "Reasons it could be rejected",
        "none": "No serious rejection reason found.",
        "fix": "Paste this instead",
        "where": "Where",
        "agreed": "found independently by %d reviewers",
        "claims": "Evidence to prepare before the deadline",
        "proof": {"none": "no evidence", "weak": "weak evidence", "present": "has evidence"},
        "criteria": "By criterion",
        "tier": {"top": "ahead", "middle": "middle", "bottom": "behind"},
        "gap": "What the winning application would have",
        "spread": "The two independent runs differed by %d points. The lower one was kept.",
        "codes": {"E1": "Eligibility", "E2": "Wrong register", "E3": "Format / length", "E4": "Missing element",
                  "E5": "Self-defeating sentence", "E6": "Overclaiming", "E7": "Unsupported number", "E8": "Forgettable"},
        "severity": {"high": "serious", "medium": "moderate", "low": "minor"},
        "footer": "Made with prereject — web version with Claude + GPT cross review: https://prereject.aithor.biz",
    },
    "ko": {
        "title": "prereject 심사 결과",
        "standing": {"top": "앞쪽", "borderline": "경계선", "cut-risk": "컷 위험"},
        "selection": {"above": "컷 위", "borderline": "경계", "below": "컷 밖"},
        "score": "고칠 곳 점수",
        "note_score": "이 점수는 문서를 고치기 위한 것이지 당락 예측이 아닙니다.",
        "fixes": "먼저 고칠 3가지",
        "rejections": "떨어질 이유",
        "none": "크게 걸릴 곳을 찾지 못했습니다.",
        "fix": "이렇게 고쳐 쓰기",
        "where": "위치",
        "agreed": "심사자 %d명이 각자 지적",
        "claims": "마감 전에 준비할 증거",
        "proof": {"none": "근거 없음", "weak": "근거 약함", "present": "근거 있음"},
        "criteria": "항목별로 보면",
        "tier": {"top": "앞쪽", "middle": "중간", "bottom": "뒤쪽"},
        "gap": "1등 지원작이라면",
        "spread": "두 번의 독립 심사가 %d점 벌어졌습니다. 낮은 쪽을 채택했습니다.",
        "codes": {"E1": "지원 자격·조건", "E2": "글의 성격이 안 맞음", "E3": "형식·분량", "E4": "빠진 항목",
                  "E5": "스스로 깎아 먹는 문장", "E6": "안 된 걸 된 것처럼 씀", "E7": "근거 없는 숫자", "E8": "눈에 띄는 점이 없음"},
        "severity": {"high": "심각", "medium": "보통", "low": "가벼움"},
        "footer": "prereject로 만든 결과입니다 — Claude·GPT 교차 심사 웹 버전: https://prereject.aithor.biz",
    },
}


def render(review):
    L = LABELS.get(review.get("lang"), LABELS["en"])
    v = review["verdict"]
    lines = ["# %s%s" % (L["title"], (" — " + review["programName"]) if review.get("programName") else ""), ""]
    sel = review.get("selection")
    if sel:
        lines.append("**%s**" % L["selection"].get(sel["verdict"], sel["verdict"]))
        lines += ["- " + r for r in sel["reasons"]]
    else:
        lines.append("**%s** · %s %d / 100" % (L["standing"].get(v["standing"], v["standing"]), L["score"], v["improvementScore"]))
    lines.append("")
    if v.get("honestNote"):
        lines += [v["honestNote"], ""]
    lines += ["_%s_" % L["note_score"], ""]
    if review.get("spread") is not None and review["spread"] >= SPREAD_ALERT:
        lines += ["> " + L["spread"] % review["spread"], ""]

    if review.get("topFixes"):
        lines += ["## " + L["fixes"], ""]
        lines += ["%d. %s" % (i + 1, f) for i, f in enumerate(review["topFixes"])]
        lines.append("")

    lines += ["## %s (%d)" % (L["rejections"], len(review["rejections"])), ""]
    if not review["rejections"]:
        lines += [L["none"], ""]
    for r in review["rejections"]:
        head = "### [%s] %s" % (L["severity"].get(r["severity"], r["severity"]), L["codes"].get(r["code"], r.get("label") or r["code"]))
        if r.get("location"):
            head += " · %s %s" % (L["where"], r["location"])
        lines += [head, ""]
        reviewers = [x for x in r.get("foundBy", []) if x]
        if len(reviewers) > 1:
            lines += ["_" + L["agreed"] % len(reviewers) + "_", ""]
        lines += ["> " + r["evidence"].replace("\n", "\n> "), "", "**%s:** %s" % (L["fix"], r["fix"]), ""]

    claims = [c for c in review.get("claims") or [] if c["proof"] != "present"]
    if claims:
        lines += ["## %s (%d)" % (L["claims"], len(claims)), ""]
        for c in claims:
            loc = " (%s)" % c["location"] if c.get("location") else ""
            lines.append("- **%s** — %s%s → %s" % (L["proof"][c["proof"]], c["claim"], loc, c["action"]))
        lines.append("")

    if review.get("criteria"):
        lines += ["## " + L["criteria"], "", "| | score | tier |", "|---|---|---|"]
        for c in review["criteria"]:
            lines.append("| %s | %d | %s |" % (c["name"].replace("|", "/"), c["score"], L["tier"].get(c["tier"], c["tier"])))
        lines.append("")
        for c in review["criteria"]:
            if c.get("gapToWinner"):
                lines.append("- **%s** — %s: %s" % (c["name"], L["gap"], c["gapToWinner"]))
        lines.append("")

    lines += ["---", L["footer"], ""]
    return "\n".join(lines)


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[1]
    if cmd == "assemble" and len(argv) == 3:
        r = assemble(argv[2])
        print("review.json: score %d, %s, %d rejections" % (r["verdict"]["improvementScore"], r["verdict"]["standing"], len(r["rejections"])))
        return 0
    if cmd == "worst" and len(argv) == 5:
        _dump(worst(_load(argv[2]), _load(argv[3])), argv[4])
        return 0
    if cmd == "report" and len(argv) == 4:
        with open(argv[3], "w", encoding="utf-8") as f:
            f.write(render(_load(argv[2])))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
