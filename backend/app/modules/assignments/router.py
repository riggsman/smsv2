"""Student assignments: teachers set work for a class, stream and subject; students submit
versions; teachers grade and return. Mounted under /api/v1/assignments.

Decision 5 (17/12/2026): when an assignment that counts is returned, each student's average
over the term's returned assignments becomes one continuous-assessment (CA) mark for that
subject and term. It goes to the principal's mark approvals like any other mark (never
published automatically) and is skipped while the term is locked. The school can turn this
off with the institution setting ``assignments_count_in_report_card = false``.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.academic_structure import Class, Subject
from app.db.models.academics import Assessment, Grade, TermLock
from app.db.models.access import InstitutionSetting
from app.db.models.assignments import Assignment, AssignmentGrade, AssignmentSubmission
from app.db.models.enrollment import Enrollment
from app.db.models.identity import Student, Teacher
from app.db.models.teachers import TeacherAssignment
from app.modules.access.service import require_feature
from app.modules.audit.service import record_academic_audit
from app.modules.family_portal.scope import family_student_ids
from app.modules.timetable.visibility import graded_subject_ids

router = APIRouter()
FILES_ROOT = Path(__file__).resolve().parents[3] / "uploads" / "assignments"
MAX_FILE_BYTES = 10 * 1024 * 1024
STAFF_VIEWERS = {"SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN", "SUPER_ADMIN"}
COUNT_SETTING = "assignments_count_in_report_card"
VISIBLE = ("PUBLISHED", "CLOSED", "RETURNED")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class AssignmentCreate(BaseModel):
    academic_year: str = Field(..., pattern=r"^\d{4}-\d{4}$")
    term: int = Field(..., ge=1, le=3)
    class_id: int
    stream_id: int
    subject_id: int
    title: str = Field(..., min_length=3, max_length=200)
    instructions: Optional[str] = Field(None, max_length=10000)
    due_at: datetime
    allow_late: bool = False
    late_until: Optional[datetime] = None
    allow_resubmission: bool = True
    max_mark: float = Field(20, gt=0, le=1000)
    counts_in_report: bool = True

    @model_validator(mode="after")
    def late_window(self):
        if self.late_until and _aware(self.late_until) <= _aware(self.due_at):
            raise ValueError("The late deadline must be after the due date")
        return self


class AssignmentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    instructions: Optional[str] = Field(None, max_length=10000)
    due_at: Optional[datetime] = None
    allow_late: Optional[bool] = None
    late_until: Optional[datetime] = None
    allow_resubmission: Optional[bool] = None
    max_mark: Optional[float] = Field(None, gt=0, le=1000)
    counts_in_report: Optional[bool] = None


class GradeBody(BaseModel):
    mark: float = Field(..., ge=0)
    comment: Optional[str] = Field(None, max_length=1000)


# ------------------------------------------------------------------ helpers

async def _teacher(db: AsyncSession, school_id: int, user_id: int) -> Optional[Teacher]:
    return await db.scalar(select(Teacher).where(Teacher.school_id == school_id, Teacher.user_id == user_id))


async def _teaches(db: AsyncSession, school_id: int, teacher_id: int, year: str, class_id: int, stream_id: int, subject_id: int) -> bool:
    return bool(await db.scalar(select(func.count(TeacherAssignment.id)).where(
        TeacherAssignment.school_id == school_id, TeacherAssignment.teacher_id == teacher_id,
        TeacherAssignment.academic_year == year, TeacherAssignment.class_id == class_id,
        TeacherAssignment.stream_id == stream_id, TeacherAssignment.subject_id == subject_id,
    )))


async def _load(db: AsyncSession, school_id: int, assignment_id: int) -> Assignment:
    item = await db.get(Assignment, assignment_id)
    if item is None or item.school_id != school_id:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return item


async def _owned(db: AsyncSession, current_user: dict, school_id: int, assignment_id: int) -> Assignment:
    """The assignment, if the caller is its teacher (or a school administrator)."""
    item = await _load(db, school_id, assignment_id)
    if current_user["role"] in STAFF_VIEWERS:
        return item
    teacher = await _teacher(db, school_id, int(current_user["user_id"]))
    if teacher is None or teacher.id != item.teacher_id:
        raise HTTPException(status_code=403, detail="Only the assignment's teacher can do this")
    return item


async def _students_for(db: AsyncSession, item: Assignment) -> list[int]:
    """Students of the class and stream who take the subject (second cycle and university:
    only students registered for it)."""
    ids = list((await db.scalars(select(Enrollment.student_id).where(
        Enrollment.school_id == item.school_id, Enrollment.academic_year == item.academic_year,
        Enrollment.class_id == item.class_id, Enrollment.stream_id == item.stream_id, Enrollment.status == "ACTIVE",
    ))).all())
    keep = []
    for student_id in ids:
        allowed = await graded_subject_ids(db, item.school_id, student_id, item.academic_year, item.term)
        if allowed is None or item.subject_id in allowed:
            keep.append(student_id)
    return keep


async def _visible_to_student(db: AsyncSession, item: Assignment, student_id: int) -> bool:
    if item.status not in VISIBLE:
        return False
    return student_id in await _students_for(db, item)


def _payload(item: Assignment, names: Optional[dict] = None) -> dict:
    data = {c.name: getattr(item, c.name) for c in Assignment.__table__.columns if c.name not in ("attachment_path",)}
    for key in ("due_at", "late_until", "published_at", "closed_at", "returned_at", "created_at", "updated_at"):
        data[key] = data[key].isoformat() if data[key] else None
    data["has_attachment"] = bool(item.attachment_path)
    if names:
        data["subject_name"] = names.get(("subject", item.subject_id))
        data["class_name"] = names.get(("class", item.class_id))
    return data


async def _names(db: AsyncSession, school_id: int) -> dict:
    names = {("subject", s.id): s.name for s in (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()}
    names.update({("class", c.id): c.name for c in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()})
    return names


async def _store(school_id: int, upload: UploadFile) -> tuple[str, str]:
    content = await upload.read()
    if not content or len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=422, detail="The file must be between 1 byte and 10 MB")
    folder = FILES_ROOT / str(school_id)
    folder.mkdir(parents=True, exist_ok=True)
    name = Path(upload.filename or "file").name[-120:]
    path = folder / f"{uuid.uuid4().hex}-{name}"
    path.write_bytes(content)
    return str(path), name


def _status_for(item: Assignment, latest: Optional[AssignmentSubmission], grade: Optional[AssignmentGrade]) -> str:
    """Student-facing status: PENDING, SUBMITTED, OVERDUE, REVIEWED (graded, not returned yet), GRADED."""
    if item.status == "RETURNED" and grade is not None:
        return "GRADED"
    if grade is not None:
        return "REVIEWED"
    if latest is not None:
        return "SUBMITTED"
    return "OVERDUE" if _now() > _aware(item.due_at) else "PENDING"


# ------------------------------------------------------------------ CA marks from assignments

async def _counts_in_report(db: AsyncSession, school_id: int) -> bool:
    value = await db.scalar(select(InstitutionSetting.value).where(
        InstitutionSetting.school_id == school_id, InstitutionSetting.key == COUNT_SETTING))
    return (value or "true").strip().lower() not in ("false", "0", "no", "off")


async def sync_continuous_assessment(db: AsyncSession, item: Assignment, actor_user_id: int) -> dict:
    """Write each student's average over the term's returned, counting assignments of this
    subject as the CA mark (/20). Marks go to SUBMITTED for the principal to approve."""
    if not item.counts_in_report or not await _counts_in_report(db, item.school_id):
        return {"ca": "not counted"}
    locked = await db.scalar(select(TermLock).where(
        TermLock.school_id == item.school_id, TermLock.academic_year == item.academic_year, TermLock.term == item.term,
        TermLock.class_id == item.class_id, TermLock.stream_id == item.stream_id, TermLock.subject_id == item.subject_id,
    ))
    if locked is not None:
        return {"ca": "term locked; marks not sent to the report card"}

    returned = (await db.scalars(select(Assignment).where(
        Assignment.school_id == item.school_id, Assignment.academic_year == item.academic_year,
        Assignment.term == item.term, Assignment.class_id == item.class_id, Assignment.stream_id == item.stream_id,
        Assignment.subject_id == item.subject_id, Assignment.status == "RETURNED", Assignment.counts_in_report.is_(True),
    ))).all()
    scores: dict[int, list[float]] = {}
    for assignment in returned:
        for grade in (await db.scalars(select(AssignmentGrade).where(AssignmentGrade.assignment_id == assignment.id))).all():
            scores.setdefault(grade.student_id, []).append(grade.mark / assignment.max_mark * 20)
    if not scores:
        return {"ca": "no grades"}

    assessment = await db.scalar(select(Assessment).where(
        Assessment.school_id == item.school_id, Assessment.academic_year == item.academic_year,
        Assessment.class_id == item.class_id, Assessment.stream_id == item.stream_id,
        Assessment.subject_id == item.subject_id, Assessment.term == item.term,
        Assessment.type == "CA", Assessment.sequence.is_(None),
    ))
    if assessment is None:
        assessment = Assessment(
            school_id=item.school_id, academic_year=item.academic_year, class_id=item.class_id,
            stream_id=item.stream_id, subject_id=item.subject_id, term=item.term, sequence=None,
            type="CA", date=_now(), max_mark=20,
        )
        db.add(assessment)
        await db.flush()
    changed = 0
    for student_id, values in scores.items():
        mark = round(sum(values) / len(values), 2)
        grade = await db.scalar(select(Grade).where(Grade.assessment_id == assessment.id, Grade.student_id == student_id))
        if grade is None:
            db.add(Grade(
                school_id=item.school_id, student_id=student_id, assessment_id=assessment.id,
                subject_id=item.subject_id, mark=mark, max_mark=20, teacher_id=item.teacher_id,
                approval_status="SUBMITTED", submitted_at=_now(),
            ))
            changed += 1
        elif abs(grade.mark - mark) > 1e-9:
            grade.mark = mark
            grade.approval_status = "SUBMITTED"
            grade.submitted_at = _now()
            grade.approved_by = None
            grade.approved_at = None
            assessment.published_at = None  # changed marks wait for approval again
            changed += 1
    record_academic_audit(
        db, school_id=item.school_id, user_id=actor_user_id, action="ASSIGNMENT_CA_SYNC", entity="assessment",
        entity_id=str(assessment.id), academic_year=item.academic_year,
        new_value={"assignment_id": item.id, "students": len(scores), "changed": changed},
    )
    return {"ca": "sent for approval", "students": len(scores), "changed": changed, "assessment_id": assessment.id}


# ------------------------------------------------------------------ teacher endpoints

@router.post("", status_code=201, tags=["Assignments"])
async def create_assignment(
    body: AssignmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _feature: dict = Depends(require_feature("assignments")),
):
    """A teacher sets work for a class, stream and subject they teach. Created as DRAFT."""
    school_id = tenant["school_id"]
    teacher = await _teacher(db, school_id, int(current_user["user_id"]))
    if current_user["role"] != "TEACHER" or teacher is None:
        raise HTTPException(status_code=403, detail="Only teachers create assignments")
    if not await _teaches(db, school_id, teacher.id, body.academic_year, body.class_id, body.stream_id, body.subject_id):
        raise HTTPException(status_code=403, detail="You do not teach this subject to this class and stream")
    item = Assignment(school_id=school_id, teacher_id=teacher.id, status="DRAFT", **body.model_dump())
    db.add(item)
    await db.flush()
    record_academic_audit(db, school_id=school_id, user_id=int(current_user["user_id"]), action="ASSIGNMENT_CREATE",
                          entity="assignment", entity_id=str(item.id), academic_year=item.academic_year,
                          new_value={"title": item.title})
    await db.commit()
    await db.refresh(item)
    return _payload(item, await _names(db, school_id))


@router.get("", tags=["Assignments"])
async def list_assignments(
    academic_year: Optional[str] = None,
    term: Optional[int] = None,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _feature: dict = Depends(require_feature("assignments")),
):
    """Teachers: their own assignments. Administrators, principal and vice principal: all."""
    school_id = tenant["school_id"]
    stmt = select(Assignment).where(Assignment.school_id == school_id)
    if current_user["role"] == "TEACHER":
        teacher = await _teacher(db, school_id, int(current_user["user_id"]))
        if teacher is None:
            raise HTTPException(status_code=403, detail="Teacher profile required")
        stmt = stmt.where(Assignment.teacher_id == teacher.id)
    elif current_user["role"] not in STAFF_VIEWERS:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    for column, value in ((Assignment.academic_year, academic_year), (Assignment.term, term),
                          (Assignment.class_id, class_id), (Assignment.subject_id, subject_id)):
        if value is not None:
            stmt = stmt.where(column == value)
    rows = (await db.scalars(stmt.order_by(Assignment.due_at.desc()))).all()
    names = await _names(db, school_id)
    out = []
    for row in rows:
        data = _payload(row, names)
        data["submissions"] = await db.scalar(select(func.count(func.distinct(AssignmentSubmission.student_id))).where(
            AssignmentSubmission.assignment_id == row.id)) or 0
        out.append(data)
    return out


@router.patch("/{assignment_id}", tags=["Assignments"])
async def update_assignment(
    assignment_id: int,
    body: AssignmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _feature: dict = Depends(require_feature("assignments")),
):
    """Edit a draft. Once published only the due date, late window and wording can change."""
    item = await _owned(db, current_user, tenant["school_id"], assignment_id)
    if item.status in ("CLOSED", "RETURNED"):
        raise HTTPException(status_code=409, detail="A closed or returned assignment cannot be edited")
    changes = body.model_dump(exclude_unset=True)
    if item.status == "PUBLISHED" and set(changes) - {"due_at", "late_until", "allow_late", "instructions", "title"}:
        raise HTTPException(status_code=409, detail="After publishing, only the wording and deadlines can change")
    for key, value in changes.items():
        setattr(item, key, value)
    if item.late_until and _aware(item.late_until) <= _aware(item.due_at):
        raise HTTPException(status_code=422, detail="The late deadline must be after the due date")
    await db.commit()
    await db.refresh(item)
    return _payload(item, await _names(db, item.school_id))


@router.post("/{assignment_id}/attachment", tags=["Assignments"])
async def upload_attachment(
    assignment_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    tenant: dict = Depends(get_tenant_context),
    _feature: dict = Depends(require_feature("assignments")),
):
    item = await _owned(db, current_user, tenant["school_id"], assignment_id)
    if item.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Attach files before publishing")
    item.attachment_path, item.attachment_name = await _store(item.school_id, file)
    await db.commit()
    return {"attachment_name": item.attachment_name}


async def _transition(db, current_user, tenant, assignment_id: int, allowed_from: set[str], target: str) -> Assignment:
    item = await _owned(db, current_user, tenant["school_id"], assignment_id)
    if item.status not in allowed_from:
        raise HTTPException(status_code=409, detail=f"A {item.status.lower()} assignment cannot be {target.lower()}")
    item.status = target
    stamp = _now()
    if target == "PUBLISHED":
        item.published_at = stamp
    elif target == "CLOSED":
        item.closed_at = stamp
    elif target == "RETURNED":
        item.returned_at = stamp
    record_academic_audit(db, school_id=item.school_id, user_id=int(current_user["user_id"]),
                          action=f"ASSIGNMENT_{target}", entity="assignment", entity_id=str(item.id),
                          academic_year=item.academic_year, new_value={"status": target})
    return item


@router.post("/{assignment_id}/publish", tags=["Assignments"])
async def publish_assignment(assignment_id: int, db: AsyncSession = Depends(get_db),
                             current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                             _feature: dict = Depends(require_feature("assignments"))):
    """Students of the class can now see and submit it."""
    item = await _transition(db, current_user, tenant, assignment_id, {"DRAFT"}, "PUBLISHED")
    await db.commit()
    await db.refresh(item)
    return _payload(item)


@router.post("/{assignment_id}/close", tags=["Assignments"])
async def close_assignment(assignment_id: int, db: AsyncSession = Depends(get_db),
                           current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                           _feature: dict = Depends(require_feature("assignments"))):
    """Stop submissions (the teacher grades next)."""
    item = await _transition(db, current_user, tenant, assignment_id, {"PUBLISHED"}, "CLOSED")
    await db.commit()
    await db.refresh(item)
    return _payload(item)


@router.post("/{assignment_id}/return", tags=["Assignments"])
async def return_assignment(assignment_id: int, db: AsyncSession = Depends(get_db),
                            current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                            _feature: dict = Depends(require_feature("assignments"))):
    """Release grades to students; if it counts, the term's CA marks are sent for approval."""
    item = await _transition(db, current_user, tenant, assignment_id, {"PUBLISHED", "CLOSED"}, "RETURNED")
    await db.flush()
    outcome = await sync_continuous_assessment(db, item, int(current_user["user_id"]))
    await db.commit()
    await db.refresh(item)
    return {**_payload(item), "report_card": outcome}


