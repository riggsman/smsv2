"""Which timetable lessons a student is allowed to see."""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Subject
from app.db.models.attendance import Timetable, UniversityCourseEnrollment
from app.db.models.courses import CourseOffering
from app.db.models.enrollment import Enrollment, StudentSubjectRegistration
from app.db.models.teachers import TeacherAssignment
from app.modules.academic_calendar.service import get_institution_type_code
from app.modules.curriculum.rules import is_compatible_series_course

_OPEN_OFFERINGS = {"ACTIVE", "PUBLISHED", "OPEN"}


@dataclass
class StudentTimetableScope:
    student_id: int
    mode: str
    academic_year: str | None = None
    class_id: int | None = None
    stream_id: int | None = None
    subject_ids: set[int] = field(default_factory=set)
    course_keys: set[str] = field(default_factory=set)


def is_second_cycle(value: str | None) -> bool:
    text = (value or "").lower().replace("è", "e").replace("é", "e")
    return any(token in text for token in ("2nd", "2e cycle", "second cycle", "deuxieme"))


def is_university(code: str | None) -> bool:
    normalized = (code or "").strip().upper().replace("-", "_").replace(" ", "_")
    return normalized in {"UNIVERSITY", "HIGHER_EDUCATION"}


def _subject_matches_course(subject: Subject, keys: set[str]) -> bool:
    if not keys:
        return False
    normalized = {key.strip().upper() for key in keys if key and key.strip()}
    code = (subject.code or "").strip().upper()
    return str(subject.id) in keys or code in normalized or _course_code(subject.code) in {_course_code(key) for key in normalized}


def _course_code(value: str | None) -> str:
    text = (value or "").strip().upper()
    digits = "".join(character for character in text if character.isdigit())
    if len(digits) >= 4:
        return digits[-4:]
    return text


