from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.courses import Course, CourseOffering
from app.modules.academic_calendar.service import get_institution_type_code
from app.modules.curriculum.rules import is_compatible_series_course
from app.db.models.curriculum import (
    GceCourse,
    GceSeries,
    GceSeriesCourse,
    SchoolCurriculumCourse,
    SchoolCurriculumSeries,
)


def _subject_code(course: GceCourse) -> str:
    level = "O" if course.exam_level == "O_LEVEL" else "A"
    return f"GCE-{level}-{course.board_code}"


async def get_curriculum_mode(db: AsyncSession, school_id: int) -> str:
    type_code = await get_institution_type_code(db, school_id)
    return "UNIVERSITY" if type_code in ("HIGHER_EDUCATION", "UNIVERSITY") else "GCE"


async def _upsert_course(
    db: AsyncSession,
    school_id: int,
    code: str,
    title: str,
    *,
    credit_value: int = 1,
    credit_hours: int = 1,
    course_type: str = "CORE",
    department: str | None = None,
    level: str | None = None,
    semester: str | None = None,
    status: str = "ACTIVE",
    legacy_subject_id: int | None = None,
) -> tuple[Course, bool]:
    course = (
        await db.execute(select(Course).where(Course.school_id == school_id, Course.code == code))
    ).scalar_one_or_none()
    if course is None:
        course = Course(school_id=school_id, code=code, title=title)
        db.add(course)
        await db.flush()
        created = True
    else:
        created = False
    course.title = title
    course.credit_value = credit_value
    course.credit_hours = credit_hours
    course.course_type = course_type
    course.department = department
    course.level = level
    course.semester = semester
    course.status = status
    course.is_active_for_registration = status == "ACTIVE"
    course.legacy_subject_id = legacy_subject_id
    return course, created


def _series_course_map(links: list[GceSeriesCourse], courses: list[GceCourse]) -> dict[int, list[dict]]:
    course_by_id = {course.id: course for course in courses}
    result: dict[int, list[dict]] = {}
    for link in links:
        course = course_by_id.get(link.course_id)
        if not course:
            continue
        result.setdefault(link.series_id, []).append(
            {
                "course_id": course.id,
                "board_code": course.board_code,
                "name": course.name,
                "requirement_type": link.requirement_type,
                "choice_group": link.choice_group,
            }
        )
    for items in result.values():
        items.sort(key=lambda item: (item["requirement_type"] != "CORE", item["board_code"]))
    return result


async def get_gce_catalog(db: AsyncSession) -> dict:
    courses = (
        await db.execute(
            select(GceCourse)
            .where(GceCourse.active.is_(True))
            .order_by(GceCourse.exam_level, GceCourse.board_code)
        )
    ).scalars().all()
    series = (
        await db.execute(
            select(GceSeries)
            .where(GceSeries.active.is_(True))
            .order_by(GceSeries.legacy, GceSeries.code)
        )
    ).scalars().all()
    series_ids = {item.id for item in series}
    links = (
        await db.execute(select(GceSeriesCourse).where(GceSeriesCourse.series_id.in_(series_ids)))
    ).scalars().all() if series_ids else []
    courses_by_series = _series_course_map(links, courses)

    return {
        "board": "Cameroon GCE Board",
        "courses": [course for course in courses],
        "series": [
            {
                "id": item.id,
                "code": item.code,
                "label": item.label,
                "track": item.track,
                "exam_level": item.exam_level,
                "source": item.source,
                "legacy": item.legacy,
                "courses": courses_by_series.get(item.id, []),
            }
            for item in series
        ],
    }


