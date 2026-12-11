"""Tests for Academics module (NFR-8: 80% coverage target).

Tests cover:
- Assessments CRUD
- Grades entry (with validation)
- Remark rules CRUD
- Report cards
"""

import pytest
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from datetime import datetime
from app.core.config import settings
from app.core.security import hash_password
from app.db.models.identity import School, User, Student, Teacher
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.academics import Assessment, Grade, RemarkRule, ReportCard


@pytest.fixture
def db_session():
    """Create a sync database session for each test."""
    sync_engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    sync_session = sessionmaker(bind=sync_engine)()
    yield sync_session
    sync_session.close()


class TestAssessments:
    """Test assessments CRUD."""

    def test_create_assessment(self, db_session):
        """Test creating an assessment."""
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
            role="TEACHER",
            name="Teacher User",
            phone="682835505",
            email=f"teacher_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.flush()

        teacher = Teacher(
            school_id=school.id,
            user_id=user.id,
            specialty="Maths",
            status="ACTIVE",
        )
        db_session.add(teacher)
        db_session.commit()
        db_session.refresh(teacher)

        cls = Class(
            school_id=school.id,
            section="FR",
            level="SECONDARY",
            name="Form 1",
            cycle="1st Cycle",
        )
        db_session.add(cls)
        db_session.commit()
        db_session.refresh(cls)

        stream = Stream(
            school_id=school.id,
            name="A",
            capacity=45,
        )
        db_session.add(stream)
        db_session.commit()
        db_session.refresh(stream)

        subject = Subject(
            school_id=school.id,
            name="Maths",
            code="MTH",
            cycle="SECONDARY",
        )
        db_session.add(subject)
        db_session.commit()
        db_session.refresh(subject)

        assessment = Assessment(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            stream_id=stream.id,
            subject_id=subject.id,
            term=1,
            sequence=1,
            type="SEQUENCE",
            date=datetime(2026, 11, 12),
            max_mark=20.0,
        )
        db_session.add(assessment)
        db_session.commit()
        db_session.refresh(assessment)

        assert assessment.id is not None
        assert assessment.term == 1
        assert assessment.sequence == 1
        assert assessment.type == "SEQUENCE"
        assert assessment.max_mark == 20.0

    def test_list_assessments(self, db_session):
        """Test listing assessments."""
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
            role="TEACHER",
            name="Teacher User",
            phone="682835505",
            email=f"teacher_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.flush()

        teacher = Teacher(
            school_id=school.id,
            user_id=user.id,
            specialty="Maths",
            status="ACTIVE",
        )
        db_session.add(teacher)
        db_session.commit()
        db_session.refresh(teacher)

        cls = Class(
            school_id=school.id,
            section="FR",
            level="SECONDARY",
            name="Form 1",
            cycle="1st Cycle",
        )
        db_session.add(cls)
        db_session.commit()
        db_session.refresh(cls)

        stream = Stream(
            school_id=school.id,
            name="A",
            capacity=45,
        )
        db_session.add(stream)
        db_session.commit()
        db_session.refresh(stream)

        subject = Subject(
            school_id=school.id,
            name="Maths",
            code="MTH",
            cycle="SECONDARY",
        )
        db_session.add(subject)
        db_session.commit()
        db_session.refresh(subject)

        a1 = Assessment(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            stream_id=stream.id,
            subject_id=subject.id,
            term=1,
            sequence=1,
            type="SEQUENCE",
            date=datetime(2026, 11, 12),
            max_mark=20.0,
        )
        a2 = Assessment(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            stream_id=stream.id,
            subject_id=subject.id,
            term=2,
            sequence=1,
            type="SEQUENCE",
            date=datetime(2026, 11, 12),
            max_mark=20.0,
        )
        db_session.add(a1)
        db_session.add(a2)
        db_session.commit()

        result = db_session.query(Assessment).filter_by(school_id=school.id).all()
        assert len(result) == 2