@router.get("/{assignment_id}/submissions", tags=["Assignments"])
async def roster(assignment_id: int, db: AsyncSession = Depends(get_db),
                 current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                 _feature: dict = Depends(require_feature("assignments"))):
    """Every student who should hand it in, with their latest version and grade."""
    item = await _owned(db, current_user, tenant["school_id"], assignment_id)
    out = []
    for student_id in await _students_for(db, item):
        student = await db.get(Student, student_id)
        versions = (await db.scalars(select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == item.id, AssignmentSubmission.student_id == student_id,
        ).order_by(AssignmentSubmission.version))).all()
        grade = await db.scalar(select(AssignmentGrade).where(
            AssignmentGrade.assignment_id == item.id, AssignmentGrade.student_id == student_id))
        latest = versions[-1] if versions else None
        out.append({
            "student_id": student_id,
            "student_name": student.name if student else None,
            "status": _status_for(item, latest, grade),
            "versions": [{"id": v.id, "version": v.version, "submitted_at": v.submitted_at.isoformat() if v.submitted_at else None,
                          "is_late": v.is_late, "has_file": bool(v.file_path), "text": v.text} for v in versions],
            "mark": grade.mark if grade else None,
            "comment": grade.comment if grade else None,
        })
    return {"assignment": _payload(item), "students": out}


