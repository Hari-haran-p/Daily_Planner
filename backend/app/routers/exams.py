import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from pydantic import BaseModel
from app.database import get_db
from app.models.exam import ExamResult
from app.models.user import User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/exams", tags=["exams"])


class GenerateExamRequest(BaseModel):
    subject_id: uuid.UUID
    difficulty: int = 3
    num_questions: int = 10
    topic_ids: list[str] = []


class SubmitExamRequest(BaseModel):
    answers: list[dict]  # [{"question_id": 1, "answer": "A"}]


class ExamOut(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID
    exam_type: str
    trigger_type: str
    triggered_by_task_id: uuid.UUID | None = None
    title: str
    total_marks: int
    scored_marks: float | None
    percentage: float | None
    weak_topics: list[str]
    strong_topics: list[str]
    difficulty_level: int
    taken_at: datetime | None
    created_at: datetime
    question_data: list[dict] | None = None

    class Config:
        from_attributes = True


@router.get("", response_model=list[ExamOut])
async def list_exams(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(ExamResult).where(ExamResult.user_id == user.id).order_by(ExamResult.created_at.desc()).limit(50)
    )
    return result.scalars().all()


PASS_THRESHOLD = 70.0  # percentage to consider a subject "passed"


@router.post("/generate")
async def generate_exam(
    body: GenerateExamRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.agents.exam_generator import generate_exam as gen_exam
    from app.models.subject import Subject

    subj_q = await db.execute(select(Subject).where(Subject.id == body.subject_id, Subject.user_id == user.id))
    subj = subj_q.scalar_one_or_none()
    if not subj:
        raise HTTPException(404, "Subject not found")

    # Block if there's already a pending (not yet taken) exam for this subject
    pending_q = await db.execute(
        select(ExamResult).where(
            and_(
                ExamResult.user_id == user.id,
                ExamResult.subject_id == body.subject_id,
                ExamResult.taken_at.is_(None),
                ExamResult.question_data.isnot(None),
            )
        )
    )
    pending_exam = pending_q.scalar_one_or_none()
    if pending_exam:
        raise HTTPException(409, f"A pending exam already exists for {subj.name}. Complete it before generating a new one.")

    # Block if the most recent completed exam was passed
    last_exam_q = await db.execute(
        select(ExamResult).where(
            and_(
                ExamResult.user_id == user.id,
                ExamResult.subject_id == body.subject_id,
                ExamResult.taken_at.isnot(None),
            )
        ).order_by(ExamResult.taken_at.desc()).limit(1)
    )
    last_exam = last_exam_q.scalar_one_or_none()
    if last_exam and last_exam.percentage is not None and last_exam.percentage >= PASS_THRESHOLD:
        raise HTTPException(409, f"You passed {subj.name} with {last_exam.percentage:.0f}%. No further exam needed until you study more material.")

    async def do_generate():
        # Build weak_topics from last failed exam if available
        weak: list[str] = []
        if last_exam and last_exam.weak_topics:
            weak = last_exam.weak_topics

        exam_data = await gen_exam(
            subject_name=subj.name,
            topics=body.topic_ids,
            weak_topics=weak,
            difficulty=body.difficulty,
            num_questions=body.num_questions,
        )
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as inner_db:
            exam = ExamResult(
                user_id=user.id,
                subject_id=body.subject_id,
                exam_type="ai_generated",
                title=exam_data.get("title", f"{subj.name} Practice Exam"),
                total_marks=sum(q.get("marks", 1) for q in exam_data.get("questions", [])) or 10,
                difficulty_level=body.difficulty,
                question_data=exam_data.get("questions", []),
            )
            inner_db.add(exam)
            await inner_db.commit()

    background_tasks.add_task(do_generate)
    return {"message": "Exam generation started", "subject": subj.name}


@router.post("/{exam_id}/submit", response_model=ExamOut)
async def submit_exam(exam_id: uuid.UUID, body: SubmitExamRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ExamResult).where(ExamResult.id == exam_id, ExamResult.user_id == user.id))
    exam = result.scalar_one_or_none()
    if not exam:
        raise HTTPException(404, "Exam not found")

    questions = exam.question_data or []
    answer_map = {str(a["question_id"]): a["answer"] for a in body.answers}

    scored = 0.0
    weak = []
    strong = []
    for q in questions:
        qid = str(q.get("id"))
        is_correct = answer_map.get(qid, "") == q.get("correct_answer", "")
        if is_correct:
            scored += q.get("marks", 1)
            if q.get("topic") and q["topic"] not in strong:
                strong.append(q["topic"])
        else:
            if q.get("topic") and q["topic"] not in weak:
                weak.append(q["topic"])

    exam.scored_marks = scored
    exam.percentage = round((scored / max(1, exam.total_marks)) * 100, 2)
    exam.weak_topics = weak
    exam.strong_topics = strong
    exam.taken_at = datetime.utcnow()
    await db.commit()
    await db.refresh(exam)
    return exam


@router.get("/{exam_id}/result", response_model=ExamOut)
async def get_exam_result(exam_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ExamResult).where(ExamResult.id == exam_id, ExamResult.user_id == user.id))
    exam = result.scalar_one_or_none()
    if not exam:
        raise HTTPException(404, "Exam not found")
    return exam


@router.get("/pending/count")
async def get_pending_exam_count(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(func.count()).select_from(ExamResult).where(
            and_(
                ExamResult.user_id == user.id,
                ExamResult.taken_at.is_(None),
                ExamResult.question_data.isnot(None),
            )
        )
    )
    return {"count": result.scalar() or 0}
