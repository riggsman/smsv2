"""Transcript and result slip computation from grades and the academic calendar.

Marks are normalised to a /20 scale before averaging, so assessments with
different maximum marks contribute equally. Overall averages weight each
subject by its coefficient (1 when unset).
"""

from collections import defaultdict
from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Subject
from app.db.models.academics import Assessment, Grade, RemarkRule
from app.db.models.enrollment import Enrollment
from app.db.models.identity import Student
from app.modules.academic_calendar.service import (
    ReportPeriodError,
    get_effective_calendar,
    resolve_period_dates,
    resolve_report_period,
)

SCALE = 20.0


async def _registered_grade_rows(db: AsyncSession, school_id: int, student_id: int, rows):
    """University averages ignore courses the student has unregistered from. The grade rows stay stored."""
    from app.modules.timetable.visibility import registered_subject_ids
    cache: dict[tuple, set[int] | None] = {}
    kept = []
    for row in rows:
        assessment = row[1]
        key = (assessment.academic_year, assessment.term)
        if key not in cache:
            cache[key] = await registered_subject_ids(
                db, school_id, student_id, assessment.academic_year, assessment.term
            )
        allowed = cache[key]
        if allowed is None or row[2].id in allowed:
            kept.append(row)
    return kept


def _mean(values: list[float]) -> Optional[float]:
    return round(sum(values) / len(values), 2) if values else None


async def _load_student(db: AsyncSession, school_id: int, student_id: int) -> Student:
    student = await db.get(Student, student_id)
    if student is None or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


async def _load_grades(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    academic_year: Optional[str] = None,
    term: Optional[int] = None,
):
    stmt = (
        select(Grade, Assessment, Subject)
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .where(Grade.school_id == school_id, Grade.student_id == student_id)
    )
    if academic_year is not None:
        stmt = stmt.where(Assessment.academic_year == academic_year)
    if term is not None:
        stmt = stmt.where(Assessment.term == term)
    result = await db.execute(stmt)
    return result.all()


def _coefficient(subject) -> float:
    value = getattr(subject, "coefficient", None)
    return float(value) if value is not None and float(value) > 0 else 1.0


def _overall_average(rows) -> Optional[float]:
    """Coefficient-weighted mean of unrounded subject means, rounded once."""
    by_subject: dict[int, list[float]] = defaultdict(list)
    weights: dict[int, float] = {}
    for grade, _assessment, subject in rows:
        if grade.max_mark and grade.max_mark > 0:
            by_subject[subject.id].append(grade.mark / grade.max_mark * SCALE)
            weights[subject.id] = _coefficient(subject)
    total_weight = sum(weights[sid] for sid, values in by_subject.items() if values)
    if not total_weight:
        return None
    weighted = sum(sum(values) / len(values) * weights[sid] for sid, values in by_subject.items() if values)
    return round(weighted / total_weight, 2)


def _subject_rows(rows) -> list[dict]:
    """Average normalised marks per subject for the given grade rows."""
    by_subject: dict[int, dict] = {}
    scores: dict[int, list[float]] = defaultdict(list)
    for grade, _assessment, subject in rows:
        by_subject.setdefault(subject.id, {"subject_id": subject.id, "subject_name": subject.name})
        if grade.max_mark and grade.max_mark > 0:
            scores[subject.id].append(grade.mark / grade.max_mark * SCALE)
    return [
        {
            **info,
            "average": _mean(scores[subject_id]),
            "assessments_count": len(scores[subject_id]),
        }
        for subject_id, info in sorted(by_subject.items(), key=lambda item: item[1]["subject_name"])
    ]


def _period_dates(effective, period_type: str, term: int) -> tuple[Optional[date], Optional[date]]:
    try:
        return resolve_period_dates(effective, period_type, term)
    except ReportPeriodError:
        return None, None


async def build_transcript(db: AsyncSession, school_id: int, student_id: int) -> dict:
    student = await _load_student(db, school_id, student_id)
    rows = await _registered_grade_rows(db, school_id, student_id, await _load_grades(db, school_id, student_id))

    by_year: dict[str, list] = defaultdict(list)
    for row in rows:
        by_year[row[1].academic_year].append(row)

    years = []
    for academic_year in sorted(by_year, reverse=True):
        year_rows = by_year[academic_year]
        calendar = await get_effective_calendar(db, school_id, academic_year)

        by_term: dict[int, list] = defaultdict(list)
        for row in year_rows:
            by_term[row[1].term].append(row)

        periods = []
        for term in sorted(by_term):
            subjects = _subject_rows(by_term[term])
            start, end = _period_dates(calendar.effective, calendar.period_type, term)
            periods.append(
                {
                    "term": term,
                    "period_type": calendar.period_type,
                    "period_start_date": start,
                    "period_end_date": end,
                    "average": _overall_average(by_term[term]),
                    "subjects": subjects,
                }
            )

        years.append(
            {
                "academic_year": academic_year,
                "average": _overall_average(year_rows),
                "calendar_source": calendar.source,
                "periods": periods,
            }
        )

    return {
        "student_id": student.id,
        "student_name": student.name,
        "years": years,
    }


