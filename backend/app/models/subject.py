import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, SmallInteger, Numeric, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    color_hex: Mapped[str] = mapped_column(String(7), default="#6366f1")
    target_hours_week: Mapped[float | None] = mapped_column(Numeric(5, 2))
    priority_level: Mapped[int] = mapped_column(SmallInteger, default=2)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="subjects")
    tasks: Mapped[list["Task"]] = relationship("Task", back_populates="subject")
    study_sessions: Mapped[list["StudySession"]] = relationship("StudySession", back_populates="subject")
    syllabus_data: Mapped[list["SyllabusData"]] = relationship("SyllabusData", back_populates="subject", cascade="all, delete-orphan")
    exam_results: Mapped[list["ExamResult"]] = relationship("ExamResult", back_populates="subject")
    predictions: Mapped[list["PredictionHistory"]] = relationship("PredictionHistory", back_populates="subject")
