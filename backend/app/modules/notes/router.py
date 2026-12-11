"""Teacher uploads of class notes, and student downloads of those notes."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.identity import Teacher
from app.db.models.notes import ClassNote
from app.db.models.teachers import TeacherAssignment
from app.modules.access.service import require_feature
from app.modules.family_portal.scope import family_placements, family_student_ids

router = APIRouter()

NOTES_ROOT = Path(__file__).resolve().parents[3] / "uploads" / "notes"
MAX_BYTES = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".txt", ".png", ".jpg", ".jpeg"}


def _extension(filename: str) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload a PDF, Word, PowerPoint, text, or image file",
        )
    return suffix


def _safe_download_name(name: str) -> str:
    cleaned = Path(name).name.replace("\r", "").replace("\n", "").strip()
    return cleaned or "note"


async def _teacher_for_user(db: AsyncSession, school_id: int, user_id: int) -> Teacher:
    teacher = await db.scalar(
        select(Teacher).where(Teacher.school_id == school_id, Teacher.user_id == user_id)
    )
    if teacher is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile required")
    return teacher


async def _note_rows(db: AsyncSession, notes: list[ClassNote]) -> list[dict[str, Any]]:
    if not notes:
        return []
    class_ids = {item.class_id for item in notes}
    stream_ids = {item.stream_id for item in notes}
    subject_ids = {item.subject_id for item in notes}
    classes = {
        item.id: item.name
        for item in (await db.scalars(select(Class).where(Class.id.in_(class_ids)))).all()
    }
    streams = {
        item.id: item.name
        for item in (await db.scalars(select(Stream).where(Stream.id.in_(stream_ids)))).all()
    }
    subjects = {
        item.id: item.name
        for item in (await db.scalars(select(Subject).where(Subject.id.in_(subject_ids)))).all()
    }
    return [
        {
            "id": item.id,
            "title": item.title,
            "filename": item.original_filename,
            "size_bytes": item.size_bytes,
            "academic_year": item.academic_year,
            "class_id": item.class_id,
            "class_name": classes.get(item.class_id) or f"Class {item.class_id}",
            "stream_id": item.stream_id,
            "stream_name": streams.get(item.stream_id) or "",
            "subject_id": item.subject_id,
            "subject_name": subjects.get(item.subject_id) or f"Subject {item.subject_id}",
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in notes
    ]


async def _visible_notes(
    db: AsyncSession,
    school_id: int,
    current_user: dict[str, Any],
) -> list[ClassNote]:
    role = current_user.get("role")
    if role == "TEACHER":
        teacher = await _teacher_for_user(db, school_id, int(current_user["user_id"]))
        rows = await db.scalars(
            select(ClassNote)
            .where(ClassNote.school_id == school_id, ClassNote.teacher_id == teacher.id)
            .order_by(ClassNote.created_at.desc())
        )
        return list(rows.all())
    if role != "STUDENT":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Class notes are for teachers and students")
    student_ids = await family_student_ids(db, school_id, current_user)
    placements = await family_placements(db, school_id, student_ids or [])
    if not placements:
        return []
    placement_filter = or_(
        *[
            and_(
                ClassNote.class_id == class_id,
                ClassNote.stream_id == stream_id,
                ClassNote.academic_year == year,
            )
            for class_id, stream_id, year in placements
        ]
    )
    rows = await db.scalars(
        select(ClassNote)
        .where(ClassNote.school_id == school_id, placement_filter)
        .order_by(ClassNote.created_at.desc())
    )
    notes = list(rows.all())
    from app.modules.timetable.visibility import registered_subject_ids
    allowed = await registered_subject_ids(db, school_id, student_ids[0]) if student_ids else None
    if allowed is not None:
        notes = [note for note in notes if note.subject_id in allowed]
    return notes


@router.get("", tags=["Class notes"])
async def list_notes(
    current_user: dict[str, Any] = Depends(get_current_user),
    access: dict[str, Any] = Depends(require_feature("teacher_notes")),
    db: AsyncSession = Depends(get_db),
):
    school_id = access.get("school_id")
    if school_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="School scope required")
    notes = await _visible_notes(db, int(school_id), current_user)
    return {"notes": await _note_rows(db, notes)}


@router.post("", status_code=status.HTTP_201_CREATED, tags=["Class notes"])
async def upload_note(
    title: str = Form(...),
    class_id: int = Form(...),
    stream_id: int = Form(...),
    subject_id: int = Form(...),
    academic_year: str = Form(...),
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    access: dict[str, Any] = Depends(require_feature("teacher_notes")),
    db: AsyncSession = Depends(get_db),
):
    if current_user.get("role") != "TEACHER":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only teachers can upload class notes")
    school_id = access.get("school_id")
    if school_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="School scope required")
    school_id = int(school_id)
    cleaned_title = title.strip()
    year = academic_year.strip()
    if not cleaned_title or not year:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Title and academic year are required")
    if len(cleaned_title) > 200:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Title is too long")

    teacher = await _teacher_for_user(db, school_id, int(current_user["user_id"]))
    assignment = await db.scalar(
        select(TeacherAssignment).where(
            TeacherAssignment.school_id == school_id,
            TeacherAssignment.teacher_id == teacher.id,
            TeacherAssignment.class_id == class_id,
            TeacherAssignment.stream_id == stream_id,
            TeacherAssignment.subject_id == subject_id,
            TeacherAssignment.academic_year == year,
        )
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Notes can only be uploaded for a class you teach",
        )

    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The file is empty")
    if len(payload) > MAX_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File is larger than 20 MB")
    extension = _extension(file.filename or "")
    stored_name = f"{uuid.uuid4().hex}{extension}"
    folder = NOTES_ROOT / str(school_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / stored_name).write_bytes(payload)

    note = ClassNote(
        school_id=school_id,
        teacher_id=teacher.id,
        subject_id=subject_id,
        class_id=class_id,
        stream_id=stream_id,
        academic_year=year,
        title=cleaned_title,
        original_filename=_safe_download_name(file.filename or f"note{extension}"),
        stored_name=stored_name,
        content_type=file.content_type,
        size_bytes=len(payload),
        uploaded_by=int(current_user["user_id"]),
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    rows = await _note_rows(db, [note])
    return rows[0]


@router.get("/{note_id}/file", tags=["Class notes"])
async def download_note(
    note_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    access: dict[str, Any] = Depends(require_feature("teacher_notes")),
    db: AsyncSession = Depends(get_db),
):
    school_id = access.get("school_id")
    if school_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="School scope required")
    note = await db.get(ClassNote, note_id)
    if note is None or note.school_id != int(school_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    visible = await _visible_notes(db, int(school_id), current_user)
    if all(item.id != note.id for item in visible):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    path = NOTES_ROOT / str(note.school_id) / note.stored_name
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File is no longer available")
    return FileResponse(
        path,
        media_type=note.content_type or "application/octet-stream",
        filename=note.original_filename,
    )
