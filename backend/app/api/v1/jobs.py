import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.jd_graph import JDArchitectGraph
from backend.app.agents.llm_gateway import LLMGateway
from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.db.models import AuditLog, Candidate, JDRevision, Job, User
from backend.app.db.session import get_db
from backend.app.integrations.social_adapter import publish_job_to_social
from backend.app.schemas.api import (
    JDRevisionOut,
    JobCreate,
    JobOut,
    JobReviseRequest,
    JobUpdateRubric,
)
from backend.app.workers.tasks import record_usage_logs

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = get_logger(__name__)


def _slugify(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "role"
    return f"{base}-{uuid.uuid4().hex[:6]}"


async def _serialize_job(db: AsyncSession, job: Job) -> JobOut:
    total = (
        await db.execute(select(func.count(Candidate.id)).where(Candidate.job_id == job.id))
    ).scalar_one()
    shortlisted = (
        await db.execute(
            select(func.count(Candidate.id)).where(
                Candidate.job_id == job.id,
                Candidate.stage.in_(["shortlisted", "interview_scheduled", "hired"]),
            )
        )
    ).scalar_one()
    out = JobOut.model_validate(job)
    out.candidate_count = int(total or 0)
    out.shortlisted_count = int(shortlisted or 0)
    return out


@router.get("", response_model=list[JobOut])
async def list_jobs(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[JobOut]:
    jobs = (await db.execute(select(Job).order_by(Job.updated_at.desc()))).scalars().all()
    return [await _serialize_job(db, j) for j in jobs]


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobOut:
    job = Job(
        slug=_slugify(payload.title),
        title=payload.title.strip(),
        company_name=payload.company_name.strip(),
        raw_requirements=payload.raw_requirements.strip(),
        blind_review_enabled=payload.blind_review_enabled,
        created_by=current_user.id,
        status="draft",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return await _serialize_job(db, job)


@router.get("/{job_id}", response_model=JobOut)
async def get_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> JobOut:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return await _serialize_job(db, job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> None:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    await db.delete(job)
    await db.commit()


@router.post("/{job_id}/generate-jd", response_model=JobOut)
async def generate_jd(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> JobOut:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    gateway = LLMGateway()
    architect = JDArchitectGraph(gateway)
    final_state = await architect.run(
        thread_id=f"jd-{job.id}-{job.jd_version + 1}",
        title=job.title,
        company_name=job.company_name,
        raw_requirements=job.raw_requirements,
    )

    job.parsed_requirements = final_state["parsed_requirements"]
    job.jd_markdown = final_state["jd_markdown"]
    job.rubric = final_state["rubric"]
    job.jd_version += 1
    job.jd_embedding = await gateway.embed_text(job.jd_markdown)

    db.add(
        JDRevision(
            job_id=job.id,
            version=job.jd_version,
            jd_markdown=job.jd_markdown,
            feedback=final_state.get("feedback"),
            quality_score=final_state.get("quality_score"),
        )
    )
    await record_usage_logs(db, job.id, final_state.get("usage_logs", []))
    await db.commit()
    await db.refresh(job)
    return await _serialize_job(db, job)


@router.post("/{job_id}/revise-jd", response_model=JobOut)
async def revise_jd(
    job_id: str,
    payload: JobReviseRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> JobOut:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    gateway = LLMGateway()
    architect = JDArchitectGraph(gateway)
    final_state = await architect.run(
        thread_id=f"jd-rev-{job.id}-{job.jd_version + 1}",
        title=job.title,
        company_name=job.company_name,
        raw_requirements=job.raw_requirements,
        existing_jd=job.jd_markdown,
        recruiter_instructions=payload.instructions,
    )

    job.jd_markdown = final_state["jd_markdown"]
    job.rubric = final_state["rubric"]
    job.jd_version += 1
    job.jd_embedding = await gateway.embed_text(job.jd_markdown)

    db.add(
        JDRevision(
            job_id=job.id,
            version=job.jd_version,
            jd_markdown=job.jd_markdown,
            feedback=payload.instructions,
            quality_score=final_state.get("quality_score"),
        )
    )
    await record_usage_logs(db, job.id, final_state.get("usage_logs", []))
    await db.commit()
    await db.refresh(job)
    return await _serialize_job(db, job)


@router.get("/{job_id}/revisions", response_model=list[JDRevisionOut])
async def list_revisions(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[JDRevisionOut]:
    rows = (
        await db.execute(
            select(JDRevision).where(JDRevision.job_id == job_id).order_by(JDRevision.version.desc())
        )
    ).scalars().all()
    return [JDRevisionOut.model_validate(r) for r in rows]


@router.patch("/{job_id}/rubric", response_model=JobOut)
async def update_rubric(
    job_id: str,
    payload: JobUpdateRubric,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobOut:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    total_weight = sum(c.weight for c in payload.rubric.criteria)
    if total_weight != 100:
        raise HTTPException(status_code=400, detail=f"Rubric weights must sum to 100 (got {total_weight})")
    job.rubric = payload.rubric.model_dump()
    if payload.blind_review_enabled is not None:
        job.blind_review_enabled = payload.blind_review_enabled
    db.add(
        AuditLog(
            actor_email=current_user.email,
            action="rubric_updated",
            entity_type="job",
            entity_id=job.id,
            details={"title": job.title, "blind_review": job.blind_review_enabled},
        )
    )
    await db.commit()
    await db.refresh(job)
    return await _serialize_job(db, job)


@router.post("/{job_id}/publish", response_model=JobOut)
async def publish_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobOut:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not job.jd_markdown.strip():
        raise HTTPException(status_code=400, detail="Generate a Job Description before publishing")
    job.status = "published"

    settings = get_settings()
    social_error: str | None = None
    if (
        not job.social_posted
        and settings.app_env != "test"
        and (
            (settings.facebook_page_id and settings.facebook_page_token)
            or settings.webhook_job_post_url
        )
    ):
        apply_url = f"{settings.public_app_url.rstrip('/')}/apply/{job.slug}"
        try:
            await publish_job_to_social(
                title=job.title,
                company_name=job.company_name,
                apply_url=apply_url,
                jd_excerpt=job.jd_markdown or job.raw_requirements,
                settings=settings,
            )
            job.social_posted = True
        except Exception as exc:
            social_error = str(exc)
            logger.warning("auto_social_post_failed", job_id=job.id, error=social_error)

    db.add(
        AuditLog(
            actor_email=current_user.email,
            action="job_published",
            entity_type="job",
            entity_id=job.id,
            details={"title": job.title, "social_posted": job.social_posted},
        )
    )

    await db.commit()
    await db.refresh(job)
    out = await _serialize_job(db, job)
    out.social_post_error = social_error
    return out


@router.post("/{job_id}/post-social")
async def post_job_social(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, object]:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    settings = get_settings()
    apply_url = f"{settings.public_app_url.rstrip('/')}/apply/{job.slug}"
    try:
        result = await publish_job_to_social(
            title=job.title,
            company_name=job.company_name,
            apply_url=apply_url,
            jd_excerpt=job.jd_markdown or job.raw_requirements,
            settings=settings,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    job.social_posted = True
    await db.commit()
    return result
