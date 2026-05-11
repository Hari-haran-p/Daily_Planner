import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, SmallInteger, DateTime, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    grade: Mapped[int | None] = mapped_column(SmallInteger)
    school_name: Mapped[str | None] = mapped_column(String(255))
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Kolkata")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    config_json: Mapped[dict] = mapped_column(JSONB, default=lambda: {
        "sleep": {"start": "22:00", "end": "06:00"},
        "lunch": {"start": "13:00", "end": "14:00"},
        "breaks": [{"start": "10:30", "end": "10:45"}, {"start": "16:00", "end": "16:15"}],
        "tuition": [],
        "weekend_plan": {"study_hours": 4, "free_hours": 6},
        "optimization_sensitivity": 0.7,
        "min_session_minutes": 30,
        "max_session_minutes": 120,
    })
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    subjects: Mapped[list["Subject"]] = relationship("Subject", back_populates="user", cascade="all, delete-orphan")
    tasks: Mapped[list["Task"]] = relationship("Task", back_populates="user", cascade="all, delete-orphan")
    study_sessions: Mapped[list["StudySession"]] = relationship("StudySession", back_populates="user", cascade="all, delete-orphan")
    recommendations: Mapped[list["RecommendationLog"]] = relationship("RecommendationLog", back_populates="user", cascade="all, delete-orphan")
    exam_results: Mapped[list["ExamResult"]] = relationship("ExamResult", back_populates="user", cascade="all, delete-orphan")
    predictions: Mapped[list["PredictionHistory"]] = relationship("PredictionHistory", back_populates="user", cascade="all, delete-orphan")