async def get_curriculum_overview(db: AsyncSession, school_id: int) -> dict:
    course_rows = (
        await db.execute(
            select(SchoolCurriculumCourse, GceCourse, Subject)
            .join(GceCourse, GceCourse.id == SchoolCurriculumCourse.gce_course_id)
            .join(Subject, Subject.id == SchoolCurriculumCourse.subject_id)
            .where(SchoolCurriculumCourse.school_id == school_id)
            .order_by(GceCourse.exam_level, GceCourse.board_code)
        )
    ).all()
    series_rows = (
        await db.execute(
            select(SchoolCurriculumSeries, GceSeries)
            .join(GceSeries, GceSeries.id == SchoolCurriculumSeries.gce_series_id)
            .where(SchoolCurriculumSeries.school_id == school_id)
            .order_by(GceSeries.legacy, GceSeries.code)
        )
    ).all()

    active_course_ids = [row[1].id for row in course_rows]
    active_series_ids = [row[1].id for row in series_rows]
    links = (
        await db.execute(
            select(GceSeriesCourse).where(GceSeriesCourse.series_id.in_(active_series_ids))
        )
    ).scalars().all() if active_series_ids else []
    courses = (
        await db.execute(select(GceCourse).where(GceCourse.id.in_(active_course_ids)))
    ).scalars().all() if active_course_ids else []
    courses_by_series = _series_course_map(links, courses)

    return {
        "school_id": school_id,
        "courses": [
            {
                "course_id": course.id,
                "board_code": course.board_code,
                "exam_level": course.exam_level,
                "name": course.name,
                "category": course.category,
                "is_compulsory": course.is_compulsory,
                "subject_id": subject.id,
                "subject_name": subject.name,
                "subject_code": subject.code,
            }
            for _, course, subject in course_rows
        ],
        "series": [
            {
                "series_id": series.id,
                "code": series.code,
                "label": series.label,
                "track": series.track,
                "exam_level": series.exam_level,
                "source": series.source,
                "legacy": series.legacy,
                "active": school_series.active,
                "courses": courses_by_series.get(series.id, []),
            }
            for school_series, series in series_rows
        ],
    }


async def import_gce_curriculum(
    db: AsyncSession,
    school_id: int,
    activate_series: bool = True,
) -> dict:
    courses = (
        await db.execute(
            select(GceCourse)
            .where(GceCourse.active.is_(True))
            .order_by(GceCourse.exam_level, GceCourse.board_code)
        )
    ).scalars().all()
    series = (
        await db.execute(
            select(GceSeries)
            .where(GceSeries.active.is_(True))
            .order_by(GceSeries.legacy, GceSeries.code)
        )
    ).scalars().all()
    if not courses or not series:
        raise ValueError("GCE catalog is empty")

    subjects_created = 0
    subjects_updated = 0
    course_links_created = 0
    course_links_updated = 0

    for course in courses:
        code = _subject_code(course)
        subject = (
            await db.execute(
                select(Subject).where(Subject.school_id == school_id, Subject.code == code)
            )
        ).scalar_one_or_none()
        if subject is None:
            subject = Subject(
                school_id=school_id,
                name=course.name,
                code=code,
                cycle="SECONDARY",
                credits=1,
            )
            db.add(subject)
            await db.flush()
            subjects_created += 1
        elif subject.name != course.name or subject.cycle != "SECONDARY":
            subject.name = course.name
            subject.cycle = "SECONDARY"
            subjects_updated += 1

        await _upsert_course(
            db,
            school_id,
            code,
            course.name,
            course_type="CORE" if course.is_compulsory else "GENERAL",
            level=course.exam_level,
            legacy_subject_id=subject.id,
        )

        link = (
            await db.execute(
                select(SchoolCurriculumCourse).where(
                    SchoolCurriculumCourse.school_id == school_id,
                    SchoolCurriculumCourse.gce_course_id == course.id,
                )
            )
        ).scalar_one_or_none()
        if link is None:
            db.add(
                SchoolCurriculumCourse(
                    school_id=school_id,
                    gce_course_id=course.id,
                    subject_id=subject.id,
                )
            )
            course_links_created += 1
        elif link.subject_id != subject.id:
            link.subject_id = subject.id
            course_links_updated += 1

    series_created = 0
    series_updated = 0
    for item in series:
        school_series = (
            await db.execute(
                select(SchoolCurriculumSeries).where(
                    SchoolCurriculumSeries.school_id == school_id,
                    SchoolCurriculumSeries.gce_series_id == item.id,
                )
            )
        ).scalar_one_or_none()
        if school_series is None:
            db.add(
                SchoolCurriculumSeries(
                    school_id=school_id,
                    gce_series_id=item.id,
                    active=activate_series,
                )
            )
            series_created += 1
        elif school_series.active != activate_series:
            school_series.active = activate_series
            series_updated += 1

    await db.commit()
    overview = await get_curriculum_overview(db, school_id)

    return {
        "school_id": school_id,
        "subjects_created": subjects_created,
        "subjects_updated": subjects_updated,
        "course_links_created": course_links_created,
        "course_links_updated": course_links_updated,
        "series_created": series_created,
        "series_updated": series_updated,
        "overview": overview,
    }


