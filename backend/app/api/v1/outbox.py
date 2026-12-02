from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.db.models import AuditLog, Job, OutreachDraft, User
from backend.app.db.session import get_db
from backend.app.integrations.email_adapter import get_email_provider
from backend.app.schemas.api import OutreachDraftOut, OutreachDraftUpdate

router = APIRouter(tags=["outbox"])


@router.get("/jobs/{job_id}/outbox", response_model=list[OutreachDraftOut])
async def list_outbox_drafts(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[OutreachDraftOut]:
    rows = (
        await db.execute(
            select(OutreachDraft)
            .where(OutreachDraft.job_id == job_id)
            .order_by(OutreachDraft.created_at.desc())
        )
    ).scalars().all()
    return [OutreachDraftOut.model_validate(d) for d in rows]


@router.patch("/outbox/{draft_id}", response_model=OutreachDraftOut)
async def update_draft(
    draft_id: str,
    payload: OutreachDraftUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> OutreachDraftOut:
    draft = await db.get(OutreachDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot edit an already sent email")
    draft.subject = payload.subject.strip()
    draft.body_markdown = payload.body_markdown.strip()
    await db.commit()
    await db.refresh(draft)
    return OutreachDraftOut.model_validate(draft)


@router.post("/outbox/{draft_id}/approve-and-send", response_model=OutreachDraftOut)
async def approve_and_send_draft(
    draft_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OutreachDraftOut:
    draft = await db.get(OutreachDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    if draft.status == "sent":
        return OutreachDraftOut.model_validate(draft)

    job = await db.get(Job, draft.job_id)
    provider = get_email_provider()
    try:
        await provider.send(
            to_email=draft.to_email,
            subject=draft.subject,
            body_markdown=draft.body_markdown,
            company_name=job.company_name if job else "Hiring AI",
            role_title=job.title if job else None,
        )
        draft.status = "sent"
        draft.approved_by = current_user.id
        draft.sent_at = datetime.now(UTC)
        draft.error_message = None
        db.add(
            AuditLog(
                actor_email=current_user.email,
                action="outreach_email_sent",
                entity_type="outreach_draft",
                entity_id=draft.id,
                details={"to_email": draft.to_email, "email_type": draft.email_type},
            )
        )
    except Exception as exc:
        draft.status = "failed"
        draft.error_message = str(exc)

    await db.commit()
    await db.refresh(draft)
    return OutreachDraftOut.model_validate(draft)
