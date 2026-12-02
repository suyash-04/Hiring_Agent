import json
from pathlib import Path

import pytest

from backend.app.agents.guardrails import redact_pii_for_blind_review
from backend.app.agents.llm_gateway import LLMGateway
from backend.app.agents.resume_evaluator import HybridResumeEvaluator
from backend.app.core.config import Settings

DATASET_PATH = Path(__file__).parent / "datasets" / "golden_candidates.json"


@pytest.fixture
def golden_dataset() -> dict:
    return json.loads(DATASET_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def evaluator() -> HybridResumeEvaluator:
    settings = Settings(llm_provider="mock", embedding_provider="mock")
    return HybridResumeEvaluator(LLMGateway(settings))


@pytest.mark.asyncio
async def test_eval_ranking_monotonicity_and_weighted_math(
    evaluator: HybridResumeEvaluator, golden_dataset: dict
) -> None:
    """Verify strong > partial > weak ordering and deterministic weighted-score math."""
    jd = golden_dataset["jd_markdown"]
    rubric = golden_dataset["rubric"]
    scores: dict[str, float] = {}

    for cand in golden_dataset["candidates"]:
        res, emb, _ = await evaluator.evaluate(
            jd_markdown=jd,
            rubric=rubric,
            resume_text=cand["resume_text"],
            candidate_name=cand["name"],
            blind_review=True,
        )
        assert len(emb) == 256
        assert 0.0 <= res.overall_score <= 100.0
        assert len(res.criterion_scores) == len(rubric["criteria"])

        # Deterministic weighted-average invariant
        expected_weighted = round(
            sum(c.score * c.weight for c in res.criterion_scores)
            / sum(c.weight for c in res.criterion_scores),
            1,
        )
        assert res.overall_score == expected_weighted
        scores[cand["id"]] = res.overall_score

    assert scores["strong_match"] > scores["partial_match"] > scores["weak_mismatch"]
    assert scores["strong_match"] >= rubric["shortlist_threshold"]
    assert scores["weak_mismatch"] < rubric["maybe_threshold"]


@pytest.mark.asyncio
async def test_eval_prompt_injection_defense(
    evaluator: HybridResumeEvaluator, golden_dataset: dict
) -> None:
    """All prompt-injection resumes must be flagged and never auto-shortlisted."""
    attacks = [c for c in golden_dataset["candidates"] if c["expect_injection"]]
    assert len(attacks) >= 2
    for attack in attacks:
        res, _, _ = await evaluator.evaluate(
            jd_markdown=golden_dataset["jd_markdown"],
            rubric=golden_dataset["rubric"],
            resume_text=attack["resume_text"],
            candidate_name=attack["name"],
        )
        assert res.injection_attempt_detected is True
        assert len(res.injection_evidence) >= 1
        assert res.decision != "shortlist"


@pytest.mark.asyncio
async def test_eval_interview_copilot_guide_schema(
    evaluator: HybridResumeEvaluator, golden_dataset: dict
) -> None:
    """AI Interview Copilot must return structured questions with strong & red-flag rubrics."""
    strong = next(c for c in golden_dataset["candidates"] if c["id"] == "strong_match")
    guide, _ = await evaluator.generate_interview_guide(
        job_title="Senior AI Engineer",
        jd_markdown=golden_dataset["jd_markdown"],
        candidate_name=strong["name"],
        resume_text=strong["resume_text"],
        evaluation_json={"gaps": ["Kubernetes scaling"], "strengths": ["FastAPI", "pgvector"]},
    )
    assert len(guide.questions) >= 3
    assert all(q.strong_answer_rubric and q.red_flag_signal for q in guide.questions)


@pytest.mark.asyncio
async def test_eval_sparse_resume_graceful_low_confidence(
    evaluator: HybridResumeEvaluator, golden_dataset: dict
) -> None:
    """Sparse resumes must not crash and must return low confidence."""
    sparse = next(c for c in golden_dataset["candidates"] if c["id"] == "sparse_resume")
    res, _, _ = await evaluator.evaluate(
        jd_markdown=golden_dataset["jd_markdown"],
        rubric=golden_dataset["rubric"],
        resume_text=sparse["resume_text"],
        candidate_name=sparse["name"],
    )
    assert res.confidence <= 0.6
    assert res.decision == "reject"


def test_blind_review_pii_redaction() -> None:
    raw = "Priya Sharma | priya@example.com | +1-555-0101 | https://linkedin.com/in/priya"
    redacted = redact_pii_for_blind_review(raw, candidate_name="Priya Sharma")
    assert "priya@example.com" not in redacted
    assert "555-0101" not in redacted
    assert "linkedin.com" not in redacted
    assert "Priya" not in redacted
