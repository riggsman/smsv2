"""Tests for Fees & Payments module (NFR-8: 80% coverage target).

Tests database operations directly using sync SQLAlchemy session.
No FastAPI TestClient needed - avoids async event loop issues on Windows.
"""

import pytest
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.db.models.identity import School, User, Student, Teacher
from app.db.models.academic_structure import Class, Stream, Subject
from app.db.models.fees import FeeStructure, Invoice, Payment


@pytest.fixture
def db_session():
    """Create a sync database session for each test."""
    sync_engine = create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))
    sync_session = sessionmaker(bind=sync_engine)()
    yield sync_session
    sync_session.close()


class TestFeeStructures:
    """Test fee structure CRUD operations."""

    def test_create_fee_structure(self, db_session):
        """Test creating a fee structure."""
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

        fs = FeeStructure(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            fee_type="TUITION",
            amount=150000,
            description="Annual tuition fee",
        )
        db_session.add(fs)
        db_session.commit()
        db_session.refresh(fs)

        assert fs.id is not None
        assert fs.fee_type == "TUITION"
        assert fs.amount == 150000
        assert fs.class_id == cls.id

    def test_list_fee_structures(self, db_session):
        """Test listing fee structures."""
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

        fs1 = FeeStructure(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            fee_type="TUITION",
            amount=150000,
        )
        fs2 = FeeStructure(
            school_id=school.id,
            academic_year="2026-2027",
            class_id=cls.id,
            fee_type="REGISTRATION",
            amount=50000,
        )
        db_session.add(fs1)
        db_session.add(fs2)
        db_session.commit()

        result = db_session.query(FeeStructure).filter_by(school_id=school.id).all()
        assert len(result) == 2
        fee_types = {fs.fee_type for fs in result}
        assert fee_types == {"TUITION", "REGISTRATION"}


class TestInvoices:
    """Test invoice CRUD operations."""

    def test_create_invoice(self, db_session):
        """Test creating an invoice."""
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

        invoice = Invoice(
            school_id=school.id,
            student_id=student.id,
            academic_year="2026-2027",
            total_amount=290000,
            paid_amount=0,
            balance=290000,
            status="UNPAID",
        )
        db_session.add(invoice)
        db_session.commit()
        db_session.refresh(invoice)

        assert invoice.id is not None
        assert invoice.total_amount == 290000
        assert invoice.balance == 290000
        assert invoice.status == "UNPAID"

    def test_update_invoice_payment(self, db_session):
        """Test updating invoice payment amount."""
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
            phone="682835507",
            email=f"student3_{ts}@testschool.cm",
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

        invoice = Invoice(
            school_id=school.id,
            student_id=student.id,
            academic_year="2026-2027",
            total_amount=100000,
            paid_amount=0,
            balance=100000,
            status="UNPAID",
        )
        db_session.add(invoice)
        db_session.commit()
        db_session.refresh(invoice)

        invoice.paid_amount = 50000
        invoice.balance = 50000
        invoice.status = "PARTIAL"
        db_session.commit()
        db_session.refresh(invoice)

        assert invoice.paid_amount == 50000
        assert invoice.balance == 50000
        assert invoice.status == "PARTIAL"


class TestCashPayment:
    """Test cash payment operations."""

    def test_create_cash_payment(self, db_session):
        """Test recording a cash payment."""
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
            role="BURSAR",
            name="Bursar User",
            phone="682835507",
            email=f"bursar_{ts}@testschool.cm",
            password_hash=hash_password("password123"),
            status="ACTIVE",
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        student = Student(
            school_id=school.id,
            user_id=user.id,
            name="Test Student",
            status="ACTIVE",
        )
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

        invoice = Invoice(
            school_id=school.id,
            student_id=student.id,
            academic_year="2026-2027",
            total_amount=100000,
            paid_amount=0,
            balance=100000,
            status="UNPAID",
        )
        db_session.add(invoice)
        db_session.commit()
        db_session.refresh(invoice)

        payment = Payment(
            school_id=school.id,
            invoice_id=invoice.id,
            student_id=student.id,
            amount=50000,
            method="CASH",
            status="CONFIRMED",
            created_by=user.id,
        )
        db_session.add(payment)
        db_session.commit()
        db_session.refresh(payment)

        assert payment.id is not None
        assert payment.amount == 50000
        assert payment.method == "CASH"
        assert payment.status == "CONFIRMED"
        assert payment.invoice_id == invoice.id