async def registered_subject_ids(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    academic_year: str | None = None,
    term: int | None = None,
) -> set[int] | None:
    """None when the school is not a university. Otherwise the subjects in active registrations."""
    if not is_university(await get_institution_type_code(db, school_id)):
        return None
    stmt = select(UniversityCourseEnrollment).where(
        UniversityCourseEnrollment.school_id == school_id,
        UniversityCourseEnrollment.student_id == student_id,
        UniversityCourseEnrollment.status == "ACTIVE",
    )
    if academic_year:
        stmt = stmt.where(UniversityCourseEnrollment.academic_year == academic_year)
    if term is not None:
        stmt = stmt.where(UniversityCourseEnrollment.term == term)
    rows = (await db.scalars(stmt)).all()
    keys = {str(row.course_id).strip() for row in rows if row.course_id}
    subjects = (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()
    return {subject.id for subject in subjects if _subject_matches_course(subject, keys)}


async def current_semester(db: AsyncSession, school_id: int, academic_year: str | None) -> int | None:
    """The semester running today by the school's calendar (2 from the second semester's first day,
    otherwise 1); None without semester dates."""
    from datetime import date

    from app.db.models.academic_calendar import AcademicCalendar

    if not academic_year:
        return None
    calendar = await db.scalar(select(AcademicCalendar).where(
        AcademicCalendar.school_id == school_id, AcademicCalendar.academic_year == academic_year))
    if calendar is None or calendar.semester_1_start_date is None:
        return None
    if calendar.semester_2_start_date and date.today() >= calendar.semester_2_start_date:
        return 2
    return 1


async def scope_for_student(
    db: AsyncSession, school_id: int, student_id: int, term: int | None = None
) -> StudentTimetableScope:
    """term (university): only the courses registered for that semester; None = the whole year."""
    institution = await get_institution_type_code(db, school_id)
    enrollment = await db.scalar(
        select(Enrollment)
        .where(
            Enrollment.school_id == school_id,
            Enrollment.student_id == student_id,
            Enrollment.status == "ACTIVE",
        )
        .order_by(Enrollment.academic_year.desc())
    )
    year = enrollment.academic_year if enrollment else None
    if is_university(institution):
        rows = (
            await db.scalars(
                select(UniversityCourseEnrollment).where(
                    UniversityCourseEnrollment.school_id == school_id,
                    UniversityCourseEnrollment.student_id == student_id,
                    UniversityCourseEnrollment.status == "ACTIVE",
                )
            )
        ).all()
        if year:
            rows = [row for row in rows if row.academic_year == year] or rows
        if term is not None:
            rows = [row for row in rows if row.term == term]
        keys = {str(row.course_id).strip() for row in rows if row.course_id}
        subjects = (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()
        return StudentTimetableScope(
            student_id=student_id,
            mode="university",
            academic_year=year,
            course_keys=keys,
            subject_ids={subject.id for subject in subjects if _subject_matches_course(subject, keys)},
        )

    scope = StudentTimetableScope(
        student_id=student_id,
        mode="class",
        academic_year=year,
        class_id=enrollment.class_id if enrollment else None,
        stream_id=enrollment.stream_id if enrollment else None,
    )
    if enrollment is None:
        return scope

    allowed = await second_cycle_subject_ids(db, school_id, student_id, enrollment)
    if allowed is None:
        scope.subject_ids = await _assigned_subject_ids(db, school_id, enrollment)
        return scope
    scope.mode = "second_cycle"
    scope.subject_ids = allowed
    return scope


async def _assigned_subject_ids(db: AsyncSession, school_id: int, enrollment: Enrollment) -> set[int]:
    return set(
        (
            await db.scalars(
                select(TeacherAssignment.subject_id).where(
                    TeacherAssignment.school_id == school_id,
                    TeacherAssignment.class_id == enrollment.class_id,
                    TeacherAssignment.stream_id == enrollment.stream_id,
                    TeacherAssignment.academic_year == enrollment.academic_year,
                )
            )
        ).all()
    )


async def second_cycle_subject_ids(
    db: AsyncSession, school_id: int, student_id: int, enrollment: Enrollment
) -> set[int] | None:
    """None for a first-cycle student (they take every subject of the class).

    A second-cycle student takes only the subjects they are registered for that the
    class offers and that fit their series.
    """
    class_obj = await db.get(Class, enrollment.class_id)
    cycle = enrollment.cycle or (class_obj.cycle if class_obj else None)
    if not is_second_cycle(cycle):
        return None
    offerings = (
        await db.scalars(
            select(CourseOffering.subject_id).where(
                CourseOffering.school_id == school_id,
                CourseOffering.class_id == enrollment.class_id,
                CourseOffering.stream_id == enrollment.stream_id,
                CourseOffering.academic_year == enrollment.academic_year,
                CourseOffering.status.in_(_OPEN_OFFERINGS),
            )
        )
    ).all()
    offered = set(offerings) if offerings else await _assigned_subject_ids(db, school_id, enrollment)
    registered = set(
        (
            await db.scalars(
                select(StudentSubjectRegistration.subject_id).where(
                    StudentSubjectRegistration.school_id == school_id,
                    StudentSubjectRegistration.student_id == student_id,
                    StudentSubjectRegistration.academic_year == enrollment.academic_year,
                    StudentSubjectRegistration.status == "ACTIVE",
                )
            )
        ).all()
    )
    allowed = offered & registered
    if enrollment.series and allowed:
        subjects = (
            await db.scalars(select(Subject).where(Subject.id.in_(allowed), Subject.school_id == school_id))
        ).all()
        allowed = {
            subject.id
            for subject in subjects
            if is_compatible_series_course(enrollment.series, _course_code(subject.code))
        }
    return allowed


async def graded_subject_ids(
    db: AsyncSession, school_id: int, student_id: int, academic_year: str, term: int | None = None
) -> set[int] | None:
    """The subjects a student is graded on, or None when every subject of the class counts."""
    university = await registered_subject_ids(db, school_id, student_id, academic_year, term)
    if university is not None:
        return university
    enrollment = await db.scalar(
        select(Enrollment).where(
            Enrollment.school_id == school_id,
            Enrollment.student_id == student_id,
            Enrollment.academic_year == academic_year,
            Enrollment.status == "ACTIVE",
        )
    )
    if enrollment is None:
        return None
    return await second_cycle_subject_ids(db, school_id, student_id, enrollment)


def lesson_visible(scope: StudentTimetableScope, lesson: Timetable, subject_code: str | None = None) -> bool:
    if scope.mode == "university":
        if scope.academic_year and lesson.academic_year != scope.academic_year:
            return False
        keys = {key for key in scope.course_keys if key}
        if not keys:
            return False
        candidates = {str(lesson.subject_id), str(lesson.course_id or ""), _course_code(subject_code)}
        candidates.discard("")
        return bool(keys & candidates or {_course_code(key) for key in keys} & candidates)
    if lesson.class_id != scope.class_id or lesson.stream_id != scope.stream_id:
        return False
    if scope.academic_year and lesson.academic_year != scope.academic_year:
        return False
    return lesson.subject_id in scope.subject_ids


async def visible_lessons_for_student(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    academic_year: str | None = None,
    term: int | None = None,
) -> list[Timetable]:
    """A university student's lessons follow their registrations for one semester: term, or the
    semester running today by the calendar."""
    scope = await scope_for_student(db, school_id, student_id)
    if scope.mode == "university":
        term = term or await current_semester(db, school_id, academic_year or scope.academic_year)
        if term is not None:
            scope = await scope_for_student(db, school_id, student_id, term)
    if academic_year:
        scope.academic_year = academic_year
    stmt = select(Timetable).where(Timetable.school_id == school_id)
    if scope.academic_year:
        stmt = stmt.where(Timetable.academic_year == scope.academic_year)
    if scope.mode != "university" and scope.class_id and scope.stream_id:
        stmt = stmt.where(Timetable.class_id == scope.class_id, Timetable.stream_id == scope.stream_id)
    rows = (await db.scalars(stmt.order_by(Timetable.day, Timetable.period))).all()
    if scope.mode != "university":
        return [row for row in rows if row.subject_id in scope.subject_ids]
    codes = {}
    subject_ids = {row.subject_id for row in rows}
    if subject_ids:
        subjects = (await db.scalars(select(Subject).where(Subject.id.in_(subject_ids)))).all()
        codes = {subject.id: subject.code for subject in subjects}
    return [row for row in rows if lesson_visible(scope, row, codes.get(row.subject_id))]