@router.put("/{assignment_id}/grades/{student_id}", tags=["Assignments"])
async def grade_student(assignment_id: int, student_id: int, body: GradeBody, db: AsyncSession = Depends(get_db),
                        current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                        _feature: dict = Depends(require_feature("assignments"))):
    item = await _owned(db, current_user, tenant["school_id"], assignment_id)
    if item.status == "DRAFT":
        raise HTTPException(status_code=409, detail="Publish the assignment before grading")
    if body.mark > item.max_mark:
        raise HTTPException(status_code=422, detail=f"The mark cannot exceed {item.max_mark:g}")
    if student_id not in await _students_for(db, item):
        raise HTTPException(status_code=404, detail="This student does not take this assignment")
    grade = await db.scalar(select(AssignmentGrade).where(
        AssignmentGrade.assignment_id == item.id, AssignmentGrade.student_id == student_id))
    if grade is None:
        grade = AssignmentGrade(assignment_id=item.id, student_id=student_id, mark=body.mark, comment=body.comment,
                                graded_by=item.teacher_id)
        db.add(grade)
    else:
        grade.mark, grade.comment = body.mark, body.comment
    outcome = None
    if item.status == "RETURNED":  # a correction after return updates the CA mark too
        await db.flush()
        outcome = await sync_continuous_assessment(db, item, int(current_user["user_id"]))
    await db.commit()
    return {"student_id": student_id, "mark": body.mark, "comment": body.comment, "report_card": outcome}


