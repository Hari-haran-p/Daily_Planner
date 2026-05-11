"""
Single-call recommendation engine.
Analyses the week's task data and returns structured recommendations.
Falls back to rule-based analysis if the LLM is unavailable.
"""
import json
import uuid
from datetime import date, datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.models.task import Task
from app.models.subject import Subject
from app.models.recommendation import RecommendationLog
from app.models.user import User


# ── data collection ────────────────────────────────────────────────────────

async def collect_week_context(user: User, db: AsyncSession) -> dict:
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_start_dt = datetime.combine(week_start, datetime.min.time())
    week_end_dt   = datetime.combine(week_start + timedelta(days=7), datetime.min.time())

    tasks_q = await db.execute(
        select(Task).where(
            and_(
                Task.user_id == user.id,
                Task.planned_start >= week_start_dt,
                Task.planned_start < week_end_dt,
            )
        )
    )
    tasks = tasks_q.scalars().all()

    subjects_q = await db.execute(
        select(Subject).where(Subject.user_id == user.id, Subject.is_active == True)  # noqa: E712
    )
    subjects = subjects_q.scalars().all()
    subj_map = {str(s.id): s.name for s in subjects}

    task_rows = []
    for t in tasks:
        actual_min = None
        if t.actual_start and t.actual_end:
            actual_min = max(1, int((t.actual_end - t.actual_start).total_seconds() / 60))
        task_rows.append({
            "title": t.title,
            "task_type": t.task_type,
            "subject": subj_map.get(str(t.subject_id)) if t.subject_id else None,
            "status": t.status,
            "planned_min": t.planned_duration_min,
            "actual_min": actual_min,
            "day": t.planned_start.strftime("%A") if t.planned_start else None,
        })

    # Per-subject stats
    by_subject: dict[str, dict] = {}
    for row in task_rows:
        subj = row["subject"] or "General"
        if subj not in by_subject:
            by_subject[subj] = {"total": 0, "completed": 0, "skipped": 0,
                                 "planned_min": 0, "actual_min": 0}
        s = by_subject[subj]
        s["total"] += 1
        if row["status"] == "completed":
            s["completed"] += 1
            if row["actual_min"]:
                s["actual_min"] += row["actual_min"]
        elif row["status"] == "skipped":
            s["skipped"] += 1
        if row["planned_min"]:
            s["planned_min"] += row["planned_min"]

    total = len(task_rows)
    completed_count = sum(1 for t in task_rows if t["status"] == "completed")
    skipped_count   = sum(1 for t in task_rows if t["status"] == "skipped")
    pending_count   = sum(1 for t in task_rows if t["status"] == "pending")

    return {
        "week_start": week_start.isoformat(),
        "total_tasks": total,
        "completed": completed_count,
        "skipped": skipped_count,
        "pending": pending_count,
        "completion_rate_pct": round(completed_count / max(1, total) * 100, 1),
        "by_subject": by_subject,
        "tasks": task_rows,
        "subjects": [{"name": s.name, "target_hours_week": s.target_hours_week,
                       "priority": s.priority_level} for s in subjects],
        "config": user.config_json or {},
    }


# ── LLM analysis ────────────────────────────────────────────────────────────

ANALYSIS_PROMPT = """You are an AI study coach for a 12th standard student studying Physics, Maths, Chemistry, and Computer Science.

Analyse this week's study data and generate 3-6 specific, actionable recommendations to help the student improve next week.

Focus on:
- Subjects with low completion rates (needs more attention or schedule adjustment)
- Tasks frequently skipped (may need rescheduling or shorter sessions)
- Sessions that ran significantly over/under planned time (config should be adjusted)
- Overall workload balance
- Any pattern worth noting (e.g. always skipping evening revision)

Return ONLY valid JSON:
{
  "recommendations": [
    {
      "type": "time_adjustment|skip_pattern|subject_focus|schedule_change|general",
      "title": "Short actionable title (max 10 words)",
      "reason": "Specific reason with numbers from the data",
      "expected_impact": "What will improve and how",
      "confidence_score": 0.0-1.0,
      "supporting_data": { /* key stats that back this up */ }
    }
  ],
  "summary": "2-sentence overall assessment of the week"
}
"""


async def llm_analyze(context: dict) -> list[dict]:
    from app.agents.base import get_llm, parse_json_response
    llm = get_llm(temperature=0.2)
    messages = [
        {"role": "system", "content": ANALYSIS_PROMPT},
        {"role": "user", "content": f"Week data:\n{json.dumps(context, indent=2)}"},
    ]
    response = await llm.ainvoke(messages)
    result = parse_json_response(response.content)
    return result.get("recommendations", [])


# ── rule-based fallback ─────────────────────────────────────────────────────

