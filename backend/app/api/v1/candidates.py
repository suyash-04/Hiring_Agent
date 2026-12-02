import re

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from backend.app.agents.llm_gateway import LLMGateway, cosine_similarity
from backend.app.agents.resume_evaluator import HybridResumeEvaluator
from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.db.models import AuditLog, Candidate, Job, LLMUsageLog, User
from backend.app.db.session import AsyncSessionLocal, get_db
from backend.app.integrations.storage import get_storage
from backend.app.schemas.api import CandidateDecisionUpdate, CandidateOut, SemanticCandidateHit
from backend.app.services.resume_parser import ResumeParseError, validate_and_extract_resume
from backend.app.workers.event_bus import event_bus
from backend.app.workers.tasks import enqueue_job_evaluation, sync_candidate_outbox_draft

router = APIRouter(tags=["candidates"])

EMAIL_EXTRACT_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


@router.get("/jobs/{job_id}/candidates", response_model=list[CandidateOut])
async def list_candidates(
    job_id: str,
    stage: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[CandidateOut]:
    stmt = select(Candidate).where(Candidate.job_id == job_id)
    if stage:
        stmt = stmt.where(Candidate.stage == stage)
    stmt = stmt.order_by(Candidate.overall_score.desc().nullslast(), Candidate.created_at.desc())
    rows = (await db.execute(stmt)).scalars().all()
    return [CandidateOut.model_validate(c) for c in rows]


@router.post(
    "/jobs/{job_id}/candidates/upload",
    response_model=list[CandidateOut],
    status_code=status.HTTP_201_CREATED,
)
async def bulk_upload_resumes(
    job_id: str,
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[CandidateOut]:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    settings = get_settings()
    storage = get_storage(settings)
    created: list[Candidate] = []

    for idx, upload in enumerate(files):
        raw_bytes = await upload.read()
        filename = upload.filename or f"resume_{idx}.pdf"
        try:
            text = validate_and_extract_resume(filename, raw_bytes, max_bytes=settings.max_resume_bytes)
        except ResumeParseError as exc:
            raise HTTPException(status_code=400, detail=f"{filename}: {exc}") from exc

        email_match = EMAIL_EXTRACT_RE.search(text)
        base_name = re.sub(r"\.[^.]+$", "", filename).replace("_", " ").replace("-", " ").strip()
        email = (
            email_match.group(0).lower()
            if email_match
            else f"{re.sub(r'[^a-z0-9]+', '.', base_name.lower()).strip('.') or f'candidate{idx}'}@uploaded.local"
        )
        first_line = next((ln.strip() for ln in text.splitlines() if 2 < len(ln.strip()) < 60), base_name)
        full_name = first_line if "@" not in first_line else base_name.title()

        existing = (
            await db.execute(
                select(Candidate).where(Candidate.job_id == job.id, Candidate.email == email)
            )
        ).scalar_one_or_none()
        if existing:
            continue

        storage_key = storage.put_bytes(
            folder=f"job_{job.id}",
            filename=filename,
            data=raw_bytes,
            content_type=upload.content_type or "application/octet-stream",
        )
        cand = Candidate(
            job_id=job.id,
            full_name=full_name[:160],
            email=email[:255],
            source="recruiter_upload",
            resume_storage_key=storage_key,
            resume_filename=filename,
            resume_text=text,
            stage="applied",
        )
        db.add(cand)
        created.append(cand)

    await db.commit()
    for c in created:
        await db.refresh(c)
    return [CandidateOut.model_validate(c) for c in created]


@router.post("/jobs/{job_id}/evaluate")
async def trigger_evaluation(
    job_id: str,
    force: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, object]:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    task_id = await enqueue_job_evaluation(
        job.id, force=force, session_factory=AsyncSessionLocal
    )
    return {"status": "queued", "job_id": job.id, "task_id": task_id, "force": force}


@router.get("/jobs/{job_id}/events")
async def stream_job_events(
    job_id: str,
    _: User = Depends(get_current_user),
) -> EventSourceResponse:
    return EventSourceResponse(event_bus.subscribe(job_id))


@router.patch("/candidates/{candidate_id}/decision", response_model=CandidateOut)
async def override_candidate_decision(
    candidate_id: str,
    payload: CandidateDecisionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    candidate = await db.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    job = await db.get(Job, candidate.job_id)

    previous_stage = candidate.stage
    candidate.recruiter_override_decision = payload.decision
    candidate.stage = payload.decision
    if payload.notes is not None:
        candidate.recruiter_notes = payload.notes

    if job:
        await sync_candidate_outbox_draft(
            db=db, job=job, candidate=candidate, is_manual_override=True
        )

    db.add(
        AuditLog(
            actor_email=current_user.email,
            action="candidate_decision_override",
            entity_type="candidate",
            entity_id=candidate.id,
            details={
                "candidate_name": candidate.full_name,
                "from_stage": previous_stage,
                "to_stage": payload.decision,
            },
        )
    )

    await db.commit()
    await db.refresh(candidate)
    return CandidateOut.model_validate(candidate)


@router.get("/jobs/{job_id}/candidates/search", response_model=list[SemanticCandidateHit])
async def semantic_search_candidates(
    job_id: str,
    q: str = Query(..., min_length=2, max_length=300),
    limit: int = Query(default=20, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[SemanticCandidateHit]:
    """Semantic Talent Search across candidate resumes using pgvector / cosine similarity."""
    gateway = LLMGateway()
    query_embedding = await gateway.embed_text(q)

    rows = (
        await db.execute(select(Candidate).where(Candidate.job_id == job_id))
    ).scalars().all()

    scored: list[SemanticCandidateHit] = []
    mutated = False
    for cand in rows:
        emb = cand.resume_embedding
        if not emb and cand.resume_text:
            emb = await gateway.embed_text(cand.resume_text)
            cand.resume_embedding = emb
            mutated = True
        sim = cosine_similarity(query_embedding, emb or [])
        scored.append(
            SemanticCandidateHit(
                candidate=CandidateOut.model_validate(cand),
                query_similarity=round(sim, 3),
            )
        )

    if mutated:
        await db.commit()

    scored.sort(key=lambda item: item.query_similarity, reverse=True)
    return scored[:limit]


@router.post("/candidates/{candidate_id}/interview-guide", response_model=CandidateOut)
async def generate_candidate_interview_guide(
    candidate_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CandidateOut:
    """AI Interview Copilot: generate a tailored 1:1 technical interview guide grounded in resume claims & gaps."""
    candidate = await db.get(Candidate, candidate_id)
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    job = await db.get(Job, candidate.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    evaluator = HybridResumeEvaluator()
    guide, meta = await evaluator.generate_interview_guide(
        job_title=job.title,
        jd_markdown=job.jd_markdown or job.raw_requirements,
        candidate_name=candidate.full_name,
        resume_text=candidate.resume_text,
        evaluation_json=candidate.evaluation_json,
    )
    candidate.interview_guide_json = guide.model_dump()
    db.add(
        LLMUsageLog(
            job_id=job.id,
            workflow_name="interview_copilot_guide",
            provider=meta.provider,
            model=meta.model,
            prompt_tokens=meta.prompt_tokens,
            completion_tokens=meta.completion_tokens,
            estimated_cost_usd=meta.estimated_cost_usd,
            latency_ms=meta.latency_ms,
        )
    )
    db.add(
        AuditLog(
            actor_email=current_user.email,
            action="interview_guide_generated",
            entity_type="candidate",
            entity_id=candidate.id,
            details={"candidate_name": candidate.full_name, "job_title": job.title},
        )
    )
    await db.commit()
    await db.refresh(candidate)
    return CandidateOut.model_validate(candidate)
