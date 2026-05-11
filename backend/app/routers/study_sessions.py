import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from app.database import get_db
from app.models.study_session import StudySession
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/study-sessions", tags=["study-sessions"])


class SessionCreate(BaseModel):
    task_id: uuid.UUID | None = None
    subject_id: uuid.UUID | None = None
    started_at: datetime
    planned_duration_min: int | None = None
    technique_used: str = "standard"
    notes: str | None = None


class SessionComplete(BaseModel):
    ended_at: datetime
    completion_status: str = "completed"
    completion_percent: int = 100
    focus_score: float | None = None
    interruption_count: int = 0
    notes: str | None = None


class SessionOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID | None
    subject_id: uuid.UUID | None
    started_at: datetime
    ended_at: datetime | None
    planned_duration_min: int | None
    actual_duration_min: int | None
    completion_status: str
    completion_percent: int
    focus_score: float | None
    technique_used: str
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("", response_model=list[SessionOut])
async def list_sessions(
    subject_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(StudySession).where(StudySession.user_id == user.id)
    if subject_id:
        q = q.where(StudySession.subject_id == subject_id)
    result = await db.execute(q.order_by(StudySession.started_at.desc()).limit(100))
    return result.scalars().all()


@router.post("", response_model=SessionOut, status_code=201)
async def start_session(body: SessionCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = body.model_dump()
    data["day_of_week"] = body.started_at.weekday()
    data["hour_of_day"] = body.started_at.hour
    session = StudySession(user_id=user.id, **data)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.post("/{session_id}/complete", response_model=SessionOut)
async def complete_session(session_id: uuid.UUID, body: SessionComplete, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(StudySession).where(StudySession.id == session_id, StudySession.user_id == user.id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "Session not found")

    session.ended_at = body.ended_at
    session.completion_status = body.completion_status
    session.completion_percent = body.completion_percent
    session.focus_score = body.focus_score
    session.interruption_count = body.interruption_count
    if body.notes:
        session.notes = body.notes

    if session.started_at and body.ended_at:
        delta = body.ended_at - session.started_at
        session.actual_duration_min = int(delta.total_seconds() / 60)

    await db.commit()
    await db.refresh(session)
    return session
