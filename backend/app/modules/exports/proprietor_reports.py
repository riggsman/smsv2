"""Rows for the proprietor reports centre. Built in memory for one response."""

from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.academic_structure import Class, Stream, StreamAssignment, Subject
from app.db.models.academics import Assessment, Grade
from app.db.models.admission import StudentProfile
from app.db.models.enrollment import Enrollment
from app.db.models.fees import Invoice
from app.db.models.identity import InstitutionMembership, InstitutionType, School, Student, Teacher, User
from app.db.models.inventory import InventoryItem, InventoryPurchase, OperationalExpense
from app.db.models.teachers import TeacherAssignment

REPORTS = {
    "population",
    "gender",
    "staff",
    "classes",
    "class-performance",
    "subjects",
    "terms",
    "years",
    "admissions",
    "fees",
    "balances",
    "inventory",
    "expenditure",
    "summary",
}
FINANCE_REPORTS = {"fees", "balances", "inventory", "expenditure", "summary"}
STOCK = ["Teaching materials", "Office supplies", "Laboratory", "ICT", "Sports", "Maintenance supplies", "Cleaning"]
OPERATIONS = ["Staff salaries", "Utilities", "Maintenance", "Transportation", "Infrastructure", "Administrative expenses", "Other operations"]
PENDING = {"SUBMITTED", "PENDING", "AWAITING", "AWAITING_APPROVAL", "REVIEW"}
REJECTED = {"REJECTED", "DECLINED"}
ADMIN_ROLES = {"SCHOOL_ADMIN", "PRINCIPAL", "BURSAR", "INSTITUTION_ADMIN", "VICE_PRINCIPAL"}
EXCLUDED_STAFF = {"STUDENT", "PARENT", "PROPRIETOR"}
PASS_PERCENT = 50


def report_filename(report_id: str, year: Optional[str], file_format: str) -> str:
    label = year or "all-years"
    return f"{report_id}-{label}.{file_format}"


async def build_report(
    db: AsyncSession,
    school_id: int,
    report_id: str,
    year: Optional[str],
    term: Optional[int],
) -> tuple[str, list[str], list[list]]:
    if report_id not in REPORTS:
        raise HTTPException(status_code=404, detail="Report not found")
    students = await _students(db, school_id)
    if report_id == "population":
        return _population(students, year)
    if report_id == "gender":
        return _gender(students, year)
    if report_id == "staff":
        return await _staff(db, school_id, year)
    if report_id == "classes":
        return await _classes(db, school_id, students, year)
    if report_id == "admissions":
        return _admissions(students)
    if report_id in {"class-performance", "subjects", "terms", "years"}:
        return await _academics(db, school_id, report_id, year, term)
    return await _finance(db, school_id, report_id, year)


def _in_year(record_year: Optional[str], year: Optional[str]) -> bool:
    return year is None or record_year == year


def _gender_of(value: Optional[str]) -> str:
    gender = (value or "").upper()
    if gender in {"M", "MALE"}:
        return "male"
    if gender in {"F", "FEMALE"}:
        return "female"
    return "other"


def _app(student: dict) -> str:
    return (student["application_status"] or "").upper()


def _enrolled(student: dict) -> bool:
    return student["status"] == "ACTIVE" and _app(student) not in PENDING and _app(student) not in REJECTED


def _pending(student: dict) -> bool:
    return _app(student) in PENDING


def _rejected(student: dict) -> bool:
    return _app(student) in REJECTED


def _is_new(student: dict) -> bool:
    text = student["academic_year"] or ""
    digits = "".join(ch for ch in text if ch.isdigit())[:4]
    created = student["created_at"]
    if len(digits) != 4 or created is None:
        return False
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    start = datetime(int(digits), 9, 1, tzinfo=timezone.utc)
    return created >= start


def _pct(value: Optional[float], digits: int = 0) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}%"


def _rate(part: float, whole: float) -> Optional[float]:
    if not whole:
        return None
    return (part / whole) * 100