async def get_gce_template_data(db: AsyncSession) -> dict:
    courses = (await db.execute(select(GceCourse).order_by(GceCourse.exam_level, GceCourse.board_code))).scalars().all()
    series = (await db.execute(select(GceSeries).order_by(GceSeries.legacy, GceSeries.code))).scalars().all()
    relationships = (await db.execute(select(GceSeriesCourse).order_by(GceSeriesCourse.id))).scalars().all()
    return {"courses": courses, "series": series, "relationships": relationships}


async def _apply_gce_offerings(
    db: AsyncSession,
    school_id: int,
    offerings: list[dict],
    course_by_code: dict[str, GceCourse],
) -> tuple[int, int, int]:
    created = 0
    updated = 0
    skipped = 0
    for item in offerings:
        course = course_by_code.get(item["course_code"])
        if course is None or course.exam_level != "A_LEVEL":
            skipped += 1
            continue
        class_obj = (
            await db.execute(
                select(Class).where(
                    Class.school_id == school_id,
                    func.lower(Class.name) == item["class_name"].lower(),
                )
            )
        ).scalar_one_or_none()
        stream = (
            await db.execute(
                select(Stream).where(
                    Stream.school_id == school_id,
                    func.lower(Stream.name) == item["stream_name"].lower(),
                )
            )
        ).scalar_one_or_none()
        if class_obj is None or stream is None:
            skipped += 1
            continue
        subject_code = _subject_code(course)
        subject = (
            await db.execute(
                select(Subject).where(Subject.school_id == school_id, Subject.code == subject_code)
            )
        ).scalar_one_or_none()
        course_row, _ = await _upsert_course(
            db,
            school_id,
            subject_code,
            course.name,
            course_type="CORE" if course.is_compulsory else "GENERAL",
            level=course.exam_level,
            legacy_subject_id=subject.id if subject else None,
        )
        values = {
            "course_id": course_row.id,
            "subject_id": subject.id if subject else course_row.legacy_subject_id,
            "class_id": class_obj.id,
            "stream_id": stream.id,
            "academic_year": item["academic_year"],
            "semester": item["semester"],
            "capacity": item["capacity"],
            "status": item["status"],
            "lifecycle_stage": item["status"],
        }
        offering = (
            await db.execute(
                select(CourseOffering).where(
                    CourseOffering.school_id == school_id,
                    CourseOffering.code == item["offering_code"],
                )
            )
        ).scalar_one_or_none()
        if offering is None:
            db.add(CourseOffering(school_id=school_id, code=item["offering_code"], **values))
            created += 1
        else:
            for field, value in values.items():
                setattr(offering, field, value)
            updated += 1
    return created, updated, skipped


