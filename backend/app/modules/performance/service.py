"""Student academic performance: registered courses, published marks, GPA and trend.

Rules:
- Only published assessments count (students never see unpublished marks).
- Courses are the student's actual registrations for the period:
  - Secondary/primary: subjects assigned to the student's class and stream for the year.
  - Higher education: active university course enrolments for the term, matched to
    subjects by course code.
- Course total = sum of graded marks / sum of their maximum marks x 100. Course average = total / 5 (/20 scale).
- Secondary overall average = mean of course averages (/20).
- University GPA = credit-weighted mean of course grade points, using the institution's
  active remark rules with system "GPA" (range on the 0-100 total). If any graded course
  has no matching rule, the GPA is withheld rather than estimated.
- Previous period = previous term in the same year, or the last term of the previous year.
"""

from collections import defaultdict
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade, RemarkRule
from app.db.models.attendance import UniversityCourseEnrollment
from app.db.models.enrollment import Enrollment
from app.db.models.identity import Student
from app.db.models.teachers import TeacherAssignment
from app.modules.academic_calendar.service import get_institution_type_code

TREND_THRESHOLD_20 = 0.15  # /20 points
TREND_THRESHOLD_GPA = 0.05  # GPA points
MAX_HISTORY_PERIODS = 24
TYPE_ORDER = {"CA": 0, "SEQUENCE": 1, "EXAM": 2}


def period_type_for(type_code: Optional[str]) -> str:
    return "SEMESTER" if type_code == "HIGHER_EDUCATION" else "TERM"


def mode_for(type_code: Optional[str]) -> str:
    code = (type_code or "").strip().upper().replace("-", "_").replace(" ", "_")
    return "UNIVERSITY" if code in {"HIGHER_EDUCATION", "UNIVERSITY"} else "SECONDARY"


def max_terms_for(period_type: str) -> int:
    return 2 if period_type == "SEMESTER" else 3


def previous_period(academic_year: str, term: int, max_terms: int) -> tuple[str, int]:
    if term > 1:
        return academic_year, term - 1
    start, end = academic_year.split("-")
    return f"{int(start) - 1}-{int(end) - 1}", max_terms


def trend_of(current: Optional[float], previous: Optional[float], threshold: float) -> str:
    if current is None or previous is None:
        return "NO_COMPARISON"
    delta = current - previous
    if delta > threshold:
        return "IMPROVED"
    if delta < -threshold:
        return "DECLINED"
    return "STABLE"


def change_of(current: Optional[float], previous: Optional[float]) -> Optional[float]:
    if current is None or previous is None:
        return None
    return round(current - previous, 2)


def _match_rule(rules: list[RemarkRule], value: float) -> Optional[RemarkRule]:
    for rule in rules:
        if rule.min_mark <= value <= rule.max_mark:
            return rule
    return None


def _scale_values(rule: Optional[RemarkRule]) -> dict:
    """Grade, mention and remark from the school's grading scale (both languages)."""
    return {
        "grade": rule.grade if rule else None,
        "mention_en": rule.mention_en if rule else None,
        "mention_fr": rule.mention_fr if rule else None,
        "remark_en": rule.remark_en if rule else None,
        "remark_fr": rule.remark_fr if rule else None,
    }


def _component_label(assessment: Assessment, counters: dict) -> str:
    if assessment.type == "CA":
        if assessment.sequence:
            return f"CA{assessment.sequence}"
        counters["CA"] = counters.get("CA", 0) + 1
        return f"CA{counters['CA']}"
    if assessment.type == "SEQUENCE":
        return f"Seq {assessment.sequence}" if assessment.sequence else "Sequence"
    return "Exam"


# Secondary term mark: the term's sequences share 30 points (15 + 15) and the exam 70,
# so the subject total is out of 100 and its /20 average is that total divided by 5.
EXAM_POINTS = 70.0
CONTINUOUS_POINTS = 30.0