async def _students(db: AsyncSession, school_id: int) -> list[dict]:
    rows = (
        await db.execute(
            select(Student, StudentProfile, Class, Stream, Enrollment)
            .outerjoin(StudentProfile, StudentProfile.student_id == Student.id)
            .outerjoin(Enrollment, and_(Enrollment.student_id == Student.id, Enrollment.status == "ACTIVE"))
            .outerjoin(Class, Class.id == Enrollment.class_id)
            .outerjoin(Stream, Stream.id == Enrollment.stream_id)
            .where(Student.school_id == school_id)
        )
    ).all()
    return [
        {
            "id": student.id,
            "name": student.name,
            "gender": student.gender,
            "status": student.status,
            "created_at": student.created_at,
            "application_status": profile.application_status if profile else None,
            "class_name": class_obj.name if class_obj else None,
            "class_id": class_obj.id if class_obj else None,
            "stream_name": stream.name if stream else None,
            "academic_year": enrollment.academic_year if enrollment else None,
        }
        for student, profile, class_obj, stream, enrollment in rows
    ]


def _population(students: list[dict], year: Optional[str]) -> tuple[str, list[str], list[list]]:
    rows = [student for student in students if _in_year(student["academic_year"], year)]
    enrolled = [student for student in rows if _enrolled(student)]
    male = sum(1 for student in enrolled if _gender_of(student["gender"]) == "male")
    female = sum(1 for student in enrolled if _gender_of(student["gender"]) == "female")
    other = len(enrolled) - male - female
    newcomers = sum(1 for student in enrolled if _is_new(student))
    label = year or "All years"
    body = [
        ["Academic year", label],
        ["Metric", "Count"],
        ["Enrolled", len(enrolled)],
        ["Male enrolled", male],
        ["Female enrolled", female],
        ["Other / unrecorded gender", other],
        ["New admissions", newcomers],
        ["Returning", len(enrolled) - newcomers],
        ["Pending approval", sum(1 for student in rows if _pending(student))],
        ["Inactive", sum(1 for student in rows if student["status"] == "INACTIVE")],
        ["Transferred", sum(1 for student in rows if student["status"] == "TRANSFERRED")],
        ["Graduated", sum(1 for student in rows if student["status"] == "GRADUATED")],
    ]
    return "Student population", ["Field", "Value"], body


def _gender(students: list[dict], year: Optional[str]) -> tuple[str, list[str], list[list]]:
    enrolled = [student for student in students if _in_year(student["academic_year"], year) and _enrolled(student)]
    male = sum(1 for student in enrolled if _gender_of(student["gender"]) == "male")
    female = sum(1 for student in enrolled if _gender_of(student["gender"]) == "female")
    other = len(enrolled) - male - female
    total = len(enrolled)
    return "Male and female distribution", ["Group", "Count", "Share"], [
        ["Male", male, _pct(_rate(male, total))],
        ["Female", female, _pct(_rate(female, total))],
        ["Other or not recorded", other, _pct(_rate(other, total))],
    ]


def _admissions(students: list[dict]) -> tuple[str, list[str], list[list]]:
    counts: dict[str, int] = defaultdict(int)
    for student in students:
        if student["academic_year"] and not _rejected(student):
            counts[student["academic_year"]] += 1
    ordered = sorted(counts.items())
    body = []
    previous = None
    for year, count in ordered:
        change = "" if previous is None else count - previous
        body.append([year, count, change])
        previous = count
    return "Admissions per academic year", ["Academic year", "Students", "Change from previous year"], body


