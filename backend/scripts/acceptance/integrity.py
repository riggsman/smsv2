"""Relationship checks for the Test University demo: each check is a query that returns the rows
breaking one relationship (student without enrolment, mark from an unregistered student, invoice
not matching its payments, ...). Read-only; exits 1 when any check finds a problem.

    python -m scripts.acceptance.integrity            # Test University (TU-DEMO)
    python -m scripts.acceptance.integrity TU-DEMO
"""
import sys
from sqlalchemy import create_engine, text
from app.core.config import settings

CODE = sys.argv[1] if len(sys.argv) > 1 else "TU-DEMO"
e = create_engine(settings.DATABASE_SYNC_URL)
CHECKS = [
 ("school has calendar with semester dates", "select 1 where not exists (select 1 from academic_calendars where school_id=:s and semester_1_start_date is not null and semester_2_start_date is not null)"),
 ("school has current academic year setting", "select 1 where not exists (select 1 from institution_settings where school_id=:s and key='academic_year')"),
 ("school has active subscription", "select 1 where not exists (select 1 from tenant_subscriptions where school_id=:s and status='ACTIVE')"),
 ("school has logo/address/motto", "select id from schools where id=:s and (logo is null or address is null or motto is null)"),
 ("school is HIGHER_EDUCATION", "select s.id from schools s left join institution_types t on t.id=s.institution_type_id where s.id=:s and coalesce(t.code,'')<>'HIGHER_EDUCATION'"),
 ("every user has an active membership", "select u.email from users u where u.school_id=:s and not exists (select 1 from institution_memberships m where m.user_id=u.id and m.school_id=:s and m.status='ACTIVE')"),
 ("every membership has a role", "select u.email from users u join institution_memberships m on m.user_id=u.id and m.school_id=:s where u.school_id=:s and not exists (select 1 from user_roles r where r.membership_id=m.id)"),
 ("membership role matches user role", "select u.email, u.role, ro.code from users u join institution_memberships m on m.user_id=u.id join user_roles ur on ur.membership_id=m.id join roles ro on ro.id=ur.role_id where u.school_id=:s and ro.code <> (case when u.role='PARENT' then 'PARENT_GUARDIAN' else u.role end)"),
 ("every STUDENT user has a student record", "select u.email from users u where u.school_id=:s and u.role='STUDENT' and not exists (select 1 from students st where st.user_id=u.id)"),
 ("every LECTURER user has a teacher record", "select u.email from users u where u.school_id=:s and u.role in ('LECTURER','TEACHER') and not exists (select 1 from teachers t where t.user_id=u.id)"),
 ("every PARENT user has a parent record and a link", "select u.email from users u where u.school_id=:s and u.role='PARENT' and not exists (select 1 from parents p join parent_links l on l.parent_id=p.id where p.user_id=u.id)"),
 ("every student has profile with registration number", "select st.name from students st where st.school_id=:s and not exists (select 1 from student_profiles p where p.student_id=st.id and p.registration_number is not null)"),
 ("every student has dob and gender", "select st.name from students st where st.school_id=:s and (st.dob is null or st.gender is null)"),
 ("every student has an active enrollment this year", "select st.name from students st where st.school_id=:s and not exists (select 1 from enrollments en where en.student_id=st.id and en.status='ACTIVE' and en.academic_year='2026-2027')"),
 ("every class has a stream assignment + classroom", "select c.name from classes c where c.school_id=:s and not exists (select 1 from stream_assignments sa where sa.class_id=c.id and sa.classroom_id is not null)"),
 ("every class has an adviser (form master)", "select c.name from classes c where c.school_id=:s and not exists (select 1 from form_masters f where f.class_id=c.id)"),
 ("every class has fee structures", "select c.name from classes c where c.school_id=:s and not exists (select 1 from fee_structures f where f.class_id=c.id and f.academic_year='2026-2027')"),
 ("every course has a subject", "select c.code from courses c where c.school_id=:s and (c.legacy_subject_id is null or not exists (select 1 from subjects su where su.id=c.legacy_subject_id))"),
 ("course and subject codes/credits agree", "select c.code, su.code, c.credit_value, su.credits from courses c join subjects su on su.id=c.legacy_subject_id where c.school_id=:s and (c.code<>su.code or c.credit_value<>su.credits)"),
 ("every course has an offering", "select c.code from courses c where c.school_id=:s and not exists (select 1 from course_offerings o where o.course_id=c.id)"),
 ("offering subject = course subject", "select o.code from course_offerings o join courses c on c.id=o.course_id where o.school_id=:s and o.subject_id<>c.legacy_subject_id"),
 ("every open/active offering has exactly one active primary", "select o.code, count(t.id) from course_offerings o left join offering_teachers t on t.offering_id=o.id and t.role='PRIMARY' and t.status='ACTIVE' where o.school_id=:s and o.status in ('PUBLISHED','ACTIVE') group by o.code having count(t.id)<>1"),
 ("primary lecturer has a teacher assignment for the course", "select o.code from course_offerings o join offering_teachers t on t.offering_id=o.id and t.role='PRIMARY' and t.status='ACTIVE' where o.school_id=:s and not exists (select 1 from teacher_assignments ta where ta.subject_id=o.subject_id and ta.class_id=o.class_id and ta.stream_id=o.stream_id and ta.teacher_id=t.teacher_id and ta.academic_year=o.academic_year)"),
 ("every offering has a lecture in the timetable", "select o.code from course_offerings o where o.school_id=:s and o.status<>'CANCELLED' and not exists (select 1 from timetable tt where tt.subject_id=o.subject_id and tt.class_id=o.class_id and tt.academic_year=o.academic_year)"),
 ("timetable teacher = offering primary", "select o.code from timetable tt join course_offerings o on o.subject_id=tt.subject_id and o.class_id=tt.class_id join offering_teachers t on t.offering_id=o.id and t.role='PRIMARY' and t.status='ACTIVE' where tt.school_id=:s and tt.teacher_id<>t.teacher_id"),
 ("every registration matches an offering in that semester", "select st.name, r.course_id, r.term from university_course_enrollments r join students st on st.id=r.student_id where r.school_id=:s and r.status='ACTIVE' and not exists (select 1 from course_offerings o join subjects su on su.id=o.subject_id where o.school_id=:s and su.code=r.course_id and o.semester=r.term::text and o.academic_year=r.academic_year)"),
 ("registered course offered to the student's class", "select st.name, r.course_id from university_course_enrollments r join students st on st.id=r.student_id join enrollments en on en.student_id=st.id and en.academic_year=r.academic_year join subjects su on su.code=r.course_id and su.school_id=:s join course_offerings o on o.subject_id=su.id and o.academic_year=r.academic_year where r.school_id=:s and r.status='ACTIVE' and o.class_id<>en.class_id"),
 ("registrations respect prerequisites (passed earlier)", "select st.name, r.course_id from university_course_enrollments r join students st on st.id=r.student_id join subjects su on su.code=r.course_id and su.school_id=:s join courses c on c.legacy_subject_id=su.id join course_prerequisites p on p.course_id=c.id join courses req on req.id=p.requires_course_id where r.school_id=:s and r.status='ACTIVE' and not exists (select 1 from result_batches b where b.subject_id=req.legacy_subject_id and b.status='PUBLISHED' and b.term < r.term)"),
 ("semester credits within limit (30)", "select st.name, r.term, sum(su.credits) from university_course_enrollments r join students st on st.id=r.student_id join subjects su on su.code=r.course_id and su.school_id=:s where r.school_id=:s and r.status='ACTIVE' group by st.name, r.term having sum(su.credits)>30"),
 ("every grade belongs to a registered student", "select st.name, su.code from grades g join assessments a on a.id=g.assessment_id join subjects su on su.id=a.subject_id join students st on st.id=g.student_id where g.school_id=:s and not exists (select 1 from university_course_enrollments r where r.student_id=g.student_id and r.course_id=su.code and r.term=a.term and r.status='ACTIVE')"),
 ("grade subject = assessment subject", "select g.id from grades g join assessments a on a.id=g.assessment_id where g.school_id=:s and g.subject_id<>a.subject_id"),
 ("grade teacher teaches the course", "select g.id from grades g join assessments a on a.id=g.assessment_id where g.school_id=:s and not exists (select 1 from teacher_assignments ta where ta.teacher_id=g.teacher_id and ta.subject_id=a.subject_id)"),
 ("every assessment set has a result batch", "select distinct su.code from assessments a join subjects su on su.id=a.subject_id where a.school_id=:s and not exists (select 1 from result_batches b where b.subject_id=a.subject_id and b.term=a.term and b.class_id=a.class_id)"),
 ("batch status matches grade statuses", "select su.code, b.status, g.approval_status from result_batches b join subjects su on su.id=b.subject_id join assessments a on a.subject_id=b.subject_id and a.term=b.term and a.class_id=b.class_id join grades g on g.assessment_id=a.id where b.school_id=:s and not ((b.status in ('PUBLISHED','APPROVED') and g.approval_status='APPROVED') or (b.status='UNDER_REVIEW' and g.approval_status='SUBMITTED') or (b.status='RETURNED' and g.approval_status='REJECTED'))"),
 ("published batch <=> assessments published", "select su.code from result_batches b join subjects su on su.id=b.subject_id join assessments a on a.subject_id=b.subject_id and a.term=b.term and a.class_id=b.class_id where b.school_id=:s and ((b.status='PUBLISHED') <> (a.published_at is not null))"),
 ("batch linked to its offering", "select su.code from result_batches b join subjects su on su.id=b.subject_id where b.school_id=:s and (b.offering_id is null or not exists (select 1 from course_offerings o where o.id=b.offering_id and o.subject_id=b.subject_id))"),
 ("batch history starts with SUBMIT and is in time order", "select b.id from result_batches b where b.school_id=:s and (select action from result_batch_actions x where x.batch_id=b.id order by created_at, id limit 1) <> 'SUBMIT'"),
 ("no history dated in the future", "select b.id from result_batch_actions x join result_batches b on b.id=x.batch_id where b.school_id=:s and x.created_at > now()"),
 ("attendance subject is a registered course", "select distinct st.name, su.code from student_attendance sa join students st on st.id=sa.student_id join subjects su on su.id=sa.subject_id where sa.school_id=:s and not exists (select 1 from university_course_enrollments r where r.student_id=sa.student_id and r.course_id=su.code and r.status='ACTIVE')"),
 ("attendance class = student's class", "select distinct st.name from student_attendance sa join students st on st.id=sa.student_id join enrollments en on en.student_id=st.id and en.academic_year=sa.academic_year where sa.school_id=:s and sa.class_id<>en.class_id"),
 ("every student has attendance", "select st.name from students st where st.school_id=:s and not exists (select 1 from student_attendance a where a.student_id=st.id)"),
 ("every enrolled student has a semester-1 report card", "select st.name from students st where st.school_id=:s and not exists (select 1 from report_cards rc where rc.student_id=st.id and rc.term=1 and rc.period_type='SEMESTER')"),
 ("grading scales (GPA and /20) for UNIVERSITY", "select 1 where (select count(*) from remark_rules where school_id=:s and level='UNIVERSITY' and system='GPA') = 0 or (select count(*) from remark_rules where school_id=:s and level='UNIVERSITY' and system='/20') = 0"),
 ("every student has an invoice", "select st.name from students st where st.school_id=:s and not exists (select 1 from invoices i where i.student_id=st.id and i.academic_year='2026-2027')"),
 ("invoice gross = fee structures of the class", "select st.name, i.gross_amount, sum(f.amount) from invoices i join students st on st.id=i.student_id join enrollments en on en.student_id=st.id and en.academic_year=i.academic_year join fee_structures f on f.class_id=en.class_id and f.academic_year=i.academic_year where i.school_id=:s group by st.name, i.gross_amount having i.gross_amount <> sum(f.amount)"),
 ("invoice total = gross - approved reductions", "select i.id from invoices i where i.school_id=:s and i.total_amount <> i.gross_amount - coalesce((select sum(a.amount) from fee_adjustments a where a.invoice_id=i.id and a.status='APPROVED' and a.kind<>'LIBRARY_FINE'),0) + coalesce((select sum(a.amount) from fee_adjustments a where a.invoice_id=i.id and a.status='APPROVED' and a.kind='LIBRARY_FINE'),0)"),
 ("invoice paid = confirmed payments, balance = total - paid", "select i.id from invoices i where i.school_id=:s and (i.paid_amount <> coalesce((select sum(p.amount) from payments p where p.invoice_id=i.id and p.status='CONFIRMED'),0) or i.balance <> greatest(i.total_amount - i.paid_amount, 0))"),
 ("invoice status matches balance", "select i.id, i.status from invoices i where i.school_id=:s and not ((i.balance=0 and i.status in ('PAID','OVERPAID')) or (i.balance>0 and i.paid_amount>0 and i.status='PARTIAL') or (i.paid_amount=0 and i.status='UNPAID'))"),
 ("every confirmed payment has a receipt", "select p.receipt_number from payments p where p.school_id=:s and p.status='CONFIRMED' and not exists (select 1 from receipts r where r.payment_id=p.id and r.receipt_number=p.receipt_number and r.amount=p.amount)"),
 ("payment student = invoice student", "select p.id from payments p join invoices i on i.id=p.invoice_id where p.school_id=:s and p.student_id<>i.student_id"),
 ("adjustment student = invoice student", "select a.id from fee_adjustments a join invoices i on i.id=a.invoice_id where a.school_id=:s and a.student_id<>i.student_id"),
 ("applications target a class of the school", "select a.reference from admission_applications a where a.school_id=:s and not exists (select 1 from classes c where c.id=a.class_id and c.school_id=:s)"),
 ("application history ends at its status", "select a.reference from admission_applications a where a.school_id=:s and (select to_status from admission_application_events e where e.application_id=a.id order by id desc limit 1) <> a.status"),
 ("assignment teacher teaches the course", "select a.title from assignments a where a.school_id=:s and not exists (select 1 from offering_teachers t join course_offerings o on o.id=t.offering_id where t.teacher_id=a.teacher_id and o.subject_id=a.subject_id and t.status='ACTIVE')"),
 ("assignment submissions/grades from registered students", "select x.student_id from (select student_id, assignment_id from assignment_submissions union select student_id, assignment_id from assignment_grades) x join assignments a on a.id=x.assignment_id join subjects su on su.id=a.subject_id where a.school_id=:s and not exists (select 1 from university_course_enrollments r where r.student_id=x.student_id and r.course_id=su.code and r.status='ACTIVE')"),
 ("library loan copy is ON_LOAN", "select l.id from library_loans l join library_copies c on c.id=l.copy_id where l.school_id=:s and l.status='ON_LOAN' and c.status<>'ON_LOAN'"),
 ("ON_LOAN copies have an open loan", "select c.barcode from library_copies c where c.school_id=:s and c.status='ON_LOAN' and not exists (select 1 from library_loans l where l.copy_id=c.id and l.status='ON_LOAN')"),
 ("library feature enabled", "select 1 where not exists (select 1 from tenant_feature_configs t join features f on f.id=t.feature_id where t.school_id=:s and f.code='library' and t.enabled)"),
 ("inventory on hand = receipts - issues", "select i.code from inventory_items i where i.school_id=:s and i.quantity_on_hand <> coalesce((select sum(case when m.movement_type='RECEIPT' then m.quantity else -m.quantity end) from inventory_movements m where m.item_id=i.id),0)"),
 ("approved purchase has a receipt movement", "select p.reference from inventory_purchases p where p.school_id=:s and p.status='APPROVED' and not exists (select 1 from inventory_movements m where m.purchase_id=p.id and m.movement_type='RECEIPT' and m.quantity=p.quantity)"),
 ("pending purchase moved no stock", "select p.reference from inventory_purchases p where p.school_id=:s and p.status='PENDING' and exists (select 1 from inventory_movements m where m.purchase_id=p.id)"),
 ("all referenced users belong to the school", "select 'x' from (select requested_by u from fee_adjustments where school_id=:s union select decided_by from fee_adjustments where school_id=:s union select created_by from payments where school_id=:s union select recorded_by from inventory_purchases where school_id=:s union select approved_by from inventory_purchases where school_id=:s union select issued_by from library_loans where school_id=:s union select submitted_by from result_batches where school_id=:s) q join users u on u.id=q.u where u.school_id<>:s"),
 ("audit trail present", "select 1 where (select count(*) from audit_logs where school_id=:s) = 0"),
]
with e.connect() as c:
    sid = c.execute(text("select id from schools where code=:c"), {"c": CODE}).scalar()
    if sid is None:
        raise SystemExit(f"No school with code {CODE}: run python -m scripts.seed_test_university first.")
    bad = 0
    for name, q in CHECKS:
        try:
            rows = c.execute(text(q), {"s": sid}).all()
        except Exception as ex:
            c.rollback(); print(f"ERROR {name}: {str(ex).splitlines()[0][:160]}"); bad += 1; continue
        print(("OK   " if not rows else "FAIL ") + name + ("" if not rows else f"  -> {rows[:6]}"))
        bad += bool(rows)
    print(f"\n{len(CHECKS)} checks, {bad} problem(s)")
e.dispose()
sys.exit(1 if bad else 0)
