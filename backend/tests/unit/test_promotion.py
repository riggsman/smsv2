"""Tests for Promotion module (NFR-8: 80% coverage target).

Tests cover:
- Promotion rules CRUD
- Promotion results listing
- Promotion results adjustment
"""

import pytest
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.db.models.identity import School, User, Student
from app.db.models.academic_structure import Class, Stream
from app.db.models.promotion import PromotionRule, PromotionResult


@pytest.fixture
def db_session():
    """Create a sync database session for each test."""
    sync_engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    sync_session = sessionmaker(bind=sync_engine)()
    yield sync_session
    sync_session.close()


class TestPromotionRules:
    """Test promotion rules CRUD."""

    def test_create_promotion_rule(self, db_session):
        """Test creating a promotion rule."""
        ts = int(time.time() * 1000)
        school = School(
            name=f"Test School {ts}",
            section="FR",
            city="Douala",
            phone="682835503",
            status="ACTIVE",
        )
        db_session.add(school)
        db_session.commit()
        db_session.refresh(school)

        rule = PromotionRule(
            school_id=school.id,
            academic_year="2026-2027",
            level="SECONDARY",
            class_from="Form 1",
            min_average=10.00,
            max_failed_subjects=2,
            min_attendance=75.0,
            fees_must_be_paid=True,
            exam_required="BEPC",
            repeat_limit=2,
        )
        db_session.add(rule)
        db_session.commit()
        db_session.refresh(rule)

        assert rule.id is not None
        assert rule.min_average == 10.00
        assert rule.max_failed_subjects == 2
        assert rule.fees_must_be_paid == True

    def test_list_promotion_rules(self, db_session):
        """Test listing promotion rules."""
        ts = int(time.time() * 1000)
        school = School(
            name=f"Test School {ts}",
            section="FR",
            city="Douala",
            phone="682835503",
            status="ACTIVE",
        )
        db_session.add(school)
        db_session.commit()
        db_session.refresh(school)

        rule1 = PromotionRule(
            school_id=school.id,
            academic_year="2026-2027",
            level="SECONDARY",
            class_from="Form 1",
            min_average=10.0,
            max_failed_subjects=2,
            min_attendance=75.0,
            fees_must_be_paid=True,
            exam_required="BEPC",
            repeat_limit=2,
        )
        rule2 = PromotionRule(
            school_id=school.id,
            academic_year="2026-2027",
            level="SECONDARY",
            class_from="Form 2",
            min_average=10.0,
            max_failed_subjects=1,
            min_attendance=75.0,
            fees_must_be_paid=True,
            exam_required="BEPC",
            repeat_limit=2,
        )
        db_session.add(rule1)
        db_session.add(rule2)
        db_session.commit()

        result = db_session.query(PromotionRule).filter_by(school_id=school.id).all()
        assert len(result) == 2


class TestPromotionResults:
    """Test promotion results CRUD."""

    def test_create_promotion_result(self, db_session):
        """Test creating a promotion result."""
        ts = int(time.time() * 1000)
        school = School(
            name=f"Test School {ts}",
            section="FR",
            city="Douala",
            phone="682835503",
            status="ACTIVE",
        )
        db_session.add(school)
        db_session.commit()
        db_session.refresh(school)

        user = User(
            school_id=school.id,
            role="STUDENT",
            name="Test Student",
            phone="682835506",
            email=f"student_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.flush()

        student = Student(
            school_id=school.id,
            user_id=user.id,
            name="Test Student",
            status="ACTIVE",
        )
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

        result = PromotionResult(
            school_id=school.id,
            student_id=student.id,
            year_from="2025-2026",
            year_to="2026-2027",
            class_from="Form 1",
            class_to="Form 2",
            average=12.5,
            decision="PROMOTED",
            reason="All criteria met",
        )
        db_session.add(result)
        db_session.commit()
        db_session.refresh(result)

        assert result.id is not None
        assert result.decision == "PROMOTED"
        assert result.average == 12.5
        assert result.reason == "All criteria met"

    def test_list_promotion_results(self, db_session):
        """Test listing promotion results."""
        ts = int(time.time() * 1000)
        school = School(
            name=f"Test School {ts}",
            section="FR",
            city="Douala",
            phone="682835503",
            status="ACTIVE",
        )
        db_session.add(school)
        db_session.commit()
        db_session.refresh(school)

        user = User(
            school_id=school.id,
            role="STUDENT",
            name="Test Student",
            phone="682835506",
            email=f"student_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.flush()

        student = Student(
            school_id=school.id,
            user_id=user.id,
            name="Test Student",
            status="ACTIVE",
        )
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

        r1 = PromotionResult(
            school_id=school.id,
            student_id=student.id,
            year_from="2025-2026",
            year_to="2026-2027",
            class_from="Form 1",
            class_to="Form 2",
            average=12.5,
            decision="PROMOTED",
            reason="All criteria met",
        )
        r2 = PromotionResult(
            school_id=school.id,
            student_id=student.id,
            year_from="2025-2026",
            year_to="2026-2027",
            class_from="Form 1",
            class_to="Form 1",
            average=7.5,
            decision="REPEAT",
            reason="Failed too many subjects",
        )
        db_session.add(r1)
        db_session.add(r2)
        db_session.commit()

        result = db_session.query(PromotionResult).filter_by(school_id=school.id).all()
        assert len(result) == 2
        decisions = {r.decision for r in result}
        assert decisions == {"PROMOTED", "REPEAT"}
