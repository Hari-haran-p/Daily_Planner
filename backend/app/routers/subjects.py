import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from app.database import get_db
from app.models.subject import Subject
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/subjects", tags=["subjects"])


class SubjectCreate(BaseModel):
    name: str
    color_hex: str = "#6366f1"
    target_hours_week: float | None = None
    priority_level: int = 2


class SubjectUpdate(BaseModel):
    name: str | None = None
    color_hex: str | None = None
    target_hours_week: float | None = None
    priority_level: int | None = None
    is_active: bool | None = None


class SubjectOut(BaseModel):
    id: uuid.UUID
    name: str
    color_hex: str
    target_hours_week: float | None
    priority_level: int
    is_active: bool

    class Config:
        from_attributes = True


@router.get("", response_model=list[SubjectOut])
async def list_subjects(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Subject).where(Subject.user_id == user.id, Subject.is_active == True))
    return result.scalars().all()


@router.post("", response_model=SubjectOut, status_code=201)
async def create_subject(body: SubjectCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    subj = Subject(user_id=user.id, **body.model_dump())
    db.add(subj)
    await db.commit()
    await db.refresh(subj)
    return subj


@router.put("/{subject_id}", response_model=SubjectOut)
async def update_subject(subject_id: uuid.UUID, body: SubjectUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Subject).where(Subject.id == subject_id, Subject.user_id == user.id))
    subj = result.scalar_one_or_none()
    if not subj:
        raise HTTPException(404, "Subject not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(subj, k, v)
    await db.commit()
    await db.refresh(subj)
    return subj


@router.delete("/{subject_id}", status_code=204)
async def delete_subject(subject_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Subject).where(Subject.id == subject_id, Subject.user_id == user.id))
    subj = result.scalar_one_or_none()
    if not subj:
        raise HTTPException(404, "Subject not found")
    subj.is_active = False
    await db.commit()