async def apply_gce_upload(
    db: AsyncSession,
    data: dict,
    school_id: int | None = None,
    activate_series: bool = True,
) -> dict:
    courses_created = 0
    courses_updated = 0
    series_created = 0
    series_updated = 0
    relationships_created = 0
    relationships_updated = 0
    skipped_rows = int(data.get("skipped_rows", 0))

    course_by_code = {}
    for item in data["courses"]:
        course = (
            await db.execute(select(GceCourse).where(GceCourse.board_code == item["board_code"]))
        ).scalar_one_or_none()
        if course is None:
            course = GceCourse(**item)
            db.add(course)
            await db.flush()
            courses_created += 1
        else:
            for field, value in item.items():
                setattr(course, field, value)
            courses_updated += 1
        course_by_code[course.board_code] = course

    series_by_code = {}
    for item in data["series"]:
        series = (
            await db.execute(select(GceSeries).where(GceSeries.code == item["code"]))
        ).scalar_one_or_none()
        if series is None:
            series = GceSeries(**item)
            db.add(series)
            await db.flush()
            series_created += 1
        else:
            for field, value in item.items():
                setattr(series, field, value)
            series_updated += 1
        series_by_code[series.code] = series

    existing_relationships = (
        await db.execute(
            select(GceSeriesCourse, GceSeries.code, GceCourse.board_code, GceCourse.exam_level)
            .join(GceSeries, GceSeries.id == GceSeriesCourse.series_id)
            .join(GceCourse, GceCourse.id == GceSeriesCourse.course_id)
        )
    ).all()
    for relationship, series_code, course_code, exam_level in existing_relationships:
        if not is_compatible_series_course(series_code, course_code, exam_level):
            await db.delete(relationship)
            skipped_rows += 1

    for item in data["relationships"]:
        series = series_by_code[item["series_code"]]
        course = course_by_code[item["course_code"]]
        if not is_compatible_series_course(series.code, course.board_code, course.exam_level):
            skipped_rows += 1
            continue
        relationship = (
            await db.execute(
                select(GceSeriesCourse).where(
                    GceSeriesCourse.series_id == series.id,
                    GceSeriesCourse.course_id == course.id,
                )
            )
        ).scalar_one_or_none()
        values = {
            "requirement_type": item["requirement_type"],
            "choice_group": item["choice_group"],
        }
        if relationship is None:
            db.add(GceSeriesCourse(series_id=series.id, course_id=course.id, **values))
            relationships_created += 1
        else:
            for field, value in values.items():
                setattr(relationship, field, value)
            relationships_updated += 1

    await db.commit()

    import_result = None
    offerings_created = 0
    offerings_updated = 0
    if school_id is not None:
        import_result = await import_gce_curriculum(db, school_id, activate_series)
        offerings_created, offerings_updated, offerings_skipped = await _apply_gce_offerings(
            db, school_id, data.get("offerings", []), course_by_code
        )
        skipped_rows += offerings_skipped
        await db.commit()

    return {
        "mode": "GCE",
        "school_id": school_id,
        "courses_created": courses_created,
        "courses_updated": courses_updated,
        "series_created": series_created,
        "series_updated": series_updated,
        "relationships_created": relationships_created,
        "relationships_updated": relationships_updated,
        "offerings_created": offerings_created,
        "offerings_updated": offerings_updated,
        "subjects_created": import_result["subjects_created"] if import_result else 0,
        "subjects_updated": import_result["subjects_updated"] if import_result else 0,
        "skipped_rows": skipped_rows,
        "import": import_result,
    }


async def apply_university_upload(db: AsyncSession, data: dict, school_id: int) -> dict:
    courses_created = 0
    courses_updated = 0
    subjects_created = 0
    subjects_updated = 0
    for item in data["courses"]:
        subject = (
            await db.execute(select(Subject).where(Subject.school_id == school_id, Subject.code == item["code"]))
        ).scalar_one_or_none()
        if subject is None:
            subject = Subject(school_id=school_id, code=item["code"], name=item["title"])
            db.add(subject)
            await db.flush()
            subjects_created += 1
        else:
            subjects_updated += 1
        subject.name = item["title"]
        subject.cycle = "UNIVERSITY"
        subject.credits = item["credits"]
        subject.department = item["department"]
        subject.level = item["level"]
        subject.semester = item["semester"]
        subject.course_type = item["course_type"]

        _, created = await _upsert_course(
            db,
            school_id,
            item["code"],
            item["title"],
            credit_value=item["credits"],
            credit_hours=item["credit_hours"],
            course_type=item["course_type"],
            department=item["department"],
            level=item["level"],
            semester=item["semester"],
            status=item["status"],
            legacy_subject_id=subject.id,
        )
        if created:
            courses_created += 1
        else:
            courses_updated += 1

    await db.commit()
    return {
        "mode": "UNIVERSITY",
        "school_id": school_id,
        "courses_created": courses_created,
        "courses_updated": courses_updated,
        "series_created": 0,
        "series_updated": 0,
        "relationships_created": 0,
        "relationships_updated": 0,
        "offerings_created": 0,
        "offerings_updated": 0,
        "subjects_created": subjects_created,
        "subjects_updated": subjects_updated,
        "skipped_rows": int(data.get("skipped_rows", 0)),
        "import": None,
    }
