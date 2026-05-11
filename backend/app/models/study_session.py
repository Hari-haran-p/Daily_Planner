import uuid
from datetime import datetime
from sqlalchemy import String, SmallInteger, Integer, Numeric, DateTime, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class StudySession(Base):
    __tablename__ = "study_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    planned_duration_min: Mapped[int | None] = mapped_column(Integer)
    actual_duration_min: Mapped[int | None] = mapped_column(Integer)
    completion_status: Mapped[str] = mapped_column(String(20), default="completed")
    completion_percent: Mapped[int] = mapped_column(SmallInteger, default=100)
    focus_score: Mapped[float | None] = mapped_column(Numeric(4, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    interruption_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    technique_used: Mapped[str] = mapped_column(String(50), default="standard")
    day_of_week: Mapped[int | None] = mapped_column(SmallInteger)
    hour_of_day: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="study_sessions")
    task: Mapped["Task | None"] = relationship("Task", back_populates="study_sessions")
    subject: Mapped["Subject | None"] = relationship("Subject", back_populates="study_sessions")
