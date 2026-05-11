import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from app.database import get_db
from app.models.syllabus import SyllabusData
from app.models.user import User
from app.core.dependencies import get_current_user
from app.services import pdf_service

router = APIRouter(prefix="/api/v1/syllabus", tags=["syllabus"])


class SyllabusOut(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID
    source_type: str
    original_filename: str | None
    parsed_structure: dict | None
    faiss_indexed: bool

    class Config:
        from_attributes = True


@router.get("", response_model=list[SyllabusOut])
async def list_syllabus(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SyllabusData).where(SyllabusData.user_id == user.id))
    return result.scalars().all()


@router.post("/upload", response_model=SyllabusOut, status_code=201)
async def upload_syllabus(
    background_tasks: BackgroundTasks,
    subject_id: uuid.UUID = Form(...),
    file: UploadFile = File(None),
    text_content: str | None = Form(None),
    title: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if file and file.filename:
        content = await file.read()
        file_path = await pdf_service.save_upload(content, file.filename)
        raw_text = pdf_service.extract_text_from_pdf(file_path)
        source_type = "pdf_upload"
        original_filename = file.filename
    elif text_content:
        file_path = None
        raw_text = text_content
        source_type = "text_input"
        original_filename = title
    else:
        raise HTTPException(400, "Either a file or text_content must be provided")

    syllabus = SyllabusData(
        user_id=user.id,
        subject_id=subject_id,
        source_type=source_type,
        original_filename=original_filename,
        file_path=file_path,
        raw_text=raw_text,
    )
    db.add(syllabus)
    await db.commit()
    await db.refresh(syllabus)

    async def parse_and_index(syllabus_id: uuid.UUID, text: str, subject_name: str):
        from app.agents.curriculum_agent import parse_syllabus_text
        from app.database import AsyncSessionLocal
        parsed = await parse_syllabus_text(text, subject_name)
        async with AsyncSessionLocal() as inner_db:
            result = await inner_db.execute(select(SyllabusData).where(SyllabusData.id == syllabus_id))
            syl = result.scalar_one_or_none()
            if syl:
                syl.parsed_structure = parsed
                await inner_db.commit()

    background_tasks.add_task(parse_and_index, syllabus.id, raw_text, "")
    return syllabus


@router.get("/{syllabus_id}", response_model=SyllabusOut)
async def get_syllabus(syllabus_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SyllabusData).where(SyllabusData.id == syllabus_id, SyllabusData.user_id == user.id))
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(404, "Syllabus not found")
    return s


@router.delete("/{syllabus_id}", status_code=204)
async def delete_syllabus(syllabus_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SyllabusData).where(SyllabusData.id == syllabus_id, SyllabusData.user_id == user.id))
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(404, "Syllabus not found")
    await db.delete(s)
    await db.commit()
