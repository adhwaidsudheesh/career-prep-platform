from __future__ import annotations

from app.services.answer_scorer import CONFIDENCE_LABEL, score_answer


SAMPLE_QUESTION = {
    "category": "technical",
    "difficulty": "medium",
    "question": "How have you applied Python and SQL to solve a real data pipeline problem?",
    "concepts_to_study": ["Python", "SQL", "ETL", "tradeoffs"],
    "expected_answer_points": [
        "Specific problem you solved",
        "How you used Python and SQL and key tradeoffs",
        "Concrete result or lesson learned",
    ],
}


def test_strong_answer_scores_clearly_higher_than_vague_answer():
    strong = (
        "In my UrbanMeal project, I had 10 million raw CSV orders sitting with no scheduling or clean schema. "
        "For example, analysts had to manually reload files each week. I designed an automated Python and SQL ETL pipeline "
        "loaded into Snowflake with dbt transformations into Bronze, Silver, and Gold tables, orchestrated daily with Airflow and Docker. "
        "We chose batch scheduling over streaming because latency requirements were daily, which kept costs lower. "
        "As a result, refresh time dropped from 2 hours of manual work to an automated 12-minute daily run, and SQL queries ran reliably with schema checks."
    )
    vague = (
        "Um, like, I think I basically used Python and stuff maybe for a project. "
        "You know, it was kind of helpful and I guess it worked okay probably."
    )

    good_eval = score_answer(question=SAMPLE_QUESTION, transcript=strong, duration_seconds=45, input_mode="voice")
    weak_eval = score_answer(question=SAMPLE_QUESTION, transcript=vague, duration_seconds=20, input_mode="voice")

    assert good_eval["label"] == CONFIDENCE_LABEL
    assert good_eval["score"] >= 70
    assert weak_eval["score"] <= 45
    assert good_eval["score"] - weak_eval["score"] >= 30
    assert good_eval["metrics"]["wpm"] is not None
    assert good_eval["metrics"]["has_number"] is True
    assert weak_eval["metrics"]["filler_count"] >= 3
    assert weak_eval["metrics"]["hedge_count"] >= 3


def test_typed_mode_skips_speaking_pace():
    text = (
        "During my data project, I built a Python and SQL validation script to catch missing foreign keys before loading records. "
        "For example, I compared staging counts against source CSV totals and flagged rows with null IDs. "
        "That cut debugging time by 40 percent and prevented broken dashboards from reaching teammates."
    )
    ev = score_answer(question=SAMPLE_QUESTION, transcript=text, duration_seconds=30, input_mode="text")
    assert ev["metrics"]["wpm"] is None
    assert ev["score"] >= 60


def test_empty_answer_returns_zero_safely():
    ev = score_answer(question=SAMPLE_QUESTION, transcript="   ", input_mode="text")
    assert ev["score"] == 0
    assert len(ev["missing_points"]) == 3
