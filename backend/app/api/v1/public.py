import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from backend.app.core.rate_limit import public_apply_rate_limit, public_booking_rate_limit
from backend.app.db.models import Candidate, Interview, InterviewSlot, Job
from backend.app.db.session import get_db
from backend.app.integrations.calendar_adapter import build_individual_ics
from backend.app.integrations.email_adapter import get_email_provider
from backend.app.integrations.storage import get_storage
from backend.app.schemas.api import (
    InterviewBookRequest,
    InterviewSlotOut,
    PublicJobOut,
)
from backend.app.services.resume_parser import ResumeParseError, validate_and_extract_resume

router = APIRouter(prefix="/public", tags=["public-portal"])
logger = get_logger(__name__)


@router.get("/jobs/{slug}", response_model=PublicJobOut)
async def get_public_job(slug: str, db: AsyncSession = Depends(get_db)) -> PublicJobOut:
    job = (await db.execute(select(Job).where(Job.slug == slug))).scalar_one_or_none()
    if not job or job.status != "published":
        raise HTTPException(status_code=404, detail="Job opening not found or no longer accepting applications")
    return PublicJobOut(
        slug=job.slug,
        title=job.title,
        company_name=job.company_name,
        jd_markdown=job.jd_markdown,
        status=job.status,
    )


