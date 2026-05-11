import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select, and_, func

from app.database import AsyncSessionLocal
from app.models.task import Task
from app.models.exam import ExamResult
from app.models.subject import Subject
from app.agents.exam_generator import generate_exam
from app.services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


async def check_overdue_tasks():
    """Find tasks past their planned_end that aren't completed and auto-generate an exam."""
    async with AsyncSessionLocal() as db:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(Task).where(
                and_(
                    Task.planned_end < now,
                    Task.status.notin_(["completed", "skipped"]),
                    Task.exam_auto_generated == False,  # noqa: E712
                    Task.subject_id.isnot(None),
                )
            )
        )
        overdue_tasks = result.scalars().all()

        for task in overdue_tasks[:3]:  # max 3 per run to avoid API rate limits
            subj_result = await db.execute(select(Subject).where(Subject.id == task.subject_id))
            subject = subj_result.scalar_one_or_none()
            if not subject:
                task.exam_auto_generated = True
                continue

            # Skip if a pending (untaken) exam already exists for this subject
            pending_check = await db.execute(
                select(func.count()).select_from(ExamResult).where(
                    and_(
                        ExamResult.user_id == task.user_id,
                        ExamResult.subject_id == task.subject_id,
                        ExamResult.taken_at.is_(None),
                        ExamResult.question_data.isnot(None),
                    )
                )
            )
            if (pending_check.scalar() or 0) > 0:
                task.exam_auto_generated = True  # mark so we don't retry
                await db.commit()
                continue

            # Skip if the latest completed exam was passed
            last_exam_q = await db.execute(
                select(ExamResult).where(
                    and_(
                        ExamResult.user_id == task.user_id,
                        ExamResult.subject_id == task.subject_id,
                        ExamResult.taken_at.isnot(None),
                    )
                ).order_by(ExamResult.taken_at.desc()).limit(1)
            )
            last_exam = last_exam_q.scalar_one_or_none()
            if last_exam and last_exam.percentage is not None and last_exam.percentage >= 70.0:
                task.exam_auto_generated = True
                await db.commit()
                continue

            try:
                exam_data = await generate_exam(
                    subject_name=subject.name,
                    topics=[],
                    weak_topics=[],
                    difficulty=3,
                    num_questions=10,
                )

                exam = ExamResult(
                    user_id=task.user_id,
                    subject_id=task.subject_id,
                    exam_type="ai_generated",
                    trigger_type="task_overdue",
                    triggered_by_task_id=task.id,
                    title=exam_data.get("title", f"{subject.name} Practice Exam"),
                    total_marks=sum(q.get("marks", 1) for q in exam_data.get("questions", [])) or 10,
                    difficulty_level=3,
                    question_data=exam_data.get("questions", []),
                )
                db.add(exam)
                task.exam_auto_generated = True
                await db.commit()
                await db.refresh(exam)

                pending_result = await db.execute(
                    select(func.count()).select_from(ExamResult).where(
                        and_(
                            ExamResult.user_id == task.user_id,
                            ExamResult.taken_at.is_(None),
                            ExamResult.question_data.isnot(None),
                        )
                    )
                )
                pending_count = pending_result.scalar() or 0

                await ws_manager.send(str(task.user_id), {
                    "type": "exam_auto_generated",
                    "payload": {
                        "exam_id": str(exam.id),
                        "exam_title": exam.title,
                        "subject": subject.name,
                        "task_title": task.title,
                        "pending_exams_count": pending_count,
                    },
                })
                logger.info("Auto-generated exam for overdue task %s (user %s)", task.id, task.user_id)

            except Exception:
                logger.exception("Failed to auto-generate exam for task %s", task.id)


def start_scheduler():
    scheduler.add_job(check_overdue_tasks, "interval", minutes=5, id="overdue_task_check", replace_existing=True)
    scheduler.start()
    logger.info("Task monitor scheduler started")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
