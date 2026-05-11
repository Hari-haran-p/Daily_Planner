import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from pydantic import BaseModel
from app.database import get_db
from app.models.recommendation import RecommendationLog
from app.models.feedback import UserFeedback
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/recommendations", tags=["recommendations"])


class RecOut(BaseModel):
    id: uuid.UUID
    agent_type: str
    recommendation_type: str
    title: str
    reason: str
    expected_impact: str
    confidence_score: float
    supporting_data: dict | None
    payload: dict | None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class RejectBody(BaseModel):
    reason: str | None = None


class ModifyBody(BaseModel):
    modified_payload: dict
    comment: str | None = None


# ── list / get ─────────────────────────────────────────────────────────────

@router.get("", response_model=list[RecOut])
async def list_recommendations(
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(RecommendationLog).where(RecommendationLog.user_id == user.id)
    if status:
        q = q.where(RecommendationLog.status == status)
    result = await db.execute(q.order_by(RecommendationLog.created_at.desc()).limit(100))
    return result.scalars().all()


@router.get("/{rec_id}", response_model=RecOut)
async def get_recommendation(
    rec_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RecommendationLog).where(
            RecommendationLog.id == rec_id,
            RecommendationLog.user_id == user.id,
        )
    )
    rec = result.scalar_one_or_none()
    if not rec:
        raise HTTPException(404, "Recommendation not found")
    return rec


# ── approve / reject / dismiss ─────────────────────────────────────────────

@router.post("/{rec_id}/approve")
async def approve_recommendation(
    rec_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rec = await _get_pending(rec_id, user, db)
    rec.status = "approved"
    rec.reviewed_at = datetime.now(timezone.utc)
    db.add(UserFeedback(user_id=user.id, recommendation_id=rec.id,
                        action="approved", applied_at=datetime.now(timezone.utc)))
    await db.commit()
    return {"message": "Approved", "id": str(rec_id)}


@router.post("/{rec_id}/reject")
async def reject_recommendation(
    rec_id: uuid.UUID,
    body: RejectBody,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rec = await _get_pending(rec_id, user, db)
    rec.status = "rejected"
    rec.reviewed_at = datetime.now(timezone.utc)
    db.add(UserFeedback(user_id=user.id, recommendation_id=rec.id,
                        action="rejected", user_comment=body.reason))
    await db.commit()
    return {"message": "Rejected", "id": str(rec_id)}


@router.post("/{rec_id}/dismiss")
async def dismiss_recommendation(
    rec_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(RecommendationLog).where(
            RecommendationLog.id == rec_id,
            RecommendationLog.user_id == user.id,
        )
    )
    rec = result.scalar_one_or_none()
    if not rec:
        raise HTTPException(404, "Not found")
    rec.status = "dismissed"
    rec.reviewed_at = datetime.now(timezone.utc)
    await db.commit()
    return {"message": "Dismissed"}


# ── clear all ──────────────────────────────────────────────────────────────

@router.delete("/clear-all")
async def clear_all_recommendations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        delete(UserFeedback).where(UserFeedback.user_id == user.id)
    )
    await db.execute(
        delete(RecommendationLog).where(RecommendationLog.user_id == user.id)
    )
    await db.commit()
    return {"message": "All recommendations cleared"}


# ── run analysis ───────────────────────────────────────────────────────────

@router.post("/analyze")
async def run_analysis(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Run week analysis and save recommendations. Returns immediately with count."""
    from app.services.recommendation_engine import run_analysis as _run
    count = await _run(user, db)

    from app.services.websocket_manager import ws_manager
    if count:
        await ws_manager.send(str(user.id), {
            "type": "recommendations_ready",
            "payload": {"count": count},
        })

    return {"message": f"Analysis complete — {count} recommendations generated", "count": count}


# ── legacy trigger (kept for Dashboard quick actions) ─────────────────────

class TriggerBody(BaseModel):
    trigger_event: str = "manual_analysis"


@router.post("/trigger")
async def trigger_agents(
    body: TriggerBody,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.services.recommendation_engine import run_analysis as _run
    count = await _run(user, db)

    from app.services.websocket_manager import ws_manager
    if count:
        await ws_manager.send(str(user.id), {
            "type": "recommendations_ready",
            "payload": {"count": count, "trigger_event": body.trigger_event},
        })

    return {"message": f"Analysis complete — {count} recommendations generated", "count": count}


# ── helper ─────────────────────────────────────────────────────────────────

async def _get_pending(rec_id: uuid.UUID, user: User, db: AsyncSession) -> RecommendationLog:
    result = await db.execute(
        select(RecommendationLog).where(
            RecommendationLog.id == rec_id,
            RecommendationLog.user_id == user.id,
        )
    )
    rec = result.scalar_one_or_none()
    if not rec:
        raise HTTPException(404, "Recommendation not found")
    if rec.status not in ("pending",):
        raise HTTPException(400, f"Recommendation is already {rec.status}")
    return rec