# ------------------------------------------------------------------ student and parent endpoints

async def _family_student(db: AsyncSession, school_id: int, current_user: dict, student_id: Optional[int]) -> int:
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is None:
        raise HTTPException(status_code=403, detail="This list is for students and parents")
    if student_id is None:
        if len(allowed) != 1:
            raise HTTPException(status_code=422, detail="Choose a child (student_id)")
        return allowed[0]
    if student_id not in allowed:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return student_id


@router.get("/mine", tags=["Assignments"])
async def my_assignments(student_id: Optional[int] = None, db: AsyncSession = Depends(get_db),
                         current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                         _feature: dict = Depends(require_feature("assignments"))):
    """A student's assignments (or a parent's linked child's, with student_id)."""
    school_id = tenant["school_id"]
    sid = await _family_student(db, school_id, current_user, student_id)
    enrollment = await db.scalar(select(Enrollment).where(
        Enrollment.school_id == school_id, Enrollment.student_id == sid, Enrollment.status == "ACTIVE",
    ).order_by(Enrollment.academic_year.desc()))
    if enrollment is None:
        return []
    rows = (await db.scalars(select(Assignment).where(
        Assignment.school_id == school_id, Assignment.academic_year == enrollment.academic_year,
        Assignment.class_id == enrollment.class_id, Assignment.stream_id == enrollment.stream_id,
        Assignment.status.in_(VISIBLE),
    ).order_by(Assignment.due_at.desc()))).all()
    names = await _names(db, school_id)
    out = []
    for row in rows:
        if not await _visible_to_student(db, row, sid):
            continue
        versions = (await db.scalars(select(AssignmentSubmission).where(
            AssignmentSubmission.assignment_id == row.id, AssignmentSubmission.student_id == sid,
        ).order_by(AssignmentSubmission.version))).all()
        grade = await db.scalar(select(AssignmentGrade).where(
            AssignmentGrade.assignment_id == row.id, AssignmentGrade.student_id == sid))
        latest = versions[-1] if versions else None
        released = row.status == "RETURNED" and grade is not None
        out.append({
            **_payload(row, names),
            "student_id": sid,
            "my_status": _status_for(row, latest, grade),
            "versions": len(versions),
            "last_submitted_at": latest.submitted_at.isoformat() if latest and latest.submitted_at else None,
            "last_is_late": latest.is_late if latest else None,
            "mark": grade.mark if released else None,
            "comment": grade.comment if released else None,
        })
    return out