async def build_result_slip(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    academic_year: str,
    term: int,
) -> dict:
    student = await _load_student(db, school_id, student_id)
    try:
        period_type, start, end = await resolve_report_period(db, school_id, academic_year, term)
    except ReportPeriodError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    rows = await _registered_grade_rows(
        db, school_id, student_id, await _load_grades(db, school_id, student_id, academic_year=academic_year, term=term)
    )
    subjects = _subject_rows(rows)
    average = _overall_average(rows)

    class_id, stream_id, level = await _placement(db, school_id, academic_year, student_id)
    rank, total = (None, None)
    if class_id is not None:
        rank, total = await _class_rank(db, school_id, academic_year, term, class_id, stream_id, student_id)

    return {
        "student_id": student.id,
        "student_name": student.name,
        "academic_year": academic_year,
        "period_type": period_type,
        "term": term,
        "period_start_date": start,
        "period_end_date": end,
        "average": average,
        "class_rank": rank,
        "total_students": total,
        "remark": await _remark_for(db, school_id, level, average),
        "subjects": subjects,
    }


async def _placement(db: AsyncSession, school_id: int, academic_year: str, student_id: int):
    """Class, stream and level for the slip: from the student's enrolment, else from the grades."""
    enrollment = await db.scalar(
        select(Enrollment).where(
            Enrollment.school_id == school_id,
            Enrollment.student_id == student_id,
            Enrollment.academic_year == academic_year,
            Enrollment.status == "ACTIVE",
        )
    )
    if enrollment is None:
        return None, None, None
    klass = await db.get(Class, enrollment.class_id)
    return enrollment.class_id, enrollment.stream_id, (klass.level if klass else None)


async def _class_rank(
    db: AsyncSession,
    school_id: int,
    academic_year: str,
    term: int,
    class_id: int,
    stream_id: int,
    student_id: int,
) -> tuple[Optional[int], Optional[int]]:
    """Rank among students with marks in the same class, stream, year and term (1 = highest)."""
    stmt = (
        select(Grade, Assessment, Subject)
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .where(
            Grade.school_id == school_id,
            Assessment.academic_year == academic_year,
            Assessment.term == term,
            Assessment.class_id == class_id,
            Assessment.stream_id == stream_id,
        )
    )
    per_student: dict[int, list] = defaultdict(list)
    for row in (await db.execute(stmt)).all():
        per_student[row[0].student_id].append(row)

    from app.modules.timetable.visibility import registered_subject_ids
    averages = {}
    for sid, student_rows in per_student.items():
        allowed = await registered_subject_ids(db, school_id, sid, academic_year, term)
        if allowed is not None:
            student_rows = [row for row in student_rows if row[2].id in allowed]
        averages[sid] = _overall_average(student_rows)
    return rank_of(averages, student_id)


def rank_of(averages: dict[int, Optional[float]], student_id: int) -> tuple[Optional[int], Optional[int]]:
    """(rank, cohort size) for one student. Students without an average are not ranked."""
    ranked = {sid: avg for sid, avg in averages.items() if avg is not None}
    own = ranked.get(student_id)
    if own is None:
        return None, len(ranked) or None
    return 1 + sum(1 for avg in ranked.values() if avg > own), len(ranked)


async def _remark_for(db: AsyncSession, school_id: int, level: Optional[str], average: Optional[float]):
    """Bilingual remark from the active /20 remark rule whose range contains the average."""
    if average is None or level is None:
        return None
    rule = await db.scalar(
        select(RemarkRule).where(
            RemarkRule.school_id == school_id,
            RemarkRule.level == level,
            RemarkRule.system == "/20",
            RemarkRule.active.is_(True),
            RemarkRule.min_mark <= average,
            RemarkRule.max_mark >= average,
        )
    )
    if rule is None:
        return None
    return {
        "grade": rule.grade,
        "mention_fr": rule.mention_fr,
        "mention_en": rule.mention_en,
        "remark_fr": rule.remark_fr,
        "remark_en": rule.remark_en,
    }
