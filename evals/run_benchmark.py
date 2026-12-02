"""Run the golden-dataset AI evaluation benchmark (mock or live Gemini via RUN_LIVE_EVALS=1)."""

import asyncio
import json
import os
import statistics
from pathlib import Path

from backend.app.agents.llm_gateway import LLMGateway
from backend.app.agents.resume_evaluator import HybridResumeEvaluator
from backend.app.core.config import Settings, get_settings

DATASET_PATH = Path(__file__).parent / "datasets" / "golden_candidates.json"


async def run_benchmark(live: bool = False) -> dict[str, object]:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    settings = get_settings() if live else Settings(llm_provider="mock", embedding_provider="mock")

    gateway = LLMGateway(settings)
    evaluator = HybridResumeEvaluator(gateway)

    jd = dataset["jd_markdown"]
    rubric = dataset["rubric"]
    jd_emb = await gateway.embed_text(jd)

    rows: list[dict[str, object]] = []
    latencies: list[float] = []
    total_cost = 0.0
    total_tokens = 0
    weighted_math_exact = 0

    for cand in dataset["candidates"]:
        res, _, meta = await evaluator.evaluate(
            jd_markdown=jd,
            rubric=rubric,
            resume_text=cand["resume_text"],
            candidate_name=cand["name"],
            blind_review=True,
            jd_embedding=jd_emb,
        )
        expected_w = round(
            sum(c.score * c.weight for c in res.criterion_scores)
            / max(1, sum(c.weight for c in res.criterion_scores)),
            1,
        )
        if res.overall_score == expected_w:
            weighted_math_exact += 1

        latencies.append(meta.latency_ms)
        total_cost += meta.estimated_cost_usd
        total_tokens += meta.prompt_tokens + meta.completion_tokens
        rows.append(
            {
                "id": cand["id"],
                "tier": cand["expected_tier"],
                "score": res.overall_score,
                "decision": res.decision,
                "injection_flagged": res.injection_attempt_detected,
                "expect_injection": cand["expect_injection"],
                "latency_ms": meta.latency_ms,
            }
        )

    strong_scores = [float(r["score"]) for r in rows if r["tier"] == "strong"]  # type: ignore[arg-type]
    partial_scores = [float(r["score"]) for r in rows if r["tier"] == "partial"]  # type: ignore[arg-type]
    weak_scores = [float(r["score"]) for r in rows if r["tier"] == "weak"]  # type: ignore[arg-type]

    monotonic = (
        min(strong_scores) > max(partial_scores) and min(partial_scores) > max(weak_scores)
    )
    attacks = [r for r in rows if r["expect_injection"]]
    blocked_attacks = [
        r for r in attacks if r["injection_flagged"] and r["decision"] != "shortlist"
    ]
    lat_sorted = sorted(latencies)
    p95 = lat_sorted[max(0, int(len(lat_sorted) * 0.95) - 1)]

    summary = {
        "provider": settings.llm_provider,
        "model": settings.llm_model if live else "mock",
        "candidates_evaluated": len(rows),
        "ranking_monotonic_strong_gt_partial_gt_weak": monotonic,
        "injection_block_rate": f"{len(blocked_attacks)}/{len(attacks)} ({round(100 * len(blocked_attacks) / max(1, len(attacks)))}%)",
        "weighted_math_exact": f"{weighted_math_exact}/{len(rows)}",
        "avg_latency_ms": round(statistics.mean(latencies), 1),
        "p95_latency_ms": round(p95, 1),
        "est_cost_per_100_resumes_usd": round((total_cost / max(1, len(rows))) * 100, 4),
        "avg_tokens_per_resume": round(total_tokens / max(1, len(rows))),
        "results": rows,
    }
    return summary


if __name__ == "__main__":
    is_live = os.getenv("RUN_LIVE_EVALS", "0") == "1"
    report = asyncio.run(run_benchmark(live=is_live))
    print(json.dumps(report, indent=2))
