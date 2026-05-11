import uuid
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from pydantic import BaseModel
from app.database import get_db
from app.models.task import Task
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


class TaskCreate(BaseModel):
    title: str
    description: str | None = None
    subject_id: uuid.UUID | None = None
    task_type: str = "study"
    planned_start: datetime | None = None
    planned_end: datetime | None = None
    planned_duration_min: int | None = None
    priority: int = 3
    due_date: date | None = None
    tags: list[str] = []


class TaskStatusUpdate(BaseModel):
    status: str


class TaskComplete(BaseModel):
    actual_start: datetime
    actual_end: datetime


class TaskOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    subject_id: uuid.UUID | None
    task_type: str
    planned_start: datetime | None
    planned_end: datetime | None
    planned_duration_min: int | None
    actual_start: datetime | None
    actual_end: datetime | None
    status: str
    priority: int
    due_date: date | None
    tags: list[str]
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("", response_model=list[TaskOut])
async def list_tasks(
    status: str | None = None,
    subject_id: uuid.UUID | None = None,
    week_start: date | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = select(Task).where(Task.user_id == user.id)
    if status:
        q = q.where(Task.status == status)
    if subject_id:
        q = q.where(Task.subject_id == subject_id)
    if week_start:
        week_end = week_start + timedelta(days=7)
        q = q.where(
            and_(
                Task.planned_start >= datetime.combine(week_start, datetime.min.time()),
                Task.planned_start < datetime.combine(week_end, datetime.min.time()),
            )
        )
    result = await db.execute(q.order_by(Task.planned_start.asc().nullsfirst(), Task.created_at.desc()))
    return result.scalars().all()


@router.post("", response_model=TaskOut, status_code=201)
async def create_task(body: TaskCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    task = Task(user_id=user.id, **body.model_dump())
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")
    return task


@router.put("/{task_id}", response_model=TaskOut)
async def update_task(task_id: uuid.UUID, body: TaskCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")
    for k, v in body.model_dump().items():
        setattr(task, k, v)
    await db.commit()
    await db.refresh(task)
    return task


@router.patch("/{task_id}/status", response_model=TaskOut)
async def update_task_status(task_id: uuid.UUID, body: TaskStatusUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")
    task.status = body.status
    await db.commit()
    await db.refresh(task)
    return task


@router.patch("/{task_id}/complete")
async def complete_task(
    task_id: uuid.UUID,
    body: TaskComplete,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")

    task.status = "completed"
    task.actual_start = body.actual_start
    task.actual_end = body.actual_end
    await db.commit()
    await db.refresh(task)

    return {"task": TaskOut.model_validate(task).model_dump()}


@router.delete("/{task_id}", status_code=204)
async def delete_task(task_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(404, "Task not found")
    await db.delete(task)
    await db.commit()
