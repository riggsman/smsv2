"""Branch isolation (FR-BR-3, FR-BR-6, FR-BR-7).

A staff member with rows in ``user_branch_scopes`` (a branch administrator) sees only the
classes of those branches and everything that hangs off them: classrooms, stream and teacher
assignments, enrolments, students, marks, attendance, timetable, invoices, payments, report
cards and the rest. A school administrator without scopes sees every branch and may narrow
the view with the ``X-Branch-Id`` header (the branch switcher).

``get_tenant_context`` stores the allowed branch ids on the request's database session
(``session.info["branch_ids"]``; 0 = the main campus, i.e. classes without a branch). One
``do_orm_execute`` hook then adds the criteria to every ORM SELECT of that session, so the
rule holds for every endpoint without each one repeating it. Sessions without the key
(background jobs, seed scripts, platform requests, unrestricted users) are not filtered.
"""

from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import event, or_, select
from sqlalchemy.orm import Session, with_loader_criteria

SESSION_KEY = "branch_ids"


def set_branch_scope(session, branch_ids: Optional[Iterable[int]]) -> None:
    """``session`` is a Session or AsyncSession. None removes the filter."""
    info = session.info
    if branch_ids is None:
        info.pop(SESSION_KEY, None)
    else:
        info[SESSION_KEY] = tuple(sorted({int(b) for b in branch_ids}))


def _criteria(ids: tuple[int, ...]) -> list:
    from app.db.models.academic_structure import Class, Classroom, StreamAssignment
    from app.db.models.academics import Assessment, Grade, ReportCard
    from app.db.models.admission import AdmissionApplication, AdmissionDocument, StudentProfile
    from app.db.models.assignments import Assignment
    from app.db.models.attendance import StudentAttendance, Timetable
    from app.db.models.enrollment import Enrollment, StudentSubjectRegistration
    from app.db.models.fees import FeeAdjustment, Invoice, Payment, Receipt
    from app.db.models.identity import ParentLink, Student
    from app.db.models.teachers import FormMaster, TeacherAssignment

    branches = tuple(b for b in ids if b) or (-1,)
    main = 0 in ids

    if main:
        def in_branch(column):
            return or_(column.in_(branches), column.is_(None))
    else:
        def in_branch(column):
            return column.in_(branches)

    # Built once per statement; every lambda below closes over these constructed values only.
    classes = select(Class.id).where(in_branch(Class.branch_id)).scalar_subquery()
    students = (
        select(Enrollment.student_id)
        .join(Class, Class.id == Enrollment.class_id)
        .where(in_branch(Class.branch_id))
        .scalar_subquery()
    )
    branch_clause = in_branch(Class.branch_id)
    room_clause = in_branch(Classroom.branch_id)

    out = [
        with_loader_criteria(Class, branch_clause, include_aliases=True),
        with_loader_criteria(Classroom, room_clause, include_aliases=True),
    ]
    for model in (Enrollment, StreamAssignment, TeacherAssignment, FormMaster, Assessment, StudentAttendance,
                  Timetable, Assignment, AdmissionApplication):
        out.append(with_loader_criteria(model, model.class_id.in_(classes), include_aliases=True))
    out.append(with_loader_criteria(Student, Student.id.in_(students), include_aliases=True))
    for model in (StudentProfile, Grade, ReportCard, ParentLink, FeeAdjustment, AdmissionDocument,
                  StudentSubjectRegistration):
        out.append(with_loader_criteria(model, model.student_id.in_(students), include_aliases=True))
    for model in (Invoice, Payment, Receipt):
        out.append(with_loader_criteria(model, model.student_id.in_(students), include_aliases=True))
    return out


@event.listens_for(Session, "do_orm_execute")
def _apply_branch_scope(state) -> None:
    ids = state.session.info.get(SESSION_KEY)
    if not ids or not state.is_select or state.execution_options.get("skip_branch_scope"):
        return
    state.statement = state.statement.options(*_criteria(ids))