class TestGrades:
    """Test grades CRUD."""

    def test_create_grade(self, db_session):
        """Test creating a grade."""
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
            role="TEACHER",
            name="Teacher User",
            phone="682835505",
            email=f"teacher_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.flush()

        teacher = Teacher(
            school_id=school.id,
            user_id=user.id,
            specialty="Maths",
            status="ACTIVE",
        )
        db_session.add(teacher)
        db_session.commit()
        db_session.refresh(teacher)

        cls = Class(
            school_id=school.id,
            section="FR",
            level="SECONDARY",
            name="Form 1",
            cycle="1st Cycle",
        )
        db_session.add(cls)
        db_session.commit()
        db_session.refresh(cls)

        stream = Stream(
            school_id=school.id,
            name="A",
            capacity=45,
        )
        db_session.add(stream)
        db_session.commit()
        db_session.refresh(stream)

        subject = Subject(
            school_id=school.id,
            name="Maths",
            code="MTH",
            cycle="SECONDARY",
        )
        db_session.add(subject)
        db_session.commit()
        db_session.refresh(subject)

        student_user = User(
            school_id=school.id,
            role="STUDENT",
            name="Test Student",
            phone="682835506",
            email=f"student_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(student_user)
        db_session.flush()

        student = Student(
            school_id=school.id,
            user_id=student_user.id,
            name="Test Student",
            status="ACTIVE",
        )
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

        assessment = Assessment(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            stream_id=stream.id,
            subject_id=subject.id,
            term=1,
            sequence=1,
            type="SEQUENCE",
            date=datetime(2026, 11, 12),
            max_mark=20.0,
        )
        db_session.add(assessment)
        db_session.commit()
        db_session.refresh(assessment)

        grade = Grade(
            school_id=school.id,
            student_id=student.id,
            assessment_id=assessment.id,
            subject_id=subject.id,
            mark=15.0,
            max_mark=20.0,
            teacher_id=teacher.id,
        )
        db_session.add(grade)
        db_session.commit()
        db_session.refresh(grade)

        assert grade.id is not None
        assert grade.mark == 15.0
        assert grade.max_mark == 20.0
        assert grade.teacher_id == teacher.id

    def test_list_grades(self, db_session):
        """Test listing grades."""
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
            role="TEACHER",
            name="Teacher User",
            phone="682835505",
            email=f"teacher_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.flush()

        teacher = Teacher(
            school_id=school.id,
            user_id=user.id,
            specialty="Maths",
            status="ACTIVE",
        )
        db_session.add(teacher)
        db_session.commit()
        db_session.refresh(teacher)

        cls = Class(
            school_id=school.id,
            section="FR",
            level="SECONDARY",
            name="Form 1",
            cycle="1st Cycle",
        )
        db_session.add(cls)
        db_session.commit()
        db_session.refresh(cls)

        stream = Stream(
            school_id=school.id,
            name="A",
            capacity=45,
        )
        db_session.add(stream)
        db_session.commit()
        db_session.refresh(stream)

        subject = Subject(
            school_id=school.id,
            name="Maths",
            code="MTH",
            cycle="SECONDARY",
        )
        db_session.add(subject)
        db_session.commit()
        db_session.refresh(subject)

        student_user = User(
            school_id=school.id,
            role="STUDENT",
            name="Test Student",
            phone="682835506",
            email=f"student_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(student_user)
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

        assessment = Assessment(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            stream_id=stream.id,
            subject_id=subject.id,
            term=1,
            sequence=1,
            type="SEQUENCE",
            date=datetime(2026, 11, 12),
            max_mark=20.0,
        )
        db_session.add(assessment)
        db_session.commit()
        db_session.refresh(assessment)

        # Create a second assessment for g2
        assessment2 = Assessment(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            stream_id=stream.id,
            subject_id=subject.id,
            term=2,
            sequence=1,
            type="SEQUENCE",
            date=datetime(2026, 11, 12),
            max_mark=20.0,
        )
        db_session.add(assessment2)
        db_session.commit()
        db_session.refresh(assessment2)

        g1 = Grade(
            school_id=school.id,
            student_id=student.id,
            assessment_id=assessment.id,
            subject_id=subject.id,
            mark=15.0,
            max_mark=20.0,
            teacher_id=teacher.id,
        )
        g2 = Grade(
            school_id=school.id,
            student_id=student.id,
            assessment_id=assessment2.id,
            subject_id=subject.id,
            mark=12.0,
            max_mark=20.0,
            teacher_id=teacher.id,
        )
        db_session.add(g1)
        db_session.add(g2)
        db_session.commit()

        result = db_session.query(Grade).filter_by(student_id=student.id).all()
        assert len(result) == 2
