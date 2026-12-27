from __future__ import annotations

import re
from typing import Any
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np


def _unigram_cosine(text_a: str, text_b: str) -> float:
    if not text_a.strip() or not text_b.strip():
        return 0.0
    try:
        vec = TfidfVectorizer(ngram_range=(1, 1), stop_words="english", sublinear_tf=False, min_df=1)
        mat = vec.fit_transform([text_a, text_b])
        return float(np.clip((mat[0] @ mat[1].T).toarray()[0, 0], 0.0, 1.0))
    except ValueError:
        return 0.0


POINT_SYNONYMS: dict[str, str] = {
    "problem": r"\b(problem|challenge|issue|gap|bottleneck|pain|slow|manual|unreliable|broken|raw)\b",
    "result": r"\b(result|outcome|impact|dropped|improved|reduced|increased|saved|achieved|faster|reliable|percent|%|\d+)\b",
    "lesson": r"\b(learned|lesson|takeaway|improved|next time|future|limitation|drift|tradeoff|chose|because)\b",
    "tradeoff": r"\b(tradeoff|trade-off|chose|over|instead|because|cost|latency|accuracy|simpler|complex)\b",
    "contribution": r"\b(i built|i designed|i implemented|i created|i wrote|i led|i owned|i analyzed|my role)\b",
    "context": r"\b(project|team|company|dataset|users|orders|rows|system|service|pipeline|situation|during)\b",
    "plan": r"\b(first|week|plan|docs|documentation|tutorial|small project|prototype|practice|build|learn)\b",
    "gap": r"\b(gap|new to|haven't used|limited experience|honestly|ramp up|pick up|learn quickly)\b",
    "situation": r"\b(when|while|during|project|team|deadline|issue|problem|situation|context)\b",
    "action": r"\b(built|designed|implemented|debugged|tested|checked|isolated|communicated|refactored|wrote|fixed)\b",
}


CONFIDENCE_LABEL = (
    "Estimated answer confidence, based on how the answer sounds and what it covers, not a judgment of you"
)

FILLER_PHRASES = [
    r"\byou know\b",
    r"\bi mean\b",
    r"\bbasically\b",
    r"\bliterally\b",
    r"\bactually\b",
    r"\bum+\b",
    r"\buh+\b",
    r"\ber+\b",
    r"\blike\b",
]

HEDGE_PHRASES = [
    r"\bmaybe\b",
    r"\bi think\b",
    r"\bi guess\b",
    r"\bkind of\b",
    r"\bsort of\b",
    r"\bprobably\b",
    r"\bnot sure\b",
]

STAR_SITUATION_CUES = r"\b(when|while|during|at my|in my|project|team|company|problem|challenge|situation|context|task|goal)\b"
STAR_ACTION_CUES = r"\b(built|designed|implemented|created|wrote|analyzed|debugged|deployed|measured|reduced|optimized|led|collaborated|tested|refactored|configured|automated)\b"
STAR_RESULT_CUES = r"\b(result|outcome|impact|improved|reduced|increased|achieved|saved|learned|lesson|latency|accuracy|f1|auc|percent|%|ms|seconds|hours|users|requests)\b"
EXAMPLE_CUES = r"\b(for example|for instance|specifically|in particular|one time|e\.g\.)\b"


