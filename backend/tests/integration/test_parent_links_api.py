"""Parent links: the API field "relationship" maps to parent_links.relationship_type."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(
            text(
                """
                SELECT u.id AS admin_id, u.school_id, p.id AS parent_id, s.id AS student_id
                FROM users u
                JOIN parents p ON p.school_id = u.school_id
                JOIN students s ON s.school_id = u.school_id
                WHERE u.role IN ('SCHOOL_ADMIN', 'PRINCIPAL') AND u.status = 'ACTIVE' AND u.school_id IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM parent_links l WHERE l.parent_id = p.id AND l.student_id = s.id
                  )
                ORDER BY u.id, p.id, s.id
                LIMIT 1
                """
            )
        ).mappings().first()
        if found is None:
            pytest.skip("needs a school with an admin, a parent and an unlinked student")
        found = dict(found)
    yield {**found, "engine": engine}
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM parent_links WHERE parent_id = :p AND student_id = :s"),
            {"p": found["parent_id"], "s": found["student_id"]},
        )
    engine.dispose()


def test_create_and_list_parent_links(client, env):
    claims = {"sub": str(env["admin_id"]), "role": "PRINCIPAL", "school_id": env["school_id"], "user_type": "TENANT"}
    headers = {"Authorization": "Bearer " + create_access_token(claims)}

    created = client.post(
        "/api/v1/admission/parent-links",
        headers=headers,
        json={"parent_id": env["parent_id"], "student_id": env["student_id"], "relationship": "mother"},
    )
    assert created.status_code in (200, 201), created.text
    assert created.json()["relationship"] == "MOTHER"

    listing = client.get("/api/v1/admission/parent-links", headers=headers)
    assert listing.status_code == 200, listing.text
    row = next(
        item for item in listing.json()
        if item["parent_id"] == env["parent_id"] and item["student_id"] == env["student_id"]
    )
    assert row["relationship"] == "MOTHER"
