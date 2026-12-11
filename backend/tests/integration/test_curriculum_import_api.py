import time
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import create_engine, text

from app.core.config import settings


@pytest.fixture
def school_admin(client):
    ts = int(time.time() * 1000)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": f"Curriculum Import School {ts}",
            "section": "EN",
            "city": "Buea",
            "institution_type_code": "SECONDARY",
            "admin_name": "Curriculum Admin",
            "admin_phone": f"+2376{ts % 100000000:08d}",
            "admin_email": f"curriculum.admin.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    school_id = body["user"]["school_id"]
    yield {
        "school_id": school_id,
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM course_offerings WHERE school_id = :s",
            "DELETE FROM classes WHERE school_id = :s",
            "DELETE FROM streams WHERE school_id = :s",
            "DELETE FROM courses WHERE school_id = :s",
            "DELETE FROM school_curriculum_courses WHERE school_id = :s",
            "DELETE FROM school_curriculum_series WHERE school_id = :s",
            "DELETE FROM subjects WHERE school_id = :s",
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]:
            conn.execute(text(stmt), {"s": school_id})
        conn.execute(
            text(
                "DELETE FROM gce_series_courses WHERE series_id IN "
                "(SELECT id FROM gce_series WHERE code = 'TEST1') "
                "OR course_id IN (SELECT id FROM gce_courses WHERE board_code = '9999')"
            )
        )
        conn.execute(text("DELETE FROM gce_series WHERE code = 'TEST1'"))
        conn.execute(text("DELETE FROM gce_courses WHERE board_code = '9999'"))
    engine.dispose()