def rule_based_analyze(context: dict) -> list[dict]:
    recs = []
    total = context["total_tasks"]
    completed = context["completed"]
    skipped = context["skipped"]

    if total == 0:
        recs.append({
            "type": "general",
            "title": "Generate a weekly plan first",
            "reason": "No tasks found for this week. Use 'Generate Week' in the Weekly Schedule tab to create a plan.",
            "expected_impact": "Once you have a plan and complete tasks, analysis becomes meaningful.",
            "confidence_score": 1.0,
            "supporting_data": {},
        })
        return recs

    # Week not yet started (all pending, none skipped)
    if completed == 0 and skipped == 0:
        recs.append({
            "type": "general",
            "title": "Week plan ready — start completing tasks",
            "reason": f"You have {total} tasks planned for this week but none have been completed or skipped yet. "
                      "Analysis improves significantly once you log completions with actual times.",
            "expected_impact": "Completing tasks with timing helps AI tune your schedule automatically.",
            "confidence_score": 0.95,
            "supporting_data": {"total_planned": total},
        })
        recs.append({
            "type": "general",
            "title": "Tip: log actual times when completing tasks",
            "reason": "When you mark a task complete on the Weekly Schedule page, enter your actual start and end time. "
                      "AI uses this to personalise session durations for next week.",
            "expected_impact": "Personalised timings reduce overruns and improve schedule accuracy week-on-week.",
            "confidence_score": 1.0,
            "supporting_data": {},
        })
        return recs

    rate = context["completion_rate_pct"]

    # Overall completion rate
    if completed > 0 and rate < 50:
        recs.append({
            "type": "schedule_change",
            "title": "Completion rate below 50% — consider lighter schedule",
            "reason": f"Only {rate}% of tasks completed ({completed}/{total}). "
                      f"{skipped} tasks were skipped.",
            "expected_impact": "Fewer, well-completed tasks achieve more than many skipped ones.",
            "confidence_score": 0.9,
            "supporting_data": {"completion_rate": rate, "skipped": skipped},
        })
    elif completed > 0 and rate < 75:
        recs.append({
            "type": "general",
            "title": "Good progress — push completion above 75%",
            "reason": f"Completed {rate}% of tasks this week. {skipped} tasks were skipped.",
            "expected_impact": "Reaching 75%+ completion rate significantly improves weekly learning outcomes.",
            "confidence_score": 0.8,
            "supporting_data": {"completion_rate": rate},
        })

    # Per-subject analysis
    for subj, stats in context["by_subject"].items():
        if stats["total"] == 0:
            continue
        subj_rate = stats["completed"] / stats["total"] * 100

        if stats["skipped"] >= 2:
            recs.append({
                "type": "skip_pattern",
                "title": f"Frequent {subj} skips — reschedule or shorten",
                "reason": f"{subj}: {stats['skipped']} of {stats['total']} tasks skipped ({round(stats['skipped']/stats['total']*100)}%).",
                "expected_impact": "Shorter sessions or earlier time slots reduce skip rates.",
                "confidence_score": 0.85,
                "supporting_data": {"subject": subj, "skipped": stats["skipped"], "total": stats["total"]},
            })

        if stats["completed"] > 0 and stats["planned_min"] > 0 and stats["actual_min"] > 0:
            ratio = stats["actual_min"] / stats["planned_min"]
            if ratio > 1.20:
                recs.append({
                    "type": "time_adjustment",
                    "title": f"Increase {subj} session duration in config",
                    "reason": f"{subj} tasks took {round(ratio*100-100)}% longer than planned "
                              f"({stats['actual_min']} min actual vs {stats['planned_min']} min planned).",
                    "expected_impact": "Accurate time allocation reduces schedule overruns.",
                    "confidence_score": 0.8,
                    "supporting_data": {"subject": subj, "planned_min": stats["planned_min"],
                                        "actual_min": stats["actual_min"], "ratio": round(ratio, 2)},
                })
            elif ratio < 0.75:
                recs.append({
                    "type": "time_adjustment",
                    "title": f"Reduce {subj} planned duration — you're finishing faster",
                    "reason": f"{subj} tasks completed in {round(ratio*100)}% of planned time "
                              f"({stats['actual_min']} min vs {stats['planned_min']} planned).",
                    "expected_impact": "Freed time can go to subjects that need more focus.",
                    "confidence_score": 0.75,
                    "supporting_data": {"subject": subj, "planned_min": stats["planned_min"],
                                        "actual_min": stats["actual_min"]},
                })

    # Revision skips
    rev_tasks = [t for t in context["tasks"] if t["task_type"] == "revision"]
    rev_skipped = sum(1 for t in rev_tasks if t["status"] == "skipped")
    if rev_tasks and rev_skipped / len(rev_tasks) > 0.5:
        recs.append({
            "type": "subject_focus",
            "title": "Revision sessions skipped too often",
            "reason": f"{rev_skipped}/{len(rev_tasks)} revision sessions were skipped. "
                      "Regular revision is critical for 12th board retention.",
            "expected_impact": "Completing revision improves retention and exam scores.",
            "confidence_score": 0.9,
            "supporting_data": {"revision_total": len(rev_tasks), "skipped": rev_skipped},
        })

    if not recs:
        recs.append({
            "type": "general",
            "title": "Excellent week — keep it up!",
            "reason": f"Completed {rate}% of planned tasks. No major issues detected.",
            "expected_impact": "Maintain this consistency for strong exam preparation.",
            "confidence_score": 0.95,
            "supporting_data": {"completion_rate": rate},
        })

    return recs


# ── main entry point ────────────────────────────────────────────────────────

async def run_analysis(user: User, db: AsyncSession) -> int:
    """Analyse the week, save recommendations, return count saved."""
    context = await collect_week_context(user, db)

    try:
        recs = await llm_analyze(context)
        if not recs:
            recs = rule_based_analyze(context)
        source = "ai"
    except Exception:
        recs = rule_based_analyze(context)
        source = "rule_based"

    saved = 0
    for rec in recs:
        log = RecommendationLog(
            user_id=user.id,
            agent_type="weekly_analysis",
            recommendation_type=rec.get("type", "general"),
            title=rec.get("title", ""),
            reason=rec.get("reason", ""),
            expected_impact=rec.get("expected_impact", ""),
            confidence_score=float(rec.get("confidence_score", 0.7)),
            supporting_data=rec.get("supporting_data", {}),
            payload={"source": source, "week_start": context["week_start"]},
            status="pending",
        )
        db.add(log)
        saved += 1

    if saved:
        await db.commit()

    return saved