def weighted_components(graded: list[tuple[Grade, Assessment]]) -> list[dict]:
    """Each mark with the points it carries. Without both an exam and continuous marks,
    every mark simply counts by its own maximum."""
    ordered = sorted(graded, key=lambda pair: (TYPE_ORDER.get(pair[1].type, 9), pair[1].date, pair[1].sequence or 0))
    rows = []
    for grade, assessment in ordered:
        max_mark = grade.max_mark or assessment.max_mark
        if not max_mark or max_mark <= 0:
            continue
        rows.append((grade, assessment, float(max_mark)))
    exams = [row for row in rows if row[1].type == "EXAM"]
    continuous = [row for row in rows if row[1].type != "EXAM"]
    split = bool(exams) and bool(continuous)
    counters: dict = {}
    components = []
    for grade, assessment, max_mark in rows:
        if split:
            out_of = EXAM_POINTS / len(exams) if assessment.type == "EXAM" else CONTINUOUS_POINTS / len(continuous)
        else:
            out_of = max_mark
        components.append({
            "label": _component_label(assessment, counters),
            "type": assessment.type,
            "sequence": assessment.sequence,
            "mark": grade.mark,
            "max_mark": grade.max_mark,
            "out_of": round(out_of, 2),
            "points": round(grade.mark / max_mark * out_of, 2),
        })
    return components


def weighted_average_20(components: list[dict]) -> Optional[float]:
    out_of = sum(c["out_of"] for c in components)
    if out_of <= 0:
        return None
    return round(sum(c["points"] for c in components) / out_of * 20, 2)


def _course_block(subject: Subject, graded: list[tuple[Grade, Assessment]], scale_rules, gpa_rules) -> dict:
    components = weighted_components(graded)
    average_20 = weighted_average_20(components)
    total_percent = round(average_20 * 5, 2) if average_20 is not None else None
    scale_rule = _match_rule(scale_rules, average_20) if average_20 is not None else None
    gpa_rule = _match_rule(gpa_rules, total_percent) if total_percent is not None else None
    return {
        "subject_id": subject.id,
        "name": subject.name,
        "code": subject.code,
        "credits": subject.credits,
        "coefficient": float(subject.coefficient or 1),
        "components": components,
        "total_percent": total_percent,
        "total_points": round(sum(c["points"] for c in components), 2) if components else None,
        "total_out_of": round(sum(c["out_of"] for c in components), 2) if components else None,
        "average_20": average_20,
        **_scale_values(scale_rule),
        "grade_point": gpa_rule.grade_point if gpa_rule else None,
        "gpa_mapped": gpa_rule is not None,
    }


async def _enrollment(db: AsyncSession, school_id: int, student_id: int, academic_year: str):
    return await db.scalar(select(Enrollment).where(
        Enrollment.school_id == school_id,
        Enrollment.student_id == student_id,
        Enrollment.academic_year == academic_year,
        Enrollment.status == "ACTIVE",
    ))


async def _registered_subjects(
    db: AsyncSession, school_id: int, student_id: int, type_code: Optional[str],
    academic_year: str, term: int, class_id: Optional[int], stream_id: Optional[int],
) -> list[Subject]:
    if mode_for(type_code) == "UNIVERSITY":
        rows = (await db.scalars(select(UniversityCourseEnrollment).where(
            UniversityCourseEnrollment.school_id == school_id,
            UniversityCourseEnrollment.student_id == student_id,
            UniversityCourseEnrollment.academic_year == academic_year,
            UniversityCourseEnrollment.term == term,
            UniversityCourseEnrollment.status == "ACTIVE",
        ))).all()
        keys = {str(row.course_id).strip() for row in rows if row.course_id}
        if not keys:
            return []
        subjects = list((await db.scalars(select(Subject).where(Subject.school_id == school_id))).all())
        from app.modules.timetable.visibility import _subject_matches_course
        return [subject for subject in subjects if _subject_matches_course(subject, keys)]

    if class_id is None or stream_id is None:
        return []
    subject_ids = set((await db.execute(select(TeacherAssignment.subject_id).where(
        TeacherAssignment.school_id == school_id,
        TeacherAssignment.academic_year == academic_year,
        TeacherAssignment.class_id == class_id,
        TeacherAssignment.stream_id == stream_id,
    ))).scalars().all())
    enrollment = await _enrollment(db, school_id, student_id, academic_year)
    if enrollment is not None:
        from app.modules.timetable.visibility import second_cycle_subject_ids
        registered = await second_cycle_subject_ids(db, school_id, student_id, enrollment)
        if registered is not None:
            # Second cycle: only the subjects the student registered for (their series).
            subject_ids &= registered
    if not subject_ids:
        return []
    return list((await db.execute(select(Subject).where(
        Subject.school_id == school_id, Subject.id.in_(subject_ids)
    ))).scalars().all())


