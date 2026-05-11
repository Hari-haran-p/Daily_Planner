import uuid
from datetime import datetime
from sqlalchemy import String, SmallInteger, Numeric, DateTime, ForeignKey, ARRAY, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ExamResult(Base):
    __tablename__ = "exam_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    exam_type: Mapped[str] = mapped_column(String(30), default="ai_generated")
    trigger_type: Mapped[str] = mapped_column(String(30), default="manual")  # manual | task_overdue
    triggered_by_task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    total_marks: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    scored_marks: Mapped[float | None] = mapped_column(Numeric(5, 2))
    percentage: Mapped[float | None] = mapped_column(Numeric(5, 2))
    weak_topics: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    strong_topics: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    question_data: Mapped[list | None] = mapped_column(JSONB)
    difficulty_level: Mapped[int] = mapped_column(SmallInteger, default=3)
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="exam_results")
    subject: Mapped["Subject"] = relationship("Subject", back_populates="exam_results")
