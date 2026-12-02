from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.resume_evaluator import HybridResumeEvaluator
from backend.app.api.deps import get_current_user
from backend.app.core.config import get_settings
from backend.app.core.security import generate_booking_token
from backend.app.db.models import Candidate, Interview, InterviewSlot, Job, OutreachDraft, User
from backend.app.db.session import get_db
from backend.app.integrations.email_adapter import get_email_provider
from backend.app.schemas.api import InterviewOut, InterviewSlotCreate, InterviewSlotOut

router = APIRouter(tags=["interviews"])


async def _draft_and_send_booking_email(
    db: AsyncSession,
    job: Job,
    candidate: Candidate,
    booking_url: str,
    approver_id: str,
    auto_send: bool = True,
) -> OutreachDraft:
    evaluator = HybridResumeEvaluator()
    draft_content, _meta = await evaluator.draft_outreach_email(
        candidate_name=candidate.full_name,
        job_title=job.title,
        company_name=job.company_name,
        email_type="interview_invite",
        booking_url=booking_url,
    )

    draft = OutreachDraft(
        job_id=job.id,
        candidate_id=candidate.id,
        email_type="interview_invite",
        to_email=candidate.email,
        subject=draft_content.subject,
        body_markdown=draft_content.body_markdown,
        status="pending_approval",
    )
    db.add(draft)
    await db.flush()

    if auto_send:
        provider = get_email_provider()
        try:
            await provider.send(
                to_email=draft.to_email,
                subject=draft.subject,
                body_markdown=draft.body_markdown,
                company_name=job.company_name,
                role_title=job.title,
            )
            draft.status = "sent"
            draft.approved_by = approver_id
            draft.sent_at = datetime.now(UTC)
            draft.error_message = None
        except Exception as exc:
            draft.status = "failed"
            draft.error_message = str(exc)

    return draft


@router.get("/jobs/{job_id}/slots", response_model=list[InterviewSlotOut])
async def list_slots(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[InterviewSlotOut]:
    rows = (
        await db.execute(
            select(InterviewSlot)
            .where(InterviewSlot.job_id == job_id)
            .order_by(InterviewSlot.start_time.asc())
        )
    ).scalars().all()
    return [InterviewSlotOut.model_validate(s) for s in rows]


@router.post(
    "/jobs/{job_id}/slots",
    response_model=InterviewSlotOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_slot(
    job_id: str,
    payload: InterviewSlotCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> InterviewSlotOut:
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if payload.end_time <= payload.start_time:
        raise HTTPException(status_code=400, detail="end_time must be after start_time")

    slot = InterviewSlot(
        job_id=job.id,
        interviewer_name=payload.interviewer_name.strip(),
        interviewer_email=payload.interviewer_email.lower(),
        start_time=payload.start_time,
        end_time=payload.end_time,
        timezone=payload.timezone,
    )
    db.add(slot)
    await db.commit()
    await db.refresh(slot)
    return InterviewSlotOut.model_validate(slot)


@router.get("/jobs/{job_id}/interviews", response_model=list[InterviewOut])
async def list_interviews(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[InterviewOut]:
    settings = get_settings()
    rows = (
        await db.execute(
            select(Interview)
            .where(Interview.job_id == job_id)
            .order_by(Interview.created_at.desc())
        )
    ).scalars().all()

    results: list[InterviewOut] = []
    for iv in rows:
        cand = await db.get(Candidate, iv.candidate_id)
        out = InterviewOut.model_validate(iv)
        out.candidate_name = cand.full_name if cand else None
        out.candidate_email = cand.email if cand else None
        out.booking_url = f"{settings.public_app_url.rstrip('/')}/schedule/{iv.booking_token}"
        results.append(out)
    return results


@router.post(
    "/jobs/{job_id}/interviews/invite-shortlisted",
    response_model=list[InterviewOut],
    status_code=status.HTTP_201_CREATED,
)
async def invite_shortlisted_candidates(
    job_id: str,
    auto_send: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InterviewOut]:
    """
    Create unique, private 1-on-1 booking links for every shortlisted candidate
    and immediately email each candidate their personal booking link.
    """
    job = await db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    settings = get_settings()
    shortlisted = (
        await db.execute(
            select(Candidate).where(
                Candidate.job_id == job_id,
                Candidate.stage == "shortlisted",
            )
        )
    ).scalars().all()

    created_interviews: list[InterviewOut] = []
    for cand in shortlisted:
        existing = (
            await db.execute(
                select(Interview).where(
                    Interview.job_id == job_id,
                    Interview.candidate_id == cand.id,
                )
            )
        ).scalars().first()
        if existing:
            iv = existing
        else:
            iv = Interview(
                job_id=job.id,
                candidate_id=cand.id,
                booking_token=generate_booking_token(),
                status="pending_booking",
            )
            db.add(iv)
            await db.flush()

        booking_url = f"{settings.public_app_url.rstrip('/')}/schedule/{iv.booking_token}"

        # Email the booking link if candidate hasn't booked yet
        if iv.status == "pending_booking":
            await _draft_and_send_booking_email(
                db=db,
                job=job,
                candidate=cand,
                booking_url=booking_url,
                approver_id=current_user.id,
                auto_send=auto_send,
            )

        out = InterviewOut.model_validate(iv)
        out.candidate_name = cand.full_name
        out.candidate_email = cand.email
        out.booking_url = booking_url
        created_interviews.append(out)

    await db.commit()
    return created_interviews


@router.post("/interviews/{interview_id}/send-invite")
async def send_single_interview_invite(
    interview_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, object]:
    """Send or resend the private 1:1 booking link email to a specific candidate."""
    iv = await db.get(Interview, interview_id)
    if not iv:
        raise HTTPException(status_code=404, detail="Interview not found")
    job = await db.get(Job, iv.job_id)
    cand = await db.get(Candidate, iv.candidate_id)
    if not job or not cand:
        raise HTTPException(status_code=404, detail="Associated job or candidate not found")

    settings = get_settings()
    booking_url = f"{settings.public_app_url.rstrip('/')}/schedule/{iv.booking_token}"
    draft = await _draft_and_send_booking_email(
        db=db,
        job=job,
        candidate=cand,
        booking_url=booking_url,
        approver_id=current_user.id,
        auto_send=True,
    )
    await db.commit()
    if draft.status == "failed":
        raise HTTPException(status_code=502, detail=draft.error_message or "Failed to send booking email")
    return {"status": "sent", "to_email": cand.email, "booking_url": booking_url}