async def _period(
    db: AsyncSession, school_id: int, student: Student, type_code: Optional[str],
    academic_year: str, term: int, rules: list[RemarkRule],
) -> dict:
    mode = mode_for(type_code)
    enrollment = await _enrollment(db, school_id, student.id, academic_year)
    class_obj = await db.get(Class, enrollment.class_id) if enrollment else None
    level = class_obj.level if class_obj else None
    scale_rules = [r for r in rules if r.system == "/20" and (level is None or r.level == level)]
    gpa_rules = [r for r in rules if r.system == "GPA" and r.grade_point is not None and (level is None or r.level == level)]

    class_id = enrollment.class_id if enrollment else None
    stream_id = enrollment.stream_id if enrollment else None
    registered = await _registered_subjects(db, school_id, student.id, type_code, academic_year, term, class_id, stream_id)

    graded_rows = []
    if class_id is not None and stream_id is not None or mode == "UNIVERSITY":
        stmt = (
            select(Grade, Assessment)
            .join(Assessment, Grade.assessment_id == Assessment.id)
            .where(
                Grade.school_id == school_id,
                Grade.student_id == student.id,
                Grade.approval_status == "APPROVED",
                Assessment.academic_year == academic_year,
                Assessment.term == term,
                Assessment.published_at.is_not(None),
            )
        )
        graded_rows = (await db.execute(stmt)).all()

    by_subject: dict[int, list] = defaultdict(list)
    for grade, assessment in graded_rows:
        by_subject[assessment.subject_id].append((grade, assessment))

    courses = [
        _course_block(subject, by_subject.get(subject.id, []), scale_rules, gpa_rules)
        for subject in sorted(registered, key=lambda s: s.name)
    ]
    graded = [c for c in courses if c["average_20"] is not None]
    # School average: each subject counts by its coefficient (1 when unset).
    coefficient_total = sum(c["coefficient"] for c in graded)
    average_20 = (
        round(sum(c["average_20"] * c["coefficient"] for c in graded) / coefficient_total, 2)
        if graded and coefficient_total > 0 else None
    )

    gpa = None
    gpa_status = "NOT_APPLICABLE"
    credits_registered = sum(c["credits"] for c in courses)
    credits_earned = sum(c["credits"] for c in graded if c["grade_point"] and c["grade_point"] > 0)
    if mode == "UNIVERSITY":
        if not graded:
            gpa_status = "NO_PUBLISHED_RESULTS"
        elif not gpa_rules:
            gpa_status = "GRADING_SCALE_NOT_CONFIGURED"
        elif any(not c["gpa_mapped"] for c in graded):
            gpa_status = "INCOMPLETE_GRADE_MAPPING"
        else:
            weight = sum(c["credits"] for c in graded)
            if weight > 0:
                gpa = round(sum(c["grade_point"] * c["credits"] for c in graded) / weight, 2)
                gpa_status = "OK"
            else:
                gpa_status = "NO_CREDITS"

    return {
        "academic_year": academic_year,
        "term": term,
        "period_type": period_type_for(type_code),
        "class_name": class_obj.name if class_obj else None,
        "level": level,
        "courses": courses,
        "registered_courses": len(courses),
        "graded_courses": len(graded),
        "average_20": average_20,
        "scale": _scale_values(_match_rule(scale_rules, average_20) if average_20 is not None else None),
        "scale_configured": bool(scale_rules),
        "gpa": gpa,
        "gpa_status": gpa_status,
        "credits_registered": credits_registered,
        "credits_earned": credits_earned,
    }