@router.post("/{assignment_id}/submissions", status_code=201, tags=["Assignments"])
async def submit(assignment_id: int, text: Optional[str] = Form(None), file: Optional[UploadFile] = File(None),
                 db: AsyncSession = Depends(get_db), current_user: dict = Depends(get_current_user),
                 tenant: dict = Depends(get_tenant_context), _feature: dict = Depends(require_feature("assignments"))):
    """A student hands in work (text and/or a file). Each call adds a new version."""
    school_id = tenant["school_id"]
    if current_user["role"] != "STUDENT":
        raise HTTPException(status_code=403, detail="Only students submit work")
    sid = await _family_student(db, school_id, current_user, None)
    item = await _load(db, school_id, assignment_id)
    if not await _visible_to_student(db, item, sid):
        raise HTTPException(status_code=404, detail="Assignment not found")
    if item.status != "PUBLISHED":
        raise HTTPException(status_code=409, detail="This assignment no longer accepts submissions")
    if not (text or "").strip() and file is None:
        raise HTTPException(status_code=422, detail="Add text or a file")
    now = _now()
    late = now > _aware(item.due_at)
    if late and not (item.allow_late and (item.late_until is None or now <= _aware(item.late_until))):
        raise HTTPException(status_code=409, detail="The deadline has passed")
    count = await db.scalar(select(func.count(AssignmentSubmission.id)).where(
        AssignmentSubmission.assignment_id == item.id, AssignmentSubmission.student_id == sid)) or 0
    if count and not item.allow_resubmission:
        raise HTTPException(status_code=409, detail="This assignment allows only one submission")
    path = name = None
    if file is not None:
        path, name = await _store(school_id, file)
    version = AssignmentSubmission(assignment_id=item.id, student_id=sid, version=count + 1, text=(text or None),
                                   file_path=path, file_name=name, is_late=late, submitted_at=now)
    db.add(version)
    await db.commit()
    return {"version": count + 1, "is_late": late, "submitted_at": now.isoformat()}