@pytest.fixture
def university_admin(client):
    ts = int(time.time() * 1000)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "school_name": f"University Curriculum School {ts}",
            "section": "EN",
            "city": "Yaounde",
            "institution_type_code": "HIGHER_EDUCATION",
            "admin_name": "University Admin",
            "admin_phone": f"+2377{ts % 100000000:08d}",
            "admin_email": f"university.admin.{ts}@example.com",
            "password": "TestPass1234",
            "language": "EN",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    school_id = body["user"]["school_id"]
    yield {
        "school_id": school_id,
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        for stmt in [
            "DELETE FROM course_offerings WHERE school_id = :s",
            "DELETE FROM classes WHERE school_id = :s",
            "DELETE FROM streams WHERE school_id = :s",
            "DELETE FROM courses WHERE school_id = :s",
            "DELETE FROM subjects WHERE school_id = :s",
            "DELETE FROM notification_logs WHERE school_id = :s",
            "DELETE FROM audit_logs WHERE school_id = :s",
            "DELETE FROM institution_memberships WHERE school_id = :s",
            "DELETE FROM users WHERE school_id = :s",
            "DELETE FROM schools WHERE id = :s",
        ]:
            conn.execute(text(stmt), {"s": school_id})
    engine.dispose()


def test_gce_catalog_contains_full_cameroon_board_courses_and_series(client, school_admin):
    response = client.get(
        "/api/v1/curriculum/gce/catalog",
        headers=school_admin["headers"],
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["board"] == "Cameroon GCE Board"
    assert len(body["courses"]) == 41
    assert len(body["series"]) == 15

    codes = {item["board_code"] for item in body["courses"]}
    assert {"0530", "0545", "0570", "0765", "0770", "0796"}.issubset(codes)

    series = {item["code"]: item for item in body["series"]}
    assert {"A1", "A2", "A3", "A4", "A5", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"}.issubset(series)
    assert {item["board_code"] for item in series["A1"]["courses"]} == {"0735", "0760", "0745"}
    assert {item["board_code"] for item in series["S2"]["courses"]} == {"0715", "0780", "0710"}
    maths_links = [item for item in series["S1"]["courses"] if item["choice_group"] == "PURE_MATHEMATICS"]
    assert {item["board_code"] for item in maths_links} == {"0765", "0770"}


def test_gce_import_creates_subjects_series_and_is_idempotent(client, school_admin):
    first = client.post(
        "/api/v1/curriculum/gce/import",
        headers=school_admin["headers"],
        json={"activate_series": True},
    )
    assert first.status_code == 200, first.text
    first_body = first.json()

    assert first_body["school_id"] == school_admin["school_id"]
    assert first_body["subjects_created"] == 41
    assert first_body["course_links_created"] == 41
    assert first_body["series_created"] == 15
    assert len(first_body["overview"]["courses"]) == 41
    assert len(first_body["overview"]["series"]) == 15

    course = next(item for item in first_body["overview"]["courses"] if item["board_code"] == "0570")
    assert course["name"] == "Mathematics"
    assert course["subject_code"] == "GCE-O-0570"
    assert course["subject_name"] == "Mathematics"

    series = next(item for item in first_body["overview"]["series"] if item["code"] == "S1")
    assert series["active"] is True
    assert {item["board_code"] for item in series["courses"]} >= {"0715", "0780", "0765", "0770"}

    second = client.post(
        "/api/v1/curriculum/gce/import",
        headers=school_admin["headers"],
        json={"activate_series": True},
    )
    assert second.status_code == 200, second.text
    second_body = second.json()
    assert second_body["subjects_created"] == 0
    assert second_body["course_links_created"] == 0
    assert second_body["series_created"] == 0
    assert len(second_body["overview"]["courses"]) == 41


def test_gce_excel_template_download_contains_courses_series_and_relationships(client, school_admin):
    response = client.get(
        "/api/v1/curriculum/gce/template",
        headers=school_admin["headers"],
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    workbook = load_workbook(BytesIO(response.content), data_only=True)
    assert set(["Courses", "Series", "SeriesCourses", "CourseOfferings"]).issubset(workbook.sheetnames)
    assert workbook["Courses"]["A1"].value == "board_code"
    assert workbook["Series"]["A1"].value == "code"
    assert workbook["SeriesCourses"]["A1"].value == "series_code"
    assert workbook["Courses"].max_row >= 42
    assert workbook["Series"].max_row >= 16
    assert workbook["SeriesCourses"].max_row >= 59


def test_gce_further_math_is_not_linked_to_arts_series(client, school_admin):
    template = client.get(
        "/api/v1/curriculum/gce/template",
        headers=school_admin["headers"],
    )
    assert template.status_code == 200, template.text
    workbook = load_workbook(BytesIO(template.content))
    workbook["SeriesCourses"].append(["A4", "0775", "CORE", None])
    workbook["SeriesCourses"].append(["A1", "0775", "CORE", None])
    output = BytesIO()
    workbook.save(output)

    upload = client.post(
        "/api/v1/curriculum/upload",
        headers=school_admin["headers"],
        files={
            "file": (
                "gce_course_import_template.xlsx",
                output.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["mode"] == "GCE"
    assert body["skipped_rows"] >= 2

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        arts_rows = conn.execute(
            text(
                "SELECT count(*) FROM gce_series_courses sc "
                "JOIN gce_series s ON s.id = sc.series_id "
                "JOIN gce_courses c ON c.id = sc.course_id "
                "WHERE c.board_code = :c AND s.code LIKE 'A%'"
            ),
            {"c": "0775"},
        ).scalar()
        science_rows = conn.execute(
            text(
                "SELECT count(*) FROM gce_series_courses sc "
                "JOIN gce_series s ON s.id = sc.series_id "
                "JOIN gce_courses c ON c.id = sc.course_id "
                "WHERE c.board_code = :c AND s.code = :s"
            ),
            {"c": "0775", "s": "S6"},
        ).scalar()
    engine.dispose()
    assert arts_rows == 0
    assert science_rows == 1


def test_gce_excel_upload_populates_tables_and_school_relationships(client, school_admin):
    template = client.get(
        "/api/v1/curriculum/gce/template",
        headers=school_admin["headers"],
    )
    assert template.status_code == 200, template.text
    workbook = load_workbook(BytesIO(template.content))
    workbook["Courses"].append(["9999", "A_LEVEL", "Test Upload Course", "SCIENCE", "NO", "NO", "YES"])
    workbook["Series"].append(["TEST1", "Test Upload Series", "SCIENCE", "A_LEVEL", "GCE_BOARD", "NO", "YES"])
    workbook["SeriesCourses"].append(["TEST1", "9999", "CORE", None])
    output = BytesIO()
    workbook.save(output)

    upload = client.post(
        "/api/v1/curriculum/gce/upload?import_to_school=true&activate_series=true",
        headers=school_admin["headers"],
        files={
            "file": (
                "gce_course_import_template.xlsx",
                output.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["courses_created"] == 1
    assert body["series_created"] == 1
    assert body["relationships_created"] == 1
    assert body["import"]["school_id"] == school_admin["school_id"]

    overview = client.get(
        "/api/v1/curriculum/gce/overview",
        headers=school_admin["headers"],
    )
    assert overview.status_code == 200, overview.text
    overview_body = overview.json()
    assert any(item["board_code"] == "9999" for item in overview_body["courses"])
    uploaded_series = next(item for item in overview_body["series"] if item["code"] == "TEST1")
    assert {item["board_code"] for item in uploaded_series["courses"]} == {"9999"}


def test_gce_template_upload_creates_secondary_second_cycle_offerings_and_skips_repeats(client, school_admin):
    class_response = client.post(
        "/api/v1/academic/classes",
        headers=school_admin["headers"],
        json={"name": "Upper Sixth", "section": "EN", "level": "SECONDARY", "cycle": "2nd Cycle"},
    )
    assert class_response.status_code == 201, class_response.text
    stream_response = client.post(
        "/api/v1/academic/streams",
        headers=school_admin["headers"],
        json={"name": "SCIENCE", "capacity": 30},
    )
    assert stream_response.status_code == 201, stream_response.text

    template = client.get("/api/v1/curriculum/template", headers=school_admin["headers"])
    assert template.status_code == 200, template.text
    workbook = load_workbook(BytesIO(template.content))
    offering = ["0765", "Upper Sixth", "SCIENCE", "2026-2027", "1", "A1-PURE-2026-S1", 30, "DRAFT"]
    workbook["CourseOfferings"].append(offering)
    workbook["CourseOfferings"].append(offering)
    output = BytesIO()
    workbook.save(output)

    upload = client.post(
        "/api/v1/curriculum/upload",
        headers=school_admin["headers"],
        files={
            "file": (
                "gce_course_import_template.xlsx",
                output.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["mode"] == "GCE"
    assert body["offerings_created"] == 1
    assert body["skipped_rows"] >= 1

    engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    with engine.begin() as conn:
        count = conn.execute(
            text("SELECT count(*) FROM course_offerings WHERE school_id = :s AND code = :c"),
            {"s": school_admin["school_id"], "c": "A1-PURE-2026-S1"},
        ).scalar()
    engine.dispose()
    assert count == 1


def test_university_template_only_contains_university_courses_and_skips_repeated_rows(client, university_admin):
    template = client.get("/api/v1/curriculum/template", headers=university_admin["headers"])
    assert template.status_code == 200, template.text
    workbook = load_workbook(BytesIO(template.content))
    assert "Courses" in workbook.sheetnames
    assert "Series" not in workbook.sheetnames
    assert "CourseOfferings" not in workbook.sheetnames
    assert workbook["Courses"]["A1"].value == "course_code"

    workbook["Courses"].append(["TESTU101", "Test University Course", "Test", "L1", "1", 3, 3, "CORE", "ACTIVE"])
    workbook["Courses"].append(["TESTU101", "Duplicate Course", "Test", "L1", "1", 3, 3, "CORE", "ACTIVE"])
    output = BytesIO()
    workbook.save(output)

    upload = client.post(
        "/api/v1/curriculum/upload",
        headers=university_admin["headers"],
        files={
            "file": (
                "university_course_template.xlsx",
                output.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["mode"] == "UNIVERSITY"
    assert body["courses_created"] == 13
    assert body["subjects_created"] == 13
    assert body["skipped_rows"] == 1

    subjects = client.get("/api/v1/academic/subjects", headers=university_admin["headers"])
    assert subjects.status_code == 200, subjects.text
    subject = next(item for item in subjects.json() if item["code"] == "TESTU101")
    assert subject["name"] == "Test University Course"
    assert subject["level"] == "L1"
    assert subject["semester"] == "1"