async def _staff(db: AsyncSession, school_id: int, year: Optional[str]) -> tuple[str, list[str], list[list]]:
    memberships = (
        await db.execute(
            select(InstitutionMembership, User)
            .join(User, User.id == InstitutionMembership.user_id)
            .where(InstitutionMembership.school_id == school_id)
        )
    ).all()
    teachers = (await db.scalars(select(Teacher).where(Teacher.school_id == school_id))).all()
    classes = {item.id: item.name for item in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}
    subjects = {item.id: item.name for item in (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()}
    people: dict[int, dict] = {}
    for membership, user in memberships:
        if user.role in EXCLUDED_STAFF:
            continue
        people[user.id] = {
            "name": user.name,
            "staff_id": f"USR-{user.id}",
            "category": "Administrative" if user.role in ADMIN_ROLES else "Support",
            "role": user.role,
            "status": membership.status,
            "specialty": "",
            "phone": user.phone or "",
            "email": user.email or "",
            "teacher_id": None,
            "classes": "—",
            "subjects": "—",
        }
    users = {
        user.id: user
        for user in (
            await db.scalars(select(User).where(User.id.in_([teacher.user_id for teacher in teachers] or [-1])))
        ).all()
    }
    for teacher in teachers:
        user = users.get(teacher.user_id)
        row = people.get(teacher.user_id) or {"role": "TEACHER", "phone": "", "email": ""}
        row.update({
            "name": (user.name if user else None) or row.get("name") or f"Teacher {teacher.id}",
            "staff_id": f"TCH-{teacher.id}",
            "category": "Teaching",
            "role": row.get("role") or "TEACHER",
            "status": teacher.status,
            "specialty": teacher.specialty or "",
            "phone": teacher.phone or (user.phone if user else "") or row.get("phone") or "",
            "email": teacher.email or (user.email if user else "") or row.get("email") or "",
            "teacher_id": teacher.id,
            "classes": "—",
            "subjects": "—",
        })
        people[teacher.user_id] = row
    assignment_stmt = select(TeacherAssignment).where(TeacherAssignment.school_id == school_id)
    if year:
        assignment_stmt = assignment_stmt.where(TeacherAssignment.academic_year == year)
    class_names: dict[int, set[str]] = defaultdict(set)
    subject_names: dict[int, set[str]] = defaultdict(set)
    for item in (await db.scalars(assignment_stmt)).all():
        class_names[item.teacher_id].add(classes.get(item.class_id) or f"Class {item.class_id}")
        subject_names[item.teacher_id].add(subjects.get(item.subject_id) or f"Subject {item.subject_id}")
    body = []
    for row in sorted(people.values(), key=lambda item: item["name"].lower()):
        teacher_id = row.get("teacher_id")
        if teacher_id is not None:
            names = sorted(class_names.get(teacher_id) or [])
            subject_list = sorted(subject_names.get(teacher_id) or [])
            row["classes"] = ", ".join(names) if names else "—"
            row["subjects"] = ", ".join(subject_list) if subject_list else "—"
        body.append([
            row["name"],
            row["staff_id"],
            row["category"],
            _role(row["role"]),
            row["status"],
            row["specialty"],
            row["phone"],
            row["email"],
            row["classes"],
            row["subjects"],
        ])
    return "Staff directory", ["Name", "Staff ID", "Category", "Role", "Status", "Specialty", "Phone", "Email", "Classes", "Subjects"], body


def _role(role: str) -> str:
    return " ".join(part[:1] + part[1:].lower() for part in (role or "").split("_") if part)


async def _classes(db: AsyncSession, school_id: int, students: list[dict], year: Optional[str]) -> tuple[str, list[str], list[list]]:
    buckets: dict[str, dict] = {}
    for student in students:
        if not _in_year(student["academic_year"], year) or not _enrolled(student):
            continue
        name = student["class_name"] or "Unassigned"
        bucket = buckets.setdefault(name, {"male": 0, "female": 0, "other": 0, "total": 0, "streams": set(), "class_id": student["class_id"]})
        bucket[_gender_of(student["gender"])] += 1
        bucket["total"] += 1
        if student["stream_name"]:
            bucket["streams"].add(student["stream_name"])
    class_ids = {item.id: item for item in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}
    by_name = {item.name: item for item in class_ids.values()}
    capacities = {item.id: item.capacity or 0 for item in (await db.scalars(select(Stream).where(Stream.school_id == school_id))).all()}
    assignment_stmt = select(StreamAssignment).where(StreamAssignment.school_id == school_id)
    if year:
        assignment_stmt = assignment_stmt.where(StreamAssignment.academic_year == year)
    assigned: dict[int, set[int]] = defaultdict(set)
    for item in (await db.scalars(assignment_stmt)).all():
        assigned[item.class_id].add(item.stream_id)
    body = []
    for name, bucket in sorted(buckets.items(), key=lambda item: (-item[1]["total"], item[0])):
        cls = by_name.get(name)
        stream_ids = assigned.get(cls.id, set()) if cls else set()
        capacity = sum(capacities.get(stream_id, 0) for stream_id in stream_ids) if stream_ids else None
        body.append([
            name,
            bucket["male"],
            bucket["female"],
            bucket["other"],
            bucket["total"],
            max(len(bucket["streams"]), len(stream_ids)),
            capacity if capacity is not None else "",
            _pct(_rate(bucket["total"], capacity or 0)) if capacity else "—",
        ])
    return "Population per class", ["Class", "Male", "Female", "Other", "Total", "Streams", "Capacity", "Utilisation"], body


async def _academics(db: AsyncSession, school_id: int, report_id: str, year: Optional[str], term: Optional[int]):
    school = await db.get(School, school_id)
    kind = await db.get(InstitutionType, school.institution_type_id) if school and school.institution_type_id else None
    semesters = (kind.code if kind else "") in {"UNIVERSITY", "HIGHER_EDUCATION"}
    classes = {item.id: item.name for item in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}
    subjects = {item.id: item.name for item in (await db.scalars(select(Subject).where(Subject.school_id == school_id))).all()}
    scores = await _scores(db, school_id)
    if report_id == "class-performance":
        chosen = [score for score in scores if _in_year(score["year"], year) and (term is None or score["term"] == term)]
        grouped: dict[int, list] = defaultdict(list)
        for score in chosen:
            grouped[score["class_id"]].append(score)
        body = []
        for class_id, rows in sorted(grouped.items(), key=lambda item: -(_student_summary(item[1])["average"] or -1)):
            summary = _student_summary(rows)
            body.append([
                classes.get(class_id) or f"Class {class_id}",
                _pct(summary["average"]),
                _pct(summary["pass_rate"]),
                _pct(summary["fail_rate"]),
                _pct(summary["highest"]),
                _pct(summary["lowest"]),
                summary["passed"],
                summary["failed"],
            ])
        return "Academic performance per class", ["Class", "Average", "Pass rate", "Failure rate", "Highest", "Lowest", "Passed", "Failed"], body
    if report_id == "subjects":
        chosen = [score for score in scores if _in_year(score["year"], year) and (term is None or score["term"] == term)]
        grouped = defaultdict(list)
        for score in chosen:
            grouped[score["subject_id"]].append(score)
        body = []
        ranked = sorted(grouped.items(), key=lambda item: -(sum(row["percent"] for row in item[1]) / len(item[1])))
        for subject_id, rows in ranked:
            passed = sum(1 for row in rows if row["percent"] >= PASS_PERCENT)
            body.append([
                subjects.get(subject_id) or f"Subject {subject_id}",
                _pct(_rate(sum(row["percent"] for row in rows), len(rows))),
                _pct(_rate(passed, len(rows))),
                _pct(_rate(len(rows) - passed, len(rows))),
                len(rows),
            ])
        return "Subject performance", ["Subject", "Average", "Pass rate", "Failure rate", "Scores"], body
    if report_id == "terms":
        chosen = [score for score in scores if _in_year(score["year"], year) and (term is None or score["term"] == term)]
        by_term: dict[int, list[float]] = defaultdict(list)
        for score in chosen:
            by_term[score["term"]].append(score["percent"])
        labels = (["", "First semester", "Second semester"] if semesters else ["", "First term", "Second term", "Third term"])
        periods = [1, 2] if semesters else [1, 2, 3]
        body = []
        for period in periods:
            values = by_term.get(period) or []
            average = sum(values) / len(values) if values else None
            body.append([labels[period], _pct(average)])
        return "Termly academic performance", ["Term", "Average"], body
    years = sorted({score["year"] for score in scores if score["year"]})
    body = []
    for item_year in years:
        summary = _student_summary([score for score in scores if score["year"] == item_year])
        body.append([item_year, _pct(summary["average"]), _pct(summary["pass_rate"])])
    return "Year-on-year academic comparison", ["Academic year", "Average", "Pass rate"], body


async def _scores(db: AsyncSession, school_id: int) -> list[dict]:
    rows = (
        await db.execute(
            select(Grade, Assessment)
            .join(Assessment, Assessment.id == Grade.assessment_id)
            .where(Grade.school_id == school_id, Grade.approval_status == "APPROVED", Grade.max_mark > 0)
        )
    ).all()
    return [
        {
            "student_id": grade.student_id,
            "subject_id": grade.subject_id,
            "class_id": assessment.class_id,
            "term": assessment.term,
            "year": assessment.academic_year,
            "percent": (grade.mark / grade.max_mark) * 100,
        }
        for grade, assessment in rows
    ]


def _student_summary(scores: list[dict]) -> dict:
    grouped: dict[int, list[float]] = defaultdict(list)
    for score in scores:
        grouped[score["student_id"]].append(score["percent"])
    averages = [sum(values) / len(values) for values in grouped.values() if values]
    passed = sum(1 for value in averages if value >= PASS_PERCENT)
    return {
        "passed": passed,
        "failed": len(averages) - passed,
        "pass_rate": _rate(passed, len(averages)),
        "fail_rate": _rate(len(averages) - passed, len(averages)),
        "average": (sum(score["percent"] for score in scores) / len(scores)) if scores else None,
        "highest": max(averages) if averages else None,
        "lowest": min(averages) if averages else None,
    }


async def _finance(db: AsyncSession, school_id: int, report_id: str, year: Optional[str]):
    stmt = select(Invoice).where(Invoice.school_id == school_id, Invoice.owner_type == "STUDENT")
    if year:
        stmt = stmt.where(Invoice.academic_year == year)
    invoices = (await db.scalars(stmt)).all()
    expected = sum(item.total_amount or 0 for item in invoices)
    collected = sum(item.paid_amount or 0 for item in invoices)
    outstanding = sum(item.balance or 0 for item in invoices)
    if report_id == "balances":
        students = {student.id: student for student in (await db.scalars(select(Student).where(Student.school_id == school_id))).all()}
        classes = {item.id: item.name for item in (await db.scalars(select(Class).where(Class.school_id == school_id))).all()}
        enrollments = (
            await db.scalars(
                select(Enrollment).where(Enrollment.school_id == school_id, Enrollment.status == "ACTIVE")
            )
        ).all()
        class_for = {(item.student_id, item.academic_year): classes.get(item.class_id, "") for item in enrollments}
        totals: dict[int, dict] = {}
        for invoice in invoices:
            if invoice.student_id is None:
                continue
            bucket = totals.setdefault(invoice.student_id, {"expected": 0, "collected": 0, "outstanding": 0, "year": invoice.academic_year})
            bucket["expected"] += invoice.total_amount or 0
            bucket["collected"] += invoice.paid_amount or 0
            bucket["outstanding"] += invoice.balance or 0
        body = []
        for student_id, bucket in sorted(totals.items(), key=lambda item: -item[1]["outstanding"]):
            if bucket["outstanding"] <= 0:
                continue
            student = students.get(student_id)
            status = "Outstanding"
            if bucket["expected"] > 0 and bucket["outstanding"] <= 0:
                status = "Fully paid"
            elif bucket["collected"] > 0 and bucket["outstanding"] > 0:
                status = "Partial"
            body.append([
                student.name if student else f"Student {student_id}",
                class_for.get((student_id, bucket["year"]), ""),
                bucket["expected"],
                bucket["collected"],
                bucket["outstanding"],
                status,
            ])
        return "Outstanding fees", ["Student", "Class", "Expected", "Collected", "Outstanding", "Status"], body
    people: dict[int, dict] = {}
    for invoice in invoices:
        if invoice.student_id is None:
            continue
        bucket = people.setdefault(invoice.student_id, {"expected": 0, "collected": 0, "outstanding": 0})
        bucket["expected"] += invoice.total_amount or 0
        bucket["collected"] += invoice.paid_amount or 0
        bucket["outstanding"] += invoice.balance or 0
    fully_paid = partial = with_balance = 0
    for bucket in people.values():
        if bucket["expected"] > 0 and bucket["outstanding"] <= 0:
            fully_paid += 1
        elif bucket["collected"] > 0 and bucket["outstanding"] > 0:
            partial += 1
            with_balance += 1
        elif bucket["outstanding"] > 0:
            with_balance += 1
    purchases, expenses, tracked = await _spending(db, school_id, year)
    if report_id == "fees":
        return "Fee collection", ["Metric", "FCFA"], [
            ["Expected", expected],
            ["Collected", collected],
            ["Outstanding", outstanding],
            ["Collection rate", _pct(_rate(collected, expected), 1)],
            ["Fully paid students", fully_paid],
            ["Partially paid students", partial],
            ["Students with a balance", with_balance],
        ]
    if report_id == "inventory":
        if not tracked:
            return "Inventory expenditure", ["Category", "Amount", "Status"], [[category, "", "Not tracked"] for category in STOCK]
        total = sum(amount for _category, amount in purchases)
        return "Inventory expenditure", ["Category", "Amount", "Share"], [
            *[[category, amount, _pct(_rate(amount, total), 1)] for category, amount in purchases],
            ["Total approved purchases", total, ""],
        ]
    if report_id == "expenditure":
        if not tracked:
            return "General expenditure", ["Category", "Amount", "Status"], [[category, "", "Not tracked"] for category in OPERATIONS]
        return "General expenditure", ["Category", "Amount", "Status"], [
            *[[category, amount, status] for category, amount, status in expenses],
            ["Total operational expenditure", sum(amount for _category, amount, status in expenses if status == "Approved"), ""],
        ]
    purchase_total = sum(amount for _category, amount in purchases) if tracked else None
    expense_total = sum(amount for _category, amount, status in expenses if status == "Approved") if tracked else None
    net = None if purchase_total is None or expense_total is None else collected - purchase_total - expense_total
    return "Annual financial summary", ["Metric", "FCFA", "Note"], [
        ["Expected fees", expected, "Invoiced amount after the fee schedule"],
        ["Revenue collected", collected, "Cash recorded on invoices"],
        ["Outstanding fees", outstanding, "Not cash available"],
        ["Inventory expenditure", purchase_total if tracked else "", "Approved purchases" if tracked else "Not tracked"],
        ["Operational expenditure", expense_total if tracked else "", "Approved operating costs" if tracked else "Not tracked"],
        ["Net operating position", net if tracked else "", "Collected fees minus approved expenditure" if tracked else "Cannot be calculated until expenditure is recorded"],
    ]


async def _spending(db: AsyncSession, school_id: int, year: Optional[str]):
    items = (await db.scalars(select(InventoryItem).where(InventoryItem.school_id == school_id))).all()
    purchase_stmt = (
        select(InventoryPurchase, InventoryItem)
        .join(InventoryItem, InventoryItem.id == InventoryPurchase.item_id)
        .where(InventoryPurchase.school_id == school_id)
    )
    expense_stmt = select(OperationalExpense).where(OperationalExpense.school_id == school_id)
    if year:
        purchase_stmt = purchase_stmt.where(InventoryPurchase.academic_year == year)
        expense_stmt = expense_stmt.where(OperationalExpense.academic_year == year)
    purchase_rows = (await db.execute(purchase_stmt)).all()
    expense_rows = (await db.scalars(expense_stmt)).all()
    approved = [row for row, _item in purchase_rows if row.status == "APPROVED"]
    totals = {category: 0 for category in STOCK}
    for purchase, item in purchase_rows:
        if purchase.status != "APPROVED":
            continue
        totals[item.category] = totals.get(item.category, 0) + (purchase.total_cost or 0)
    purchase_table = [[category, amount] for category, amount in totals.items()]
    expense_totals = {category: None for category in OPERATIONS}
    for expense in expense_rows:
        if expense.status == "APPROVED":
            expense_totals[expense.category] = (expense_totals.get(expense.category) or 0) + (expense.amount or 0)
        elif expense.category not in expense_totals:
            expense_totals[expense.category] = 0
    expense_table = []
    for category, amount in expense_totals.items():
        if amount is None:
            expense_table.append([category, 0, "No record"])
        else:
            expense_table.append([category, amount, "Approved"])
    tracked = bool(items or purchase_rows or expense_rows)
    del approved
    return purchase_table, expense_table, tracked
