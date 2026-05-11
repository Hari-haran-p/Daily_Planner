import uuid
from datetime import datetime, date
from sqlalchemy import SmallInteger, Integer, Numeric, DateTime, Date, ForeignKey, func, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class PerformanceMetric(Base):
    __tablename__ = "performance_metrics"
    __table_args__ = (UniqueConstraint("user_id", "subject_id", "metric_date"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    metric_date: Mapped[date] = mapped_column(Date, nullable=False)
    week_start_date: Mapped[date | None] = mapped_column(Date)
    planned_minutes: Mapped[int | None] = mapped_column(Integer)
    actual_minutes: Mapped[int | None] = mapped_column(Integer)
    efficiency_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    completion_rate: Mapped[float | None] = mapped_column(Numeric(5, 2))
    focus_avg: Mapped[float | None] = mapped_column(Numeric(4, 2))
    streak_days: Mapped[int] = mapped_column(SmallInteger, default=0)
    skipped_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    burnout_risk_score: Mapped[float | None] = mapped_column(Numeric(4, 3))
    productivity_index: Mapped[float | None] = mapped_column(Numeric(5, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="performance_metrics")
    subject: Mapped["Subject"] = relationship("Subject", back_populates="performance_metrics")
