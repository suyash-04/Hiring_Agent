import asyncio
from typing import Any

from arq.connections import RedisSettings, create_pool
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.llm_gateway import LLMGateway
from backend.app.agents.resume_evaluator import HybridResumeEvaluator
from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.db.models import Candidate, Job, LLMUsageLog, OutreachDraft
from backend.app.db.session import AsyncSessionLocal
from backend.app.workers.event_bus import event_bus

logger = get_logger(__name__)


async def sync_candidate_outbox_draft(
    db: AsyncSession,
    job: Job,
    candidate: Candidate,
    evaluator: HybridResumeEvaluator | None = None,
    evaluation_summary: str = "",
    is_manual_override: bool = False,
) -> None:
    """
    Keep unsent HITL Outbox drafts strictly in sync with a candidate's current stage:
    - shortlisted -> ensure 1 unsent 'shortlist' draft, remove any unsent 'rejection' drafts
    - rejected    -> ensure 1 unsent 'rejection' draft, remove any unsent 'shortlist' drafts
    - maybe       -> remove any unsent 'shortlist'/'rejection' drafts (no premature rejection!)
    """
    stage = candidate.stage
    if stage not in ("shortlisted", "rejected", "maybe"):
        return

    desired_type: str | None = (
        "shortlist" if stage == "shortlisted" else "rejection" if stage == "rejected" else None
    )

    # Remove unsent drafts of opposite/stale types
    stale_types = [t for t in ("shortlist", "rejection") if t != desired_type]
    if stale_types:
        await db.execute(
            delete(OutreachDraft).where(
                OutreachDraft.candidate_id == candidate.id,
                OutreachDraft.email_type.in_(stale_types),
                OutreachDraft.status.in_(["pending_approval", "failed"]),
            )
        )

    if not desired_type:
        return

    # During automated re-screening, skip if a draft of this type was already sent.
    # During an explicit manual recruiter override, always ensure a fresh unsent draft is ready.
    if not is_manual_override:
        already_sent = (
            await db.execute(
                select(OutreachDraft).where(
                    OutreachDraft.candidate_id == candidate.id,
                    OutreachDraft.email_type == desired_type,
                    OutreachDraft.status == "sent",
                )
            )
        ).scalars().first()
        if already_sent:
            return

    existing_unsent = (
        await db.execute(
            select(OutreachDraft)
            .where(
                OutreachDraft.candidate_id == candidate.id,
                OutreachDraft.email_type == desired_type,
                OutreachDraft.status.in_(["pending_approval", "failed"]),
            )
            .order_by(OutreachDraft.created_at.desc())
        )
    ).scalars().all()

    # Deduplicate if multiple stale unsent drafts existed
    primary_draft = existing_unsent[0] if existing_unsent else None
    for extra in existing_unsent[1:]:
        await db.delete(extra)

    eval_runner = evaluator or HybridResumeEvaluator()
    draft, draft_meta = await eval_runner.draft_outreach_email(
        candidate_name=candidate.full_name,
        job_title=job.title,
        company_name=job.company_name,
        email_type=desired_type,
        evaluation_summary=evaluation_summary
        or (candidate.evaluation_json or {}).get("summary", ""),
    )

    if primary_draft:
        primary_draft.subject = draft.subject
        primary_draft.body_markdown = draft.body_markdown
        primary_draft.status = "pending_approval"
        primary_draft.error_message = None
    else:
        db.add(
            OutreachDraft(
                job_id=job.id,
                candidate_id=candidate.id,
                email_type=desired_type,
                to_email=candidate.email,
                subject=draft.subject,
                body_markdown=draft.body_markdown,
                status="pending_approval",
            )
        )

    db.add(
        LLMUsageLog(
            job_id=job.id,
            workflow_name=f"outreach_draft_{desired_type}",
            provider=draft_meta.provider,
            model=draft_meta.model,
            prompt_tokens=draft_meta.prompt_tokens,
            completion_tokens=draft_meta.completion_tokens,
            estimated_cost_usd=draft_meta.estimated_cost_usd,
            latency_ms=draft_meta.latency_ms,
        )
    )