def score_answer(
    *,
    question: dict[str, Any],
    transcript: str,
    duration_seconds: float | None = None,
    input_mode: str = "text",
) -> dict[str, Any]:
    """Score a mock interview answer (0-100) using transparent local heuristics."""
    clean_text = (transcript or "").strip()
    words = re.findall(r"[A-Za-z0-9'%./+-]+", clean_text)
    word_count = len(words)

    if word_count == 0:
        return {
            "label": CONFIDENCE_LABEL,
            "score": 0,
            "breakdown": {"relevance": 0, "coverage": 0, "delivery": 0, "length": 0},
            "metrics": {
                "word_count": 0,
                "wpm": None,
                "filler_count": 0,
                "hedge_count": 0,
                "star_hits": [],
                "input_mode": input_mode,
            },
            "strengths": [],
            "missing_points": list(question.get("expected_answer_points") or []),
            "rewrite_tip": "Provide a concrete answer covering the context, what you did, and the result (aim for 60–180 words).",
            "model_answer_outline": _build_model_outline(question),
        }

    q_text = str(question.get("question") or "")
    expected_points: list[str] = list(question.get("expected_answer_points") or [])
    concepts: list[str] = list(question.get("concepts_to_study") or [])

    # 1. Relevance (35%) — unigram TF-IDF cosine + concept overlap with (question + expected points + concepts)
    ref_text = " ".join([q_text, *expected_points, *concepts])
    raw_cos = _unigram_cosine(clean_text, ref_text)
    concept_hits = sum(
        1 for c in concepts
        if c and re.search(r"\b" + re.escape(c.lower().split()[0][:5]), clean_text.lower())
    )
    concept_ratio = (concept_hits / len(concepts)) if concepts else raw_cos
    relevance = round(max(0.0, min(100.0, (0.55 * min(1.0, raw_cos / 0.30) + 0.45 * concept_ratio) * 100.0)))

    # 2. Coverage & structure (25%)
    covered_points: list[str] = []
    missing_points: list[str] = []
    lower_ans = clean_text.lower()
    for pt in expected_points:
        pt_low = pt.lower()
        pt_tokens = [
            t for t in re.findall(r"[a-z0-9]+", pt_low)
            if len(t) >= 3 and t not in {"the", "and", "for", "your", "with", "how", "you", "key", "specific", "concrete", "clear"}
        ]
        matched_pt = False
        # Check synonym concept groups first
        for key, pat in POINT_SYNONYMS.items():
            if key in pt_low and re.search(pat, lower_ans):
                matched_pt = True
                break
        if not matched_pt and pt_tokens:
            hits = sum(1 for t in pt_tokens if re.search(r"\b" + re.escape(t[:5]), lower_ans))
            sim = _unigram_cosine(clean_text, pt)
            if hits >= max(1, (len(pt_tokens) + 1) // 2) or sim >= 0.20:
                matched_pt = True
        if matched_pt:
            covered_points.append(pt)
        else:
            missing_points.append(pt)

    pt_ratio = (len(covered_points) / len(expected_points)) if expected_points else 0.7

    star_hits: list[str] = []
    if re.search(STAR_SITUATION_CUES, lower_ans):
        star_hits.append("situation")
    if re.search(STAR_ACTION_CUES, lower_ans):
        star_hits.append("action")
    if re.search(STAR_RESULT_CUES, lower_ans):
        star_hits.append("result")
    has_example = bool(re.search(EXAMPLE_CUES, lower_ans))
    has_number = bool(re.search(r"\b\d+(?:\.\d+)?%?\b", clean_text))

    structure_bonus = (len(star_hits) / 3.0) * 0.35 + (0.10 if has_example else 0.0) + (0.15 if has_number else 0.0)
    coverage = round(max(0.0, min(100.0, (0.50 * pt_ratio + structure_bonus) * 100.0)))

    # 3. Delivery (25%) — pace (only for voice), fillers, hedging
    filler_count = sum(len(re.findall(pat, lower_ans)) for pat in FILLER_PHRASES)
    hedge_count = sum(len(re.findall(pat, lower_ans)) for pat in HEDGE_PHRASES)
    filler_ratio = filler_count / max(1, word_count)
    hedge_ratio = hedge_count / max(1, word_count)

    filler_score = max(0.0, 100.0 - filler_ratio * 900.0)  # ~5% fillers => ~55
    hedge_score = max(0.0, 100.0 - hedge_ratio * 800.0)

    wpm: float | None = None
    if input_mode == "voice" and duration_seconds and duration_seconds >= 3.0:
        wpm = round((word_count / duration_seconds) * 60.0, 1)
        if 110 <= wpm <= 160:
            pace_score = 100.0
        elif wpm < 110:
            pace_score = max(25.0, 100.0 - (110 - wpm) * 1.1)
        else:
            pace_score = max(25.0, 100.0 - (wpm - 160) * 1.1)
        delivery = round(0.40 * pace_score + 0.35 * filler_score + 0.25 * hedge_score)
    else:
        # Skip pace honestly when typed; evaluate clarity via fillers + hedging
        delivery = round(0.60 * filler_score + 0.40 * hedge_score)

    # 4. Length (15%) — ideal 60 to 180 words
    if 60 <= word_count <= 180:
        length_score = 100
    elif word_count < 60:
        length_score = round(max(10.0, (word_count / 60.0) * 100.0))
    else:
        # Gentle drop after 180 words
        length_score = round(max(35.0, 100.0 - (word_count - 180) * 0.45))

    overall = round(
        0.35 * relevance
        + 0.25 * coverage
        + 0.25 * delivery
        + 0.15 * length_score
    )
    overall = max(0, min(100, overall))

    # Build grounded strengths
    strengths: list[str] = []
    if relevance >= 65:
        strengths.append("Directly addresses the question and key technical concepts.")
    if covered_points:
        strengths.append(f"Covered {len(covered_points)} of {len(expected_points)} expected points ({', '.join(covered_points[:3])}).")
    if len(star_hits) == 3:
        strengths.append("Clear Situation–Action–Result structure.")
    if has_number:
        strengths.append("Includes concrete numbers or measurable outcomes.")
    if filler_count == 0 and hedge_count == 0:
        strengths.append("Crisp, confident wording with no filler or hedging words.")
    if 60 <= word_count <= 180:
        strengths.append(f"Well-paced length ({word_count} words).")
    if wpm is not None and 110 <= wpm <= 160:
        strengths.append(f"Natural speaking pace ({wpm} words/min).")

    # One concrete rewrite tip
    if word_count < 45:
        rewrite_tip = "Expand this answer to 60–180 words: state the problem, the exact tool or approach you chose, and one concrete outcome."
    elif missing_points:
        rewrite_tip = f"Add one specific sentence addressing '{missing_points[0]}' — connect it to a real project or coursework example."
    elif filler_count >= 3:
        rewrite_tip = f"Cut filler words ({filler_count} detected, e.g. 'um', 'like', 'basically') by pausing silently between thoughts."
    elif hedge_count >= 2:
        rewrite_tip = "Replace hedging phrases ('maybe', 'I think', 'kind of') with direct statements about what you actually built or tested."
    elif "result" not in star_hits:
        rewrite_tip = "End with the outcome or lesson learned — even a rough metric, latency change, or bug caught strengthens your answer."
    elif wpm is not None and wpm > 165:
        rewrite_tip = f"Slow down slightly from {wpm} wpm toward 120–150 wpm so interviewers can follow technical tradeoffs."
    elif wpm is not None and wpm < 105:
        rewrite_tip = f"Pick up the pace slightly from {wpm} wpm toward 115–150 wpm by trimming pauses once you outline your structure."
    else:
        rewrite_tip = "Strong answer. Try tightening the opening sentence so your main point lands in the first 10 seconds."

    return {
        "label": CONFIDENCE_LABEL,
        "score": overall,
        "breakdown": {
            "relevance": relevance,
            "coverage": coverage,
            "delivery": delivery,
            "length": length_score,
        },
        "metrics": {
            "word_count": word_count,
            "wpm": wpm,
            "filler_count": filler_count,
            "hedge_count": hedge_count,
            "star_hits": star_hits,
            "has_example": has_example,
            "has_number": has_number,
            "input_mode": input_mode,
        },
        "strengths": strengths,
        "missing_points": missing_points,
        "rewrite_tip": rewrite_tip,
        "model_answer_outline": _build_model_outline(question),
    }


def _build_model_outline(question: dict[str, Any]) -> str:
    pts = question.get("expected_answer_points") or ["Context", "Action", "Result"]
    concepts = question.get("concepts_to_study") or []
    lines = [f"{idx + 1}. {pt}: explain concretely using your own project or coursework." for idx, pt in enumerate(pts)]
    if concepts:
        lines.append(f"Key concepts to weave in: {', '.join(concepts[:4])}.")
    return " ".join(lines)


def build_final_report(questions: list[dict], answers: list[dict]) -> dict[str, Any]:
    """Aggregate per-answer scores into a printable end-of-session report."""
    answered_map = {a["question_index"]: a for a in answers}
    scores = [a["evaluation"]["score"] for a in answers if "evaluation" in a]
    overall = round(sum(scores) / len(scores), 1) if scores else 0.0

    # Category averages
    cat_buckets: dict[str, list[int]] = {}
    all_strengths: list[str] = []
    missing_counter: dict[str, int] = {}

    for idx, q in enumerate(questions):
        cat = str(q.get("category") or "general")
        ans = answered_map.get(idx)
        if not ans:
            continue
        ev = ans.get("evaluation") or {}
        cat_buckets.setdefault(cat, []).append(int(ev.get("score", 0)))
        for s in ev.get("strengths") or []:
            if s not in all_strengths:
                all_strengths.append(s)
        for m in ev.get("missing_points") or []:
            missing_counter[m] = missing_counter.get(m, 0) + 1

    category_scores = [
        {"category": cat, "average_score": round(sum(vals) / len(vals), 1), "count": len(vals)}
        for cat, vals in sorted(cat_buckets.items())
    ]
    weak_areas = [c for c in sorted(category_scores, key=lambda x: x["average_score"]) if c["average_score"] < 70]

    top_practice: list[str] = []
    for c in weak_areas[:2]:
        top_practice.append(f"Practice {c['category']} questions (currently {c['average_score']}/100 avg).")
    for pt, _ in sorted(missing_counter.items(), key=lambda kv: kv[1], reverse=True):
        if len(top_practice) >= 3:
            break
        top_practice.append(f"Explicitly cover: {pt}.")
    while len(top_practice) < 3:
        defaults = [
            "Quantify project outcomes (latency, accuracy, dataset size, or users).",
            "Keep answers concise (60–180 words) using Situation → Action → Result.",
            "Re-run a timed mock interview to keep pace steady at 110–160 words/min.",
        ]
        candidate = defaults[len(top_practice)]
        if candidate not in top_practice:
            top_practice.append(candidate)

    return {
        "label": CONFIDENCE_LABEL,
        "overall_score": overall,
        "answered_count": len(answers),
        "total_questions": len(questions),
        "category_scores": category_scores,
        "strengths": all_strengths[:5],
        "weak_areas": weak_areas,
        "top_practice": top_practice[:3],
    }
