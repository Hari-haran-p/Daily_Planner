from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.study_session import StudySession
from app.models.task import Task
from app.models.subject import Subject
from app.models.exam import ExamResult
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/dashboard")
async def dashboard(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_start_dt = datetime.combine(week_start, datetime.min.time())
    week_end_dt = datetime.combine(week_start + timedelta(days=7), datetime.min.time())

    # All tasks this week
    week_tasks_q = await db.execute(
        select(Task).where(
            Task.user_id == user.id,
            Task.planned_start >= week_start_dt,
            Task.planned_start < week_end_dt,
        )
    )
    week_tasks = week_tasks_q.scalars().all()

    # Actual hours = sum of (actual_end - actual_start) for completed tasks
    actual_min = 0
    for t in week_tasks:
        if t.status == "completed" and t.actual_start and t.actual_end:
            actual_min += max(0, int((t.actual_end - t.actual_start).total_seconds() / 60))

    # Planned hours = sum of planned_duration_min for all tasks this week
    planned_min = sum(t.planned_duration_min or 0 for t in week_tasks)

    task_stats = {
        "total": len(week_tasks),
        "completed": sum(1 for t in week_tasks if t.status == "completed"),
        "pending": sum(1 for t in week_tasks if t.status == "pending"),
        "skipped": sum(1 for t in week_tasks if t.status == "skipped"),
    }

    # Today's completed tasks
    today_done = sum(
        1 for t in week_tasks
        if t.status == "completed" and t.planned_start and t.planned_start.date() == today
    )

    # Pass probability from actual exam results — always include all subjects
    subjects_q = await db.execute(
        select(Subject).where(Subject.user_id == user.id, Subject.is_active == True)  # noqa: E712
    )
    subjects = subjects_q.scalars().all()

    exams_q = await db.execute(
        select(ExamResult).where(
            ExamResult.user_id == user.id,
            ExamResult.taken_at.isnot(None),
            ExamResult.percentage.isnot(None),
        ).order_by(ExamResult.taken_at.desc())
    )
    all_exams = exams_q.scalars().all()

    latest_exam_by_subject: dict[str, ExamResult] = {}
    for e in all_exams:
        sid = str(e.subject_id)
        if sid not in latest_exam_by_subject:
            latest_exam_by_subject[sid] = e

    PASS_THRESHOLD = 70.0
    subject_pass_probabilities = []
    for subj in subjects:
        sid = str(subj.id)
        exam = latest_exam_by_subject.get(sid)
        if exam:
            pct = float(exam.percentage)
            subject_pass_probabilities.append({
                "subject_id": sid,
                "subject_name": subj.name,
                "pass_probability": round(pct / 100, 4),
                "percentage": round(pct, 1),
                "predicted_label": "Pass" if pct >= PASS_THRESHOLD else "Fail",
                "exams_taken": sum(1 for e in all_exams if str(e.subject_id) == sid),
            })
        else:
            subject_pass_probabilities.append({
                "subject_id": sid,
                "subject_name": subj.name,
                "pass_probability": 0.0,
                "percentage": None,
                "predicted_label": "No exam",
                "exams_taken": 0,
            })

    return {
        "study_hours_this_week": round(actual_min / 60, 2),
        "planned_hours_this_week": round(planned_min / 60, 2),
        "efficiency_percent": round((actual_min / max(1, planned_min)) * 100, 1),
        "today_done": today_done,
        "task_stats": task_stats,
        "subject_pass_probabilities": subject_pass_probabilities,
    }


@router.get("/heatmap")
async def heatmap(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    sessions_q = await db.execute(
        select(StudySession).where(
            StudySession.user_id == user.id,
            StudySession.day_of_week.isnot(None),
            StudySession.hour_of_day.isnot(None),
        ).limit(500)
    )
    sessions = sessions_q.scalars().all()

    grid: dict[str, dict[str, list]] = {}
    for s in sessions:
        day = str(s.day_of_week)
        hour = str(s.hour_of_day)
        grid.setdefault(day, {}).setdefault(hour, []).append(float(s.focus_score) if s.focus_score else 5.0)

    return {
        day: {h: round(sum(scores) / len(scores), 2) for h, scores in hours.items()}
        for day, hours in grid.items()
    }


@router.get("/subjects")
async def subject_breakdown(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    subjects_q = await db.execute(
        select(Subject).where(Subject.user_id == user.id, Subject.is_active == True)
    )
    subjects = subjects_q.scalars().all()

    result = []
    for subj in subjects:
        sessions_q = await db.execute(
            select(StudySession).where(
                StudySession.user_id == user.id,
                StudySession.subject_id == subj.id,
            ).limit(200)
        )
        sessions = sessions_q.scalars().all()
        total_min = sum(s.actual_duration_min or 0 for s in sessions)
        focus_scores = [float(s.focus_score) for s in sessions if s.focus_score is not None]
        avg_focus = sum(focus_scores) / len(focus_scores) if focus_scores else 0.0
        result.append({
            "subject_id": str(subj.id),
            "subject_name": subj.name,
            "color_hex": subj.color_hex,
            "total_study_minutes": total_min,
            "total_study_hours": round(total_min / 60, 2),
            "target_hours_week": float(subj.target_hours_week) if subj.target_hours_week else None,
            "avg_focus_score": round(avg_focus, 2),
            "session_count": len(sessions),
        })
    return result


@router.get("/weak-topics")
async def weak_topics(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    exams_q = await db.execute(
        select(ExamResult)
        .where(ExamResult.user_id == user.id)
        .order_by(ExamResult.created_at.desc())
        .limit(20)
    )
    exams = exams_q.scalars().all()
    topic_counts: dict[str, int] = {}
    for exam in exams:
        for topic in (exam.weak_topics or []):
            topic_counts[topic] = topic_counts.get(topic, 0) + 1
    sorted_topics = sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)
    return [{"topic": t, "frequency": c} for t, c in sorted_topics[:20]]
