import uuid
from datetime import datetime, time
from sqlalchemy import String, Boolean, SmallInteger, DateTime, Time, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ScheduleSlot(Base):
    __tablename__ = "schedule_slots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schedule_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 0=Mon..6=Sun
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    slot_type: Mapped[str] = mapped_column(String(30), default="study")
    title: Mapped[str | None] = mapped_column(String(255))
    is_fixed: Mapped[bool] = mapped_column(Boolean, default=False)
    color_override: Mapped[str | None] = mapped_column(String(7))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    schedule: Mapped["Schedule"] = relationship("Schedule", back_populates="slots")
    subject: Mapped["Subject | None"] = relationship("Subject")
    tasks: Mapped[list["Task"]] = relationship("Task", back_populates="schedule_slot")
