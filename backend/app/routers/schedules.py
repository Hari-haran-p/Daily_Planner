from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, delete
from pydantic import BaseModel
from app.database import get_db
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/schedules", tags=["schedules"])


class GenerateRequest(BaseModel):
    trigger_event: str = "new_week"


@router.post("/generate")
async def generate_schedule(
    body: GenerateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.agents.coordinator import run_coordinator
    context = {
        "user_config": user.config_json,
        "subjects": [],
        "current_schedule": {},
        "recent_sessions": [],
        "performance_summary": {},
        "syllabus_coverage": {},
        "pending_recommendations": [],
        "recent_exam_results": [],
    }
    background_tasks.add_task(run_coordinator, str(user.id), body.trigger_event, context)
    return {"message": "AI agents started", "trigger_event": body.trigger_event}


@router.post("/generate-week")
async def generate_week(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.models.task import Task
    from app.models.subject import Subject

    config = dict(user.config_json or {})

    subjects_q = await db.execute(
        select(Subject).where(Subject.user_id == user.id, Subject.is_active == True)  # noqa: E712
    )
    subjects = subjects_q.scalars().all()

    # Auto-seed the 4 fixed 12th-standard subjects if none exist yet
    if not subjects:
        defaults = [
            {"name": "Physics",          "color_hex": "#3b82f6", "target_hours_week": 5.0, "priority_level": 3},
            {"name": "Maths",            "color_hex": "#6366f1", "target_hours_week": 6.0, "priority_level": 3},
            {"name": "Chemistry",        "color_hex": "#10b981", "target_hours_week": 5.0, "priority_level": 3},
            {"name": "Computer Science", "color_hex": "#8b5cf6", "target_hours_week": 4.0, "priority_level": 2},
        ]
        for d in defaults:
            db.add(Subject(user_id=user.id, **d))
        await db.commit()
        subjects_q = await db.execute(
            select(Subject).where(Subject.user_id == user.id, Subject.is_active == True)  # noqa: E712
        )
        subjects = subjects_q.scalars().all()

    # ── Analyse last 7 days of completed tasks and update config ─────────
    subj_id_to_name = {str(s.id): s.name for s in subjects}
    today = date.today()
    analysis_start = datetime.combine(today - timedelta(days=7), datetime.min.time())
    analysis_end   = datetime.combine(today, datetime.min.time())

    past_q = await db.execute(
        select(Task).where(
            and_(
                Task.user_id == user.id,
                Task.status == "completed",
                Task.actual_start.isnot(None),
                Task.actual_end.isnot(None),
                Task.actual_start >= analysis_start,
                Task.actual_start < analysis_end,
            )
        )
    )
    past_tasks = past_q.scalars().all()

    timing_adjustments: list[dict] = []

    if past_tasks:
        SMOOTHING = 0.7

        def smooth_dur(old: int, avg: float) -> int:
            return max(10, min(240, round(SMOOTHING * old + (1 - SMOOTHING) * avg)))

        study_wd: dict[str, list[int]] = {}
        study_we: dict[str, list[int]] = {}
        hw_durs:  list[int] = []
        rev_durs: list[int] = []

        for t in past_tasks:
            dur = max(5, int((t.actual_end - t.actual_start).total_seconds() / 60))
            if t.task_type == "study" and t.subject_id:
                name = subj_id_to_name.get(str(t.subject_id))
                if name:
                    (study_wd if t.actual_start.weekday() < 5 else study_we).setdefault(name, []).append(dur)
            elif t.task_type == "homework":
                hw_durs.append(dur)
            elif t.task_type == "revision":
                rev_durs.append(dur)

        for name, durs in study_wd.items():
            avg = sum(durs) / len(durs)
            bucket = dict(config.get("weekday_subject_minutes", {}))
            old = int(bucket.get(name, 45))
            new = smooth_dur(old, avg)
            bucket[name] = new
            config["weekday_subject_minutes"] = bucket
            if new != old:
                timing_adjustments.append({"subject": name, "period": "weekday", "old": old, "new": new, "samples": len(durs)})

        for name, durs in study_we.items():
            avg = sum(durs) / len(durs)
            bucket = dict(config.get("subject_minutes", {}))
            old = int(bucket.get(name, 60))
            new = smooth_dur(old, avg)
            bucket[name] = new
            config["subject_minutes"] = bucket
            if new != old:
                timing_adjustments.append({"subject": name, "period": "weekend", "old": old, "new": new, "samples": len(durs)})

        if hw_durs:
            avg = sum(hw_durs) / len(hw_durs)
            old = int(config.get("homework_minutes", 60))
            new = smooth_dur(old, avg)
            config["homework_minutes"] = new
            if new != old:
                timing_adjustments.append({"type": "homework", "old": old, "new": new, "samples": len(hw_durs)})

        if rev_durs:
            avg = sum(rev_durs) / len(rev_durs)
            old = int(config.get("revision_minutes", 45))
            new = smooth_dur(old, avg)
            config["revision_minutes"] = new
            if new != old:
                timing_adjustments.append({"type": "revision", "old": old, "new": new, "samples": len(rev_durs)})

        if timing_adjustments:
            from sqlalchemy.orm.attributes import flag_modified
            user.config_json = config
            flag_modified(user, "config_json")
            await db.commit()

    # ── Read (possibly updated) generation parameters ────────────────────
    school_start_str = config.get("school", {}).get("start", "09:00")
    school_end_str = config.get("school", {}).get("end", "15:00")
    homework_min = int(config.get("homework_minutes", 60))
    revision_min = int(config.get("revision_minutes", 45))
    subj_minutes_cfg: dict = config.get("subject_minutes", {})          # weekend
    weekday_subj_min: dict = config.get("weekday_subject_minutes", {})  # weekday self-study

    n = len(subjects)

    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end_dt = datetime.combine(week_start + timedelta(days=7), datetime.min.time())
    week_start_dt = datetime.combine(week_start, datetime.min.time())

    # Load already-completed tasks for this week so we can skip re-generating them
    completed_q = await db.execute(
        select(Task).where(
            and_(
                Task.user_id == user.id,
                Task.planned_start >= week_start_dt,
                Task.planned_start < week_end_dt,
                Task.status == "completed",
            )
        )
    )
    completed_tasks = completed_q.scalars().all()

    # Build a set of (day_date_str, task_type, subject_id) for completed slots
    completed_slots: set[tuple] = set()
    for ct in completed_tasks:
        if ct.planned_start:
            day_str = ct.planned_start.strftime("%Y-%m-%d")
            completed_slots.add((day_str, ct.task_type, str(ct.subject_id) if ct.subject_id else None))

    # Delete only non-completed tasks for this week
    await db.execute(
        delete(Task).where(
            and_(
                Task.user_id == user.id,
                Task.planned_start >= week_start_dt,
                Task.planned_start < week_end_dt,
                Task.status.notin_(["completed"]),
            )
        ).execution_options(synchronize_session=False)
    )
    await db.flush()

    def parse_hm(t: str):
        h, m = map(int, t.split(":"))
        return h, m

    def dt(d: date, h: int, m: int):
        return datetime(d.year, d.month, d.day, h, m)

    sleep_start_str = config.get("sleep", {}).get("start", "22:00")
    sleep_sh, sleep_sm = parse_hm(sleep_start_str)

    def sleep_cutoff(d: date) -> datetime:
        return dt(d, sleep_sh, sleep_sm) - timedelta(minutes=15)

    def is_completed(d: date, task_type: str, subject_id) -> bool:
        """Return True if this slot was already completed — don't regenerate it."""
        day_str = d.strftime("%Y-%m-%d")
        sid = str(subject_id) if subject_id else None
        return (day_str, task_type, sid) in completed_slots

    def maybe_add(task_list: list, new_task: Task, cutoff: datetime) -> bool:
        if is_completed(new_task.planned_start.date(), new_task.task_type, new_task.subject_id):
            return False  # already done — keep completed version, don't add a new pending one
        if new_task.planned_start >= cutoff:
            return False
        if new_task.planned_end > cutoff:
            duration = int((cutoff - new_task.planned_start).total_seconds() / 60)
            if duration < 10:
                return False
            new_task.planned_end = cutoff
            new_task.planned_duration_min = duration
        task_list.append(new_task)
        return True

    tasks: list[Task] = []
    school_eh, school_em = parse_hm(school_end_str)
    school_sh, school_sm = parse_hm(school_start_str)

    day_pairs = [
        (subjects[i % n], subjects[(i + 1) % n]) for i in range(0, 7 * 2, 2)
    ]

    for day_idx in range(7):
        d = week_start + timedelta(days=day_idx)
        is_weekend = day_idx >= 5
        sub_a, sub_b = day_pairs[day_idx]
        cutoff = sleep_cutoff(d)

        if not is_weekend:
            cursor = dt(d, school_eh, school_em)

            hw_end = cursor + timedelta(minutes=homework_min)
            maybe_add(tasks, Task(
                user_id=user.id, subject_id=None,
                title="Homework", task_type="homework",
                planned_start=cursor, planned_end=hw_end,
                planned_duration_min=homework_min, status="pending", priority=3,
                tags=["ai-generated"],
            ), cutoff)
            cursor = hw_end + timedelta(minutes=10)

            sa_min = int(weekday_subj_min.get(sub_a.name, 45))
            sa_end = cursor + timedelta(minutes=sa_min)
            if maybe_add(tasks, Task(
                user_id=user.id, subject_id=sub_a.id,
                title=f"Study – {sub_a.name}", task_type="study",
                planned_start=cursor, planned_end=sa_end,
                planned_duration_min=sa_min, status="pending", priority=3,
                tags=["ai-generated"],
            ), cutoff):
                cursor = sa_end + timedelta(minutes=10)

            sb_min = int(weekday_subj_min.get(sub_b.name, 45))
            sb_end = cursor + timedelta(minutes=sb_min)
            if maybe_add(tasks, Task(
                user_id=user.id, subject_id=sub_b.id,
                title=f"Study – {sub_b.name}", task_type="study",
                planned_start=cursor, planned_end=sb_end,
                planned_duration_min=sb_min, status="pending", priority=3,
                tags=["ai-generated"],
            ), cutoff):
                cursor = sb_end + timedelta(minutes=15)

            rev_end = cursor + timedelta(minutes=revision_min)
            maybe_add(tasks, Task(
                user_id=user.id, subject_id=sub_a.id,
                title=f"Revision – {sub_a.name} & {sub_b.name}", task_type="revision",
                planned_start=cursor, planned_end=rev_end,
                planned_duration_min=revision_min, status="pending", priority=2,
                tags=["ai-generated"],
            ), cutoff)

        else:
            cursor = dt(d, 8, 0)
            for i, subj in enumerate(subjects):
                dur = int(subj_minutes_cfg.get(subj.name, 60))
                s_end = cursor + timedelta(minutes=dur)
                if maybe_add(tasks, Task(
                    user_id=user.id, subject_id=subj.id,
                    title=f"Study – {subj.name}", task_type="study",
                    planned_start=cursor, planned_end=s_end,
                    planned_duration_min=dur, status="pending", priority=3,
                    tags=["ai-generated"],
                ), cutoff):
                    cursor = s_end + timedelta(minutes=15)
                    if i == 1:
                        cursor += timedelta(minutes=60)

            rev_start = dt(d, 18, 0)
            maybe_add(tasks, Task(
                user_id=user.id, subject_id=sub_a.id,
                title=f"Revision – {sub_a.name} & {sub_b.name}", task_type="revision",
                planned_start=rev_start,
                planned_end=rev_start + timedelta(minutes=revision_min),
                planned_duration_min=revision_min, status="pending", priority=2,
                tags=["ai-generated"],
            ), cutoff)

    for t in tasks:
        db.add(t)
    await db.commit()
    return {
        "message": f"Generated {len(tasks)} tasks for the week",
        "count": len(tasks),
        "timing_adjustments": timing_adjustments,
    }


@router.post("/seed-last-week")
async def seed_last_week(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Seed last week with completed tasks for testing AI timing adaptation.
    Chemistry: actual ~65% of planned (under). Physics: actual ~145% of planned (over)."""
    from app.models.task import Task
    from app.models.subject import Subject

    config = dict(user.config_json or {})
    subjects_q = await db.execute(
        select(Subject).where(Subject.user_id == user.id, Subject.is_active == True)  # noqa: E712
    )
    subjects = subjects_q.scalars().all()
    if not subjects:
        raise HTTPException(400, "No subjects found. Generate this week first to auto-seed subjects.")

    subj_map = {s.name: s for s in subjects}

    today = date.today()
    this_monday = today - timedelta(days=today.weekday())
    last_monday = this_monday - timedelta(days=7)
    lw_start_dt = datetime.combine(last_monday, datetime.min.time())
    lw_end_dt = datetime.combine(this_monday, datetime.min.time())

    # Delete any existing last-week tasks (non-completed)
    await db.execute(
        delete(Task).where(
            and_(
                Task.user_id == user.id,
                Task.planned_start >= lw_start_dt,
                Task.planned_start < lw_end_dt,
            )
        ).execution_options(synchronize_session=False)
    )
    await db.flush()

    def parse_hm(t: str):
        h, m = map(int, t.split(":"))
        return h, m

    def dt(d: date, h: int, m: int) -> datetime:
        return datetime(d.year, d.month, d.day, h, m)

    school_end_str = config.get("school", {}).get("end", "15:00")
    school_eh, school_em = parse_hm(school_end_str)
    homework_min = int(config.get("homework_minutes", 60))
    revision_min = int(config.get("revision_minutes", 45))
    subj_minutes_cfg: dict = config.get("subject_minutes", {})
    weekday_subj_min: dict = config.get("weekday_subject_minutes", {})

    n = len(subjects)
    day_pairs = [(subjects[i % n], subjects[(i + 1) % n]) for i in range(0, 7 * 2, 2)]

    def actual_dur(planned_min: int, subject_name: str | None) -> int:
        """Return actual duration: short for Chemistry, long for Physics, normal otherwise."""
        name = (subject_name or "").lower()
        if "chemistry" in name:
            return max(10, round(planned_min * 0.55))   # 55% = well under
        if "physics" in name:
            return round(planned_min * 1.50)             # 150% = well over
        return round(planned_min * 0.95)                 # ~normal

    tasks_created = []

    for day_idx in range(7):
        d = last_monday + timedelta(days=day_idx)
        is_weekend = day_idx >= 5
        sub_a, sub_b = day_pairs[day_idx]

        if not is_weekend:
            cursor = dt(d, school_eh, school_em)

            # Homework
            hw_dur = actual_dur(homework_min, None)
            hw_end = cursor + timedelta(minutes=homework_min)
            tasks_created.append(Task(
                user_id=user.id, subject_id=None,
                title="Homework", task_type="homework",
                planned_start=cursor, planned_end=hw_end,
                planned_duration_min=homework_min,
                actual_start=cursor, actual_end=cursor + timedelta(minutes=hw_dur),
                status="completed", priority=3, tags=["ai-generated"],
            ))
            cursor = hw_end + timedelta(minutes=10)

            # Self-study A
            sa_min = int(weekday_subj_min.get(sub_a.name, 45))
            sa_end = cursor + timedelta(minutes=sa_min)
            sa_actual = actual_dur(sa_min, sub_a.name)
            tasks_created.append(Task(
                user_id=user.id, subject_id=sub_a.id,
                title=f"Study – {sub_a.name}", task_type="study",
                planned_start=cursor, planned_end=sa_end,
                planned_duration_min=sa_min,
                actual_start=cursor, actual_end=cursor + timedelta(minutes=sa_actual),
                status="completed", priority=3, tags=["ai-generated"],
            ))
            cursor = sa_end + timedelta(minutes=10)

            # Self-study B
            sb_min = int(weekday_subj_min.get(sub_b.name, 45))
            sb_end = cursor + timedelta(minutes=sb_min)
            sb_actual = actual_dur(sb_min, sub_b.name)
            tasks_created.append(Task(
                user_id=user.id, subject_id=sub_b.id,
                title=f"Study – {sub_b.name}", task_type="study",
                planned_start=cursor, planned_end=sb_end,
                planned_duration_min=sb_min,
                actual_start=cursor, actual_end=cursor + timedelta(minutes=sb_actual),
                status="completed", priority=3, tags=["ai-generated"],
            ))
            cursor = sb_end + timedelta(minutes=15)

            # Revision
            rev_end = cursor + timedelta(minutes=revision_min)
            rev_actual = actual_dur(revision_min, sub_a.name)
            tasks_created.append(Task(
                user_id=user.id, subject_id=sub_a.id,
                title=f"Revision – {sub_a.name} & {sub_b.name}", task_type="revision",
                planned_start=cursor, planned_end=rev_end,
                planned_duration_min=revision_min,
                actual_start=cursor, actual_end=cursor + timedelta(minutes=rev_actual),
                status="completed", priority=2, tags=["ai-generated"],
            ))
        else:
            cursor = dt(d, 8, 0)
            for i, subj in enumerate(subjects):
                dur = int(subj_minutes_cfg.get(subj.name, 60))
                s_end = cursor + timedelta(minutes=dur)
                s_actual = actual_dur(dur, subj.name)
                tasks_created.append(Task(
                    user_id=user.id, subject_id=subj.id,
                    title=f"Study – {subj.name}", task_type="study",
                    planned_start=cursor, planned_end=s_end,
                    planned_duration_min=dur,
                    actual_start=cursor, actual_end=cursor + timedelta(minutes=s_actual),
                    status="completed", priority=3, tags=["ai-generated"],
                ))
                cursor = s_end + timedelta(minutes=15)
                if i == 1:
                    cursor += timedelta(minutes=60)

            rev_start = dt(d, 18, 0)
            rev_actual = actual_dur(revision_min, sub_a.name)
            tasks_created.append(Task(
                user_id=user.id, subject_id=sub_a.id,
                title=f"Revision – {sub_a.name} & {sub_b.name}", task_type="revision",
                planned_start=rev_start, planned_end=rev_start + timedelta(minutes=revision_min),
                planned_duration_min=revision_min,
                actual_start=rev_start, actual_end=rev_start + timedelta(minutes=rev_actual),
                status="completed", priority=2, tags=["ai-generated"],
            ))

    for t in tasks_created:
        db.add(t)
    await db.commit()

    chem_tasks = [t for t in tasks_created if t.subject_id and subj_map.get("Chemistry") and t.subject_id == subj_map["Chemistry"].id]
    phys_tasks = [t for t in tasks_created if t.subject_id and subj_map.get("Physics") and t.subject_id == subj_map["Physics"].id]

    return {
        "message": f"Seeded {len(tasks_created)} completed tasks for last week ({last_monday} – {last_monday + timedelta(days=6)})",
        "count": len(tasks_created),
        "chemistry_tasks": len(chem_tasks),
        "physics_tasks": len(phys_tasks),
        "note": "Chemistry actual ~55% of planned, Physics actual ~150% of planned. Now generate this week to see AI adapt.",
    }