async def _published_periods(db: AsyncSession, school_id: int, student_id: int) -> list[tuple[str, int]]:
    rows = (await db.execute(
        select(Assessment.academic_year, Assessment.term)
        .join(Grade, Grade.assessment_id == Assessment.id)
        .where(
            Grade.school_id == school_id,
            Grade.student_id == student_id,
            Grade.approval_status == "APPROVED",
            Assessment.published_at.is_not(None),
        )
        .distinct()
    )).all()
    return sorted({(year, term) for year, term in rows})


async def build_performance(
    db: AsyncSession,
    school_id: int,
    student_id: int,
    academic_year: Optional[str] = None,
    term: Optional[int] = None,
) -> dict:
    student = await db.get(Student, student_id)
    if student is None or student.school_id != school_id:
        raise HTTPException(status_code=404, detail="Student not found")

    type_code = await get_institution_type_code(db, school_id)
    max_terms = max_terms_for(period_type_for(type_code))
    published = await _published_periods(db, school_id, student_id)

    if academic_year is None or term is None:
        if not published:
            raise HTTPException(status_code=404, detail="No published results for this student yet")
        academic_year, term = published[-1]

    rules = list((await db.execute(
        select(RemarkRule).where(RemarkRule.school_id == school_id, RemarkRule.active.is_(True))
    )).scalars().all())

    current = await _period(db, school_id, student, type_code, academic_year, term, rules)
    prev_year, prev_term = previous_period(academic_year, term, max_terms)
    previous = await _period(db, school_id, student, type_code, prev_year, prev_term, rules)
    if previous["registered_courses"] == 0 and previous["graded_courses"] == 0:
        previous = None

    previous_courses = {c["subject_id"]: c for c in previous["courses"]} if previous else {}
    for course in current["courses"]:
        prior = previous_courses.get(course["subject_id"])
        prior_avg = prior["average_20"] if prior else None
        course["previous_average_20"] = prior_avg
        course["change_20"] = change_of(course["average_20"], prior_avg)
        course["trend"] = trend_of(course["average_20"], prior_avg, TREND_THRESHOLD_20)

    history = []
    for hist_year, hist_term in published[-MAX_HISTORY_PERIODS:]:
        period = current if (hist_year, hist_term) == (academic_year, term) else await _period(
            db, school_id, student, type_code, hist_year, hist_term, rules
        )
        history.append({
            "academic_year": hist_year,
            "term": hist_term,
            "period_type": period["period_type"],
            "average_20": period["average_20"],
            "gpa": period["gpa"],
        })

    mode = mode_for(type_code)
    summary = {
        "mode": mode,
        "overall_average_20": current["average_20"],
        "overall_grade": current["scale"]["grade"],
        "overall_mention_en": current["scale"]["mention_en"],
        "overall_mention_fr": current["scale"]["mention_fr"],
        "overall_remark_en": current["scale"]["remark_en"],
        "overall_remark_fr": current["scale"]["remark_fr"],
        "grading_scale_configured": current["scale_configured"],
        "previous_average_20": previous["average_20"] if previous else None,
        "average_change_20": change_of(current["average_20"], previous["average_20"] if previous else None),
        "average_trend": trend_of(
            current["average_20"], previous["average_20"] if previous else None, TREND_THRESHOLD_20
        ),
        "gpa": current["gpa"],
        "previous_gpa": previous["gpa"] if previous else None,
        "gpa_change": change_of(current["gpa"], previous["gpa"] if previous else None),
        "gpa_trend": trend_of(current["gpa"], previous["gpa"] if previous else None, TREND_THRESHOLD_GPA),
        "gpa_status": current["gpa_status"],
        "gpa_scale": 4.0 if mode == "UNIVERSITY" else None,
        "credits_registered": current["credits_registered"],
        "credits_earned": current["credits_earned"],
        "registered_courses": current["registered_courses"],
        "graded_courses": current["graded_courses"],
    }

    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "class_name": current["class_name"],
            "level": current["level"],
            "academic_year": academic_year,
            "term": term,
            "period_type": current["period_type"],
            "institution_type_code": type_code,
        },
        "previous_period": (
            {"academic_year": prev_year, "term": prev_term} if previous else None
        ),
        "summary": summary,
        "courses": current["courses"],
        "history": history,
    }
