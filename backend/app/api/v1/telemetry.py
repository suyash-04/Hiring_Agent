from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.db.models import AuditLog, Candidate, Interview, Job, LLMUsageLog, User
from backend.app.db.session import get_db
from backend.app.schemas.api import AuditLogOut, TelemetrySummaryOut

router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.get("/summary", response_model=TelemetrySummaryOut)
async def get_telemetry_summary(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TelemetrySummaryOut:
    total_jobs = int((await db.execute(select(func.count(Job.id)))).scalar_one() or 0)
    total_candidates = int((await db.execute(select(func.count(Candidate.id)))).scalar_one() or 0)
    shortlisted = int(
        (
            await db.execute(
                select(func.count(Candidate.id)).where(
                    Candidate.stage.in_(["shortlisted", "interview_scheduled", "hired"])
                )
            )
        ).scalar_one()
        or 0
    )
    scheduled_interviews = int(
        (
            await db.execute(
                select(func.count(Interview.id)).where(Interview.status == "scheduled")
            )
        ).scalar_one()
        or 0
    )

    usage_agg = (
        await db.execute(
            select(
                func.count(LLMUsageLog.id),
                func.coalesce(func.sum(LLMUsageLog.prompt_tokens + LLMUsageLog.completion_tokens), 0),
                func.coalesce(func.sum(LLMUsageLog.estimated_cost_usd), 0.0),
                func.coalesce(func.avg(LLMUsageLog.latency_ms), 0.0),
            )
        )
    ).one()

    by_wf_rows = (
        await db.execute(
            select(
                LLMUsageLog.workflow_name,
                func.count(LLMUsageLog.id),
                func.coalesce(func.sum(LLMUsageLog.prompt_tokens + LLMUsageLog.completion_tokens), 0),
                func.coalesce(func.sum(LLMUsageLog.estimated_cost_usd), 0.0),
                func.coalesce(func.avg(LLMUsageLog.latency_ms), 0.0),
            ).group_by(LLMUsageLog.workflow_name)
        )
    ).all()

    return TelemetrySummaryOut(
        total_jobs=total_jobs,
        total_candidates=total_candidates,
        shortlisted_candidates=shortlisted,
        scheduled_interviews=scheduled_interviews,
        total_llm_calls=int(usage_agg[0] or 0),
        total_tokens=int(usage_agg[1] or 0),
        total_cost_usd=round(float(usage_agg[2] or 0.0), 6),
        avg_latency_ms=round(float(usage_agg[3] or 0.0), 2),
        by_workflow=[
            {
                "workflow_name": r[0],
                "calls": int(r[1]),
                "tokens": int(r[2]),
                "cost_usd": round(float(r[3]), 6),
                "avg_latency_ms": round(float(r[4]), 2),
            }
            for r in by_wf_rows
        ],
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
async def list_audit_logs(
    limit: int = Query(default=30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AuditLogOut]:
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
    ).scalars().all()
    return [AuditLogOut.model_validate(r) for r in rows]