@router.post(
    "/jobs/{slug}/apply",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(public_apply_rate_limit)],
)
async def apply_to_job(
    slug: str,
    full_name: str = Form(..., min_length=2, max_length=160),
    email: str = Form(..., min_length=5, max_length=255),
    phone: str | None = Form(default=None),
    resume: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    job = (await db.execute(select(Job).where(Job.slug == slug))).scalar_one_or_none()
    if not job or job.status != "published":
        raise HTTPException(status_code=404, detail="Job opening not found or closed")

    settings = get_settings()
    raw_bytes = await resume.read()
    filename = resume.filename or "resume.pdf"
    try:
        resume_text = validate_and_extract_resume(filename, raw_bytes, max_bytes=settings.max_resume_bytes)
    except ResumeParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    normalized_email = email.strip().lower()
    existing = (
        await db.execute(
            select(Candidate).where(Candidate.job_id == job.id, Candidate.email == normalized_email)
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="An application with this email already exists for this role")

    storage = get_storage(settings)
    storage_key = storage.put_bytes(
        folder=f"job_{job.id}",
        filename=filename,
        data=raw_bytes,
        content_type=resume.content_type or "application/octet-stream",
    )

    candidate = Candidate(
        job_id=job.id,
        full_name=full_name.strip(),
        email=normalized_email,
        phone=phone.strip() if phone else None,
        source="portal",
        resume_storage_key=storage_key,
        resume_filename=filename,
        resume_text=resume_text,
        stage="applied",
    )
    db.add(candidate)
    await db.commit()
    await db.refresh(candidate)

    return {
        "status": "received",
        "application_id": candidate.id,
        "job_title": job.title,
        "company_name": job.company_name,
    }


@router.get("/schedule/{booking_token}")
async def get_booking_page(booking_token: str, db: AsyncSession = Depends(get_db)) -> dict[str, object]:
    interview = (
        await db.execute(select(Interview).where(Interview.booking_token == booking_token))
    ).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Invalid or expired booking link")

    job = await db.get(Job, interview.job_id)
    candidate = await db.get(Candidate, interview.candidate_id)
    slots = (
        await db.execute(
            select(InterviewSlot)
            .where(InterviewSlot.job_id == interview.job_id, InterviewSlot.is_booked.is_(False))
            .order_by(InterviewSlot.start_time.asc())
        )
    ).scalars().all()

    return {
        "interview_id": interview.id,
        "status": interview.status,
        "job_title": job.title if job else "",
        "company_name": job.company_name if job else "",
        "candidate_name": candidate.full_name if candidate else "",
        "scheduled_start": interview.start_time,
        "scheduled_end": interview.end_time,
        "timezone": interview.timezone,
        "meeting_link": interview.meeting_link,
        "available_slots": [InterviewSlotOut.model_validate(s) for s in slots],
    }


@router.post(
    "/schedule/{booking_token}/book",
    dependencies=[Depends(public_booking_rate_limit)],
)
async def book_interview_slot(
    booking_token: str,
    payload: InterviewBookRequest,
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    interview = (
        await db.execute(select(Interview).where(Interview.booking_token == booking_token))
    ).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=404, detail="Invalid booking token")
    if interview.status == "scheduled":
        raise HTTPException(status_code=409, detail="Interview is already scheduled")

    slot = await db.get(InterviewSlot, payload.slot_id)
    if not slot or slot.job_id != interview.job_id or slot.is_booked:
        raise HTTPException(status_code=409, detail="Selected time slot is no longer available")

    job = await db.get(Job, interview.job_id)
    candidate = await db.get(Candidate, interview.candidate_id)

    slot.is_booked = True
    meeting_link = f"https://meet.jit.si/hiringai-{uuid.uuid4().hex[:10]}"
    ics_content = build_individual_ics(
        summary=f"1:1 Interview — {job.title if job else 'Role'} ({job.company_name if job else ''})",
        description=(
            f"Private 1-on-1 interview for {candidate.full_name if candidate else 'Candidate'} "
            f"with {slot.interviewer_name}."
        ),
        start_time=slot.start_time,
        end_time=slot.end_time,
        organizer_email=slot.interviewer_email,
        attendee_email=candidate.email if candidate else "candidate@example.com",
        meeting_link=meeting_link,
    )

    interview.slot_id = slot.id
    interview.interviewer_email = slot.interviewer_email
    interview.start_time = slot.start_time
    interview.end_time = slot.end_time
    interview.timezone = slot.timezone
    interview.meeting_link = meeting_link
    interview.ics_content = ics_content
    interview.status = "scheduled"

    if candidate:
        candidate.stage = "interview_scheduled"

    await db.commit()

    # Automatically email confirmation + .ics invite to the candidate
    if candidate and job and get_settings().app_env != "test":
        try:
            provider = get_email_provider()
            await provider.send(
                to_email=candidate.email,
                subject=f"Interview Confirmed: {job.title} at {job.company_name}",
                body_markdown=(
                    f"Hi {candidate.full_name},\n\n"
                    f"Your 1-on-1 interview for **{job.title}** at **{job.company_name}** is confirmed!\n\n"
                    f"- **Interviewer:** {slot.interviewer_name}\n"
                    f"- **Time:** {slot.start_time.strftime('%Y-%m-%d %H:%M')} ({slot.timezone})\n"
                    f"- **Meeting Link:** [Join 1:1 Interview]({meeting_link})\n\n"
                    f"A calendar invite (`.ics`) is attached to this email.\n\n"
                    f"Best regards,\n{job.company_name} Talent Team"
                ),
                company_name=job.company_name,
                role_title=job.title,
                ics_attachment=ics_content,
            )
        except Exception as exc:
            logger.warning("interview_confirmation_email_failed", error=str(exc))

    return {
        "status": "scheduled",
        "start_time": slot.start_time,
        "end_time": slot.end_time,
        "timezone": slot.timezone,
        "meeting_link": meeting_link,
        "ics_download_url": f"/api/v1/public/schedule/{booking_token}/ics",
    }


@router.get("/schedule/{booking_token}/ics")
async def download_ics(booking_token: str, db: AsyncSession = Depends(get_db)) -> Response:
    interview = (
        await db.execute(select(Interview).where(Interview.booking_token == booking_token))
    ).scalar_one_or_none()
    if not interview or not interview.ics_content:
        raise HTTPException(status_code=404, detail="Calendar invite not available")
    return Response(
        content=interview.ics_content,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="interview.ics"'},
    )