@router.get("/{assignment_id}/attachment", tags=["Assignments"])
async def download_attachment(assignment_id: int, db: AsyncSession = Depends(get_db),
                              current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                              _feature: dict = Depends(require_feature("assignments"))):
    school_id = tenant["school_id"]
    item = await _load(db, school_id, assignment_id)
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is not None:
        if not any([await _visible_to_student(db, item, sid) for sid in allowed]):
            raise HTTPException(status_code=404, detail="Assignment not found")
    else:
        await _owned(db, current_user, school_id, assignment_id)
    if not item.attachment_path or not Path(item.attachment_path).is_file():
        raise HTTPException(status_code=404, detail="No attachment")
    return FileResponse(item.attachment_path, filename=item.attachment_name or "attachment")


@router.get("/submissions/{submission_id}/file", tags=["Assignments"])
async def download_submission(submission_id: int, db: AsyncSession = Depends(get_db),
                              current_user: dict = Depends(get_current_user), tenant: dict = Depends(get_tenant_context),
                              _feature: dict = Depends(require_feature("assignments"))):
    school_id = tenant["school_id"]
    version = await db.get(AssignmentSubmission, submission_id)
    if version is None:
        raise HTTPException(status_code=404, detail="Submission not found")
    item = await _load(db, school_id, version.assignment_id)
    allowed = await family_student_ids(db, school_id, current_user)
    if allowed is not None:
        if version.student_id not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    else:
        await _owned(db, current_user, school_id, item.id)
    if not version.file_path or not Path(version.file_path).is_file():
        raise HTTPException(status_code=404, detail="No file")
    return FileResponse(version.file_path, filename=version.file_name or "submission")
