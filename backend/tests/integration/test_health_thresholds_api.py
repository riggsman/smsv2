"""School health thresholds are stored per school and validated."""

import pytest
from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.security import create_access_token

URL = "/api/v1/institution/health/thresholds"


def _engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


@pytest.fixture
def env():
    engine = _engine()
    with engine.begin() as conn:
        found = conn.execute(text(
            """
            SELECT u.school_id, u.id AS admin_id, t.id AS teacher_id
            FROM users u JOIN users t ON t.school_id = u.school_id AND t.role = 'TEACHER' AND t.status = 'ACTIVE'
            WHERE u.role IN ('SCHOOL_ADMIN', 'PRINCIPAL') AND u.status = 'ACTIVE' ORDER BY u.id LIMIT 1
            """
        )).mappings().first()
        if found is None:
            pytest.skip("needs a school admin and a teacher")
        found = dict(found)
        saved = conn.execute(
            text("SELECT value FROM institution_settings WHERE school_id = :s AND key = 'health_thresholds'"),
            {"s": found["school_id"]},
        ).scalar()
    yield found
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM institution_settings WHERE school_id = :s AND key = 'health_thresholds'"),
                     {"s": found["school_id"]})
        if saved is not None:
            conn.execute(text("INSERT INTO institution_settings (school_id, key, value) VALUES (:s, 'health_thresholds', :v)"),
                         {"s": found["school_id"], "v": saved})
    engine.dispose()


def _h(user_id, role, school_id):
    return {"Authorization": "Bearer " + create_access_token(
        {"sub": str(user_id), "role": role, "school_id": school_id, "user_type": "TENANT"})}


def test_thresholds_round_trip(client, env):
    admin = _h(env["admin_id"], "SCHOOL_ADMIN", env["school_id"])
    teacher = _h(env["teacher_id"], "TEACHER", env["school_id"])
    client.put(f"{URL}?reset=true", headers=admin, json={})
    current = client.get(URL, headers=admin).json()
    assert current["customised"] is False and current["thresholds"]["collectionGood"] == 80

    body = {**current["thresholds"], "collectionGood": 75}
    saved = client.put(URL, headers=admin, json=body)
    assert saved.status_code == 200 and saved.json()["thresholds"]["collectionGood"] == 75
    assert client.get(URL, headers=admin).json()["customised"] is True

    assert client.put(URL, headers=admin, json={**body, "passWatch": 90, "passGood": 70}).status_code == 422
    assert client.put(URL, headers=admin, json={**body, "capacityAlert": 0}).status_code == 422
    assert client.get(URL, headers=teacher).status_code == 403
    assert client.put(URL, headers=teacher, json=body).status_code == 403

    reset = client.put(f"{URL}?reset=true", headers=admin, json={})
    assert reset.status_code == 200 and reset.json()["thresholds"]["collectionGood"] == 80