async def _evaluate_one_candidate(
    session_factory: Any,
    job: Job,
    candidate_id: str,
    evaluator: HybridResumeEvaluator,
    semaphore: asyncio.Semaphore,
) -> dict[str, Any]:
    async with semaphore, session_factory() as db:
        candidate = await db.get(Candidate, candidate_id)
        if not candidate:
            return {"candidate_id": candidate_id, "status": "missing"}

        previous_stage = candidate.stage
        try:
            candidate.stage = "screening"
            candidate.evaluation_error = None
            await db.commit()

            rubric = job.rubric or {
                "criteria": [
                    {
                        "name": "Role Alignment",
                        "weight": 100,
                        "must_have": True,
                        "scoring_guide": job.raw_requirements or job.title,
                    }
                ],
                "shortlist_threshold": 75,
                "maybe_threshold": 55,
            }

            result, resume_emb, eval_meta = await evaluator.evaluate(
                jd_markdown=job.jd_markdown or job.raw_requirements,
                rubric=rubric,
                resume_text=candidate.resume_text,
                candidate_name=candidate.full_name,
                blind_review=job.blind_review_enabled,
                jd_embedding=job.jd_embedding,
            )

            candidate.resume_embedding = resume_emb
            candidate.overall_score = result.overall_score
            candidate.semantic_similarity = result.semantic_similarity
            candidate.evaluation_json = result.model_dump()
            candidate.prompt_injection_flagged = result.injection_attempt_detected

            # Preserve explicit human recruiter override; otherwise apply AI decision
            if candidate.recruiter_override_decision:
                candidate.stage = candidate.recruiter_override_decision
            else:
                candidate.stage = (
                    "shortlisted"
                    if result.decision == "shortlist"
                    else "maybe"
                    if result.decision == "maybe"
                    else "rejected"
                )

            db.add(
                LLMUsageLog(
                    job_id=job.id,
                    workflow_name="resume_evaluation",
                    provider=eval_meta.provider,
                    model=eval_meta.model,
                    prompt_tokens=eval_meta.prompt_tokens,
                    completion_tokens=eval_meta.completion_tokens,
                    estimated_cost_usd=eval_meta.estimated_cost_usd,
                    latency_ms=eval_meta.latency_ms,
                )
            )

            await sync_candidate_outbox_draft(
                db=db,
                job=job,
                candidate=candidate,
                evaluator=evaluator,
                evaluation_summary=result.summary,
            )

            await db.commit()
            return {
                "candidate_id": candidate.id,
                "full_name": candidate.full_name,
                "overall_score": candidate.overall_score,
                "decision": result.decision,
                "stage": candidate.stage,
                "injection_flagged": candidate.prompt_injection_flagged,
                "status": "evaluated",
            }
        except Exception as exc:
            logger.exception("candidate_evaluation_failed", candidate_id=candidate_id, error=str(exc))
            candidate.evaluation_error = str(exc)
            candidate.stage = candidate.recruiter_override_decision or (
                previous_stage if previous_stage != "screening" else "applied"
            )
            await db.commit()
            return {
                "candidate_id": candidate_id,
                "status": "error",
                "error": str(exc),
            }


async def run_job_evaluation(
    job_id: str,
    candidate_ids: list[str] | None = None,
    force: bool = False,
    session_factory: Any = None,
) -> dict[str, Any]:
    """Evaluate unscreened (or all when force=True) candidates for a job with bounded concurrency."""
    sf = session_factory or AsyncSessionLocal
    settings = get_settings()
    gateway = LLMGateway(settings)
    evaluator = HybridResumeEvaluator(gateway)

    async with sf() as db:
        job = await db.get(Job, job_id)
        if not job:
            return {"status": "not_found", "job_id": job_id}

        if job.jd_embedding is None and (job.jd_markdown or job.raw_requirements):
            job.jd_embedding = await gateway.embed_text(job.jd_markdown or job.raw_requirements)
            await db.commit()

        stmt = select(Candidate.id).where(Candidate.job_id == job_id)
        if candidate_ids:
            stmt = stmt.where(Candidate.id.in_(candidate_ids))
        elif not force:
            stmt = stmt.where(Candidate.overall_score.is_(None))
        rows = (await db.execute(stmt)).scalars().all()
        target_ids = list(rows)

    total = len(target_ids)
    await event_bus.publish(job_id, "evaluation_started", {"total": total})
    if total == 0:
        await event_bus.publish(
            job_id, "evaluation_completed", {"total": 0, "completed": 0, "errors": 0}
        )
        return {"status": "completed", "total": 0, "completed": 0, "errors": 0}

    semaphore = asyncio.Semaphore(settings.llm_max_concurrency)
    completed = 0
    errors = 0

    async def _run_and_emit(cid: str) -> dict[str, Any]:
        nonlocal completed, errors
        res = await _evaluate_one_candidate(sf, job, cid, evaluator, semaphore)
        completed += 1
        if res.get("status") == "error":
            errors += 1
        await event_bus.publish(
            job_id,
            "candidate_evaluated",
            {
                "completed": completed,
                "total": total,
                "result": res,
            },
        )
        return res

    results = await asyncio.gather(*[_run_and_emit(cid) for cid in target_ids])
    summary = {
        "status": "completed",
        "total": total,
        "completed": completed,
        "errors": errors,
        "results": results,
    }
    await event_bus.publish(job_id, "evaluation_completed", summary)
    return summary


async def enqueue_job_evaluation(
    job_id: str,
    candidate_ids: list[str] | None = None,
    force: bool = False,
    session_factory: Any = None,
) -> str:
    """Dispatch evaluation to Redis/ARQ in production or run asynchronously inline in dev/test."""
    settings = get_settings()
    if settings.task_backend == "arq":
        pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        try:
            job = await pool.enqueue_job("arq_evaluate_job", job_id, candidate_ids, force)
            return job.job_id if job else "queued"
        finally:
            await pool.aclose()

    asyncio.create_task(
        run_job_evaluation(job_id, candidate_ids, force=force, session_factory=session_factory)
    )
    return "inline"


async def arq_evaluate_job(
    ctx: dict[str, Any],
    job_id: str,
    candidate_ids: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    return await run_job_evaluation(job_id, candidate_ids, force=force)


class WorkerSettings:
    functions = [arq_evaluate_job]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 10
    job_timeout = 600


async def record_usage_logs(
    db: AsyncSession, job_id: str | None, logs: list[dict[str, Any]]
) -> None:
    for item in logs:
        db.add(
            LLMUsageLog(
                job_id=job_id,
                workflow_name=str(item.get("workflow_name", "unknown")),
                provider=str(item.get("provider", "mock")),
                model=str(item.get("model", "mock")),
                prompt_tokens=int(item.get("prompt_tokens", 0)),
                completion_tokens=int(item.get("completion_tokens", 0)),
                estimated_cost_usd=float(item.get("estimated_cost_usd", 0.0)),
                latency_ms=float(item.get("latency_ms", 0.0)),
            )
        )
