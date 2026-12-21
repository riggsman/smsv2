import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useMemo, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { buildAcademics, buildAdmissions, buildFinance, buildPopulation, buildStaff, formatCount, formatDate, formatMoney, formatPercent, formatRole, isEnrolled, isPending, toneForStatus, } from "@/components/proprietor/analytics";
import { Card, CardHead, Kpi, KpiGrid, PageHead, Pill, Section, Table } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { portalLinks } from "@/lib/access/role-portals";
import { NotesPanel } from "@/components/notes/panel";
import { TeacherAssignmentsPanel } from "@/components/assignments/teacher-panel";
import { usePortal } from "./context";
import { useGreeting } from "@/lib/greeting";
const DAY = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
function greeting(part, name, role) {
    const who = role === "TEACHER" ? name.split(" ")[0] || "there" : role === "VICE_PRINCIPAL" ? "Vice Principal" : role === "BURSAR" ? "Bursar" : "Principal";
    return `${part}, ${who}`;
}
function scoped(role, data) {
    if (role !== "TEACHER")
        return data;
    const classIds = new Set(data.assignments.map((item) => item.class_id));
    const subjectIds = new Set(data.assignments.map((item) => item.subject_id));
    const names = new Set(data.classes.filter((item) => classIds.has(item.id)).map((item) => item.name));
    const assessments = data.assessments.filter((item) => classIds.has(item.class_id) && subjectIds.has(item.subject_id));
    const assessmentIds = new Set(assessments.map((item) => item.id));
    const teacherIds = new Set(data.assignments.map((item) => item.teacher_id));
    return {
        ...data,
        students: data.students.filter((student) => student.class_name != null && names.has(student.class_name)),
        assessments,
        grades: data.grades.filter((item) => assessmentIds.has(item.assessment_id) || (assessmentIds.size === 0 && subjectIds.has(item.subject_id))),
        attendance: data.attendance.filter((item) => teacherIds.size === 0 || teacherIds.has(item.teacher_id)),
        timetable: data.timetable.filter((item) => teacherIds.size === 0 || teacherIds.has(item.teacher_id)),
        classes: data.classes.filter((item) => classIds.has(item.id)),
    };
}
function todayRows(rows, year) {
    const inYear = rows.filter((row) => year === "all" || !row.academic_year || row.academic_year === year);
    const today = inYear.filter((row) => {
        const date = new Date(row.date);
        return Number.isNaN(date.getTime()) ? row.date.slice(0, 10) === new Date().toISOString().slice(0, 10) : date.toDateString() === new Date().toDateString();
    });
    return { rows: today.length ? today : inYear, today: today.length > 0 };
}
function classLabel(data, id) {
    return data.classes.find((item) => item.id === id)?.name || `Class ${id}`;
}
function subjectLabel(data, id) {
    return data.subjects.find((item) => item.id === id)?.name || `Subject ${id}`;
}
function useModels() {
    const portal = usePortal();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const data = useMemo(() => scoped(portal.role, portal.data), [portal.role, portal.data]);
    const population = useMemo(() => buildPopulation(data, portal.filters, portal.years), [data, portal.filters, portal.years]);
    const staff = useMemo(() => buildStaff(data, portal.filters), [data, portal.filters]);
    const academics = useMemo(() => buildAcademics(data, portal.filters, portal.years, { usesSemesters: university }), [data, portal.filters, portal.years, university]);
    const admissions = useMemo(() => buildAdmissions(data, portal.filters), [data, portal.filters]);
    const finance = useMemo(() => buildFinance(data, portal.filters), [data, portal.filters]);
    const attendance = useMemo(() => todayRows(data.attendance, portal.filters.year), [data.attendance, portal.filters.year]);
    return { ...portal, data, population, staff, academics, admissions, finance, attendance };
}
function SearchTable({ title, headers, rows, }) {
    const [query, setQuery] = useState("");
    const visible = rows.filter((row) => row.join(" ").toLowerCase().includes(query.trim().toLowerCase()));
    return (_jsxs(Card, { children: [_jsx(CardHead, { title: title, extra: _jsx("input", { className: styles.search, value: query, onChange: (event) => setQuery(event.target.value), placeholder: "Search records" }) }), visible.length === 0 ? (_jsx("div", { className: styles.empty, children: "No matching records for this filter." })) : (_jsx(Table, { head: headers, children: visible.slice(0, 50).map((row, index) => (_jsx("tr", { children: row.map((cell, cellIndex) => (_jsx("td", { children: cellIndex === row.length - 1 && /paid|active|pending|absent|present|late|partial|outstanding/i.test(cell) ? _jsx(Pill, { tone: toneForStatus(cell), children: cell }) : cell }, cellIndex))) }, `${row[0]}-${index}`))) })), visible.length > 50 ? _jsxs("p", { className: styles.note, children: ["Showing 50 of ", formatCount(visible.length), " matching records."] }) : null] }));
}
export function PortalHome() {
    const { role, userName, data, population, staff, academics, finance, attendance, admissions } = useModels();
    const part = useGreeting();
    const copy = portalLinks(role);
    const present = attendance.rows.filter((row) => row.status === "PRESENT").length;
    const absent = attendance.rows.filter((row) => row.status === "ABSENT").length;
    const rate = attendance.rows.length ? (present / attendance.rows.length) * 100 : null;
    const assignedClasses = new Set(data.assignments.map((item) => `${item.class_id}-${item.subject_id}`)).size;
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: portalLinks(role)[0] ? copy[0].group : "PORTAL", title: greeting(part, userName, role), subtitle: role === "TEACHER" ? "Your classes, attendance, lessons and academic responsibilities." : role === "BURSAR" ? "Manage school fees, receipts, collections and financial accountability." : role === "VICE_PRINCIPAL" ? "Monitor academic delivery, attendance, discipline and daily school activities." : "Your school-wide leadership and performance overview." }), role === "BURSAR" ? (_jsxs(KpiGrid, { children: [_jsx(Kpi, { href: "/portal/finance", label: "Expected fees", value: formatMoney(finance.expected), note: "Invoiced for the selected year" }), _jsx(Kpi, { href: "/portal/payments", label: "Collected", value: formatMoney(finance.collected), note: formatPercent(finance.rate, 1) + " of expected fees" }), _jsx(Kpi, { href: "/portal/students", label: "Outstanding", value: formatMoney(finance.outstanding), note: `${formatCount(finance.withBalance)} accounts with a balance` }), _jsx(Kpi, { href: "/portal/payments", label: "Today's receipts", value: formatMoney(finance.today), note: "Confirmed payments recorded today" })] })) : role === "TEACHER" ? (_jsxs(KpiGrid, { children: [_jsx(Kpi, { href: "/portal/classes", label: "My classes", value: formatCount(assignedClasses), note: data.assignments.length ? "From your teaching assignments" : "No assignment is recorded" }), _jsx(Kpi, { href: "/portal/classes", label: "Students assigned", value: formatCount(population.enrolled), note: "Enrolled in your assigned classes" }), _jsx(Kpi, { href: "/portal/attendance", label: "Attendance marks", value: formatCount(attendance.rows.length), note: attendance.today ? "Records for today" : "No register was submitted today" }), _jsx(Kpi, { href: "/portal/marks", label: "Assessments", value: formatCount(data.assessments.length), note: "In your assigned subjects" })] })) : role === "VICE_PRINCIPAL" ? (_jsxs(KpiGrid, { children: [_jsx(Kpi, { href: "/portal/attendance", label: "Marked present", value: formatCount(present), note: attendance.today ? formatPercent(rate, 1) + " of today's marks" : "No attendance submitted today" }), _jsx(Kpi, { href: "/portal/timetable", label: "Timetable lessons", value: formatCount(data.timetable.length), note: "Published entries in view" }), _jsx(Kpi, { href: "/portal/staff", label: "Teaching staff", value: formatCount(staff.teaching), note: `${formatCount(staff.active)} active staff records` }), _jsx(Kpi, { href: "/portal/academics", label: "Pass rate", value: formatPercent(academics.passRate, 1), note: academics.scored ? `${formatCount(academics.scored)} approved scores` : "No approved scores in this filter" })] })) : (_jsxs(KpiGrid, { children: [_jsx(Kpi, { href: "/portal/students", label: "Enrolled students", value: formatCount(population.enrolled), note: `${formatCount(admissions.pending)} awaiting admission` }), _jsx(Kpi, { href: "/portal/staff", label: "Staff", value: formatCount(staff.total), note: `${formatCount(staff.teaching)} teaching` }), _jsx(Kpi, { href: "/portal/attendance", label: "Attendance", value: formatPercent(rate, 1), note: attendance.today ? `${formatCount(absent)} absent in today's marks` : "No attendance submitted today" }), _jsx(Kpi, { href: "/portal/finance", label: "Fee collection", value: formatPercent(finance.rate, 1), note: `${formatMoney(finance.outstanding)} still outstanding` })] })), _jsx(Section, { title: "Needs attention", subtitle: "Raised from the records loaded for your role.", children: _jsxs(Card, { children: [role === "TEACHER" && data.assignments.length === 0 ? _jsx("p", { className: styles.note, children: "No classes are assigned to this account, so class lists stay empty." }) : null, role !== "BURSAR" && role !== "TEACHER" && admissions.pending > 0 ? _jsxs("p", { className: styles.note, children: [formatCount(admissions.pending), " student applications are still pending."] }) : null, role !== "BURSAR" && academics.byClass.some((row) => (row.passRate ?? 100) < 60 && row.students >= 5) ? _jsx("p", { className: styles.note, children: "At least one class is below a 60% pass rate on the current filter." }) : null, (role === "PRINCIPAL" || role === "BURSAR") && finance.withBalance > 0 ? _jsxs("p", { className: styles.note, children: [formatCount(finance.withBalance), " student accounts still have an outstanding balance."] }) : null, (role === "PRINCIPAL" || role === "VICE_PRINCIPAL" || role === "TEACHER") && !attendance.today ? _jsx("p", { className: styles.note, children: "No student attendance has been submitted today." }) : null, role === "BURSAR" && data.payments.filter((item) => item.status !== "CONFIRMED").length > 0 ? _jsxs("p", { className: styles.note, children: [formatCount(data.payments.filter((item) => item.status !== "CONFIRMED").length), " payments are not confirmed."] }) : null, role === "BURSAR" && finance.withBalance === 0 && data.payments.every((item) => item.status === "CONFIRMED") ? _jsx("p", { className: styles.note, children: "No outstanding balances or unconfirmed payments in the loaded records." }) : null] }) })] }));
}
export function PortalSection({ section }) {
    const portal = usePortal();
    const features = useAuthStore((state) => state.authorization?.features);
    const allowed = portalLinks(portal.role).some((link) => link.section === section && (!features || features.includes(link.feature)));
    if (!allowed) {
        return (_jsxs("div", { className: `${styles.card} ${styles.restricted}`, children: [_jsx("h1", { className: styles.title, children: "Outside your role" }), _jsx("p", { className: styles.sub, children: "This module is not included in your portal." })] }));
    }
    if (section === "students")
        return _jsx(StudentsSection, {});
    if (section === "academics" || section === "marks")
        return _jsx(AcademicsSection, { marks: section === "marks" });
    if (section === "staff")
        return _jsx(StaffSection, {});
    if (section === "attendance")
        return _jsx(AttendanceSection, {});
    if (section === "finance" || section === "payments")
        return _jsx(FinanceSection, { payments: section === "payments" });
    if (section === "reports")
        return _jsx(ReportsSection, {});
    if (section === "operations")
        return _jsx(OperationsSection, {});
    if (section === "timetable")
        return _jsx(TimetableSection, {});
    if (section === "classes")
        return _jsx(ClassesSection, {});
    if (section === "notes")
        return _jsx(NotesPanel, { audience: "teacher", assignments: portal.data.assignments, classes: portal.data.classes, subjects: portal.data.subjects, streams: portal.data.streams });
    if (section === "assignments")
        return _jsx(TeacherAssignmentsPanel, { assignments: portal.data.assignments, classes: portal.data.classes, subjects: portal.data.subjects, streams: portal.data.streams });
    return null;
}
function StudentsSection() {
    const { role, data, population, admissions, finance, filters } = useModels();
    const title = portalLinks(role).find((link) => link.section === "students")?.label || "Students";
    const enrolled = data.students.filter((student) => (filters.year === "all" || student.academic_year === filters.year) && isEnrolled(student));
    if (role === "BURSAR") {
        return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "FINANCE", title: title, subtitle: "Balances come from invoices. A balance is money still owed, not cash received." }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Accounts", value: formatCount(finance.students.length), note: "Students with an invoice in this year" }), _jsx(Kpi, { label: "Fully paid", value: formatCount(finance.fullyPaid) }), _jsx(Kpi, { label: "Partial", value: formatCount(finance.partial) }), _jsx(Kpi, { label: "Outstanding", value: formatCount(finance.withBalance) })] }), _jsx(SearchTable, { title: "Fee accounts", headers: ["Student", "Class", "Expected", "Collected", "Outstanding", "Status"], rows: finance.students.map((row) => [row.name, row.className, formatMoney(row.expected), formatMoney(row.collected), formatMoney(row.outstanding), row.status]) })] }));
    }
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "STUDENTS", title: title, subtitle: role === "VICE_PRINCIPAL" ? "Enrolled students and applications still waiting for a decision." : "Directory of enrolled students and the admission queue." }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Enrolled", value: formatCount(population.enrolled) }), _jsx(Kpi, { label: "Male", value: formatCount(population.male) }), _jsx(Kpi, { label: "Female", value: formatCount(population.female) }), _jsx(Kpi, { label: "Pending", value: formatCount(admissions.pending), note: "Not counted as enrolled" })] }), _jsx(SearchTable, { title: "Student records", headers: ["Student", "Registration", "Class", "Gender", "Status"], rows: [...enrolled, ...data.students.filter(isPending)].map((student) => [
                    student.name,
                    student.registration_number || "—",
                    student.class_name || "—",
                    student.gender || "Not recorded",
                    student.status || student.application_status || "—",
                ]) }), role === "PRINCIPAL" ? _jsx("p", { className: styles.note, children: _jsx(Link, { className: styles.link, href: "/admission", children: "Open admissions desk \u2192" }) }) : null] }));
}
function AcademicsSection({ marks }) {
    const { role, data, academics } = useModels();
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "ACADEMICS", title: marks ? "Assessments & Results" : role === "VICE_PRINCIPAL" ? "Academic Monitoring" : "Academic Performance", subtitle: "Approved results for the selected year and term. The pass mark used here is 50%." }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Average", value: formatPercent(academics.average, 1), note: academics.scored ? `${formatCount(academics.scored)} scores` : "No approved scores" }), _jsx(Kpi, { label: "Pass rate", value: formatPercent(academics.passRate, 1) }), _jsx(Kpi, { label: "Best class", value: academics.bestClass || "—" }), _jsx(Kpi, { label: "Best subject", value: academics.bestSubject || "—" })] }), _jsx(Section, { title: "Class performance", children: _jsx(Table, { head: ["Class", "Average", "Pass rate", "Scores"], children: academics.byClass.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 4, children: "No class results for this filter." }) })) : academics.byClass.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: row.className }), _jsx("td", { children: formatPercent(row.average, 1) }), _jsx("td", { children: formatPercent(row.passRate, 1) }), _jsx("td", { children: formatCount(row.students) })] }, row.className))) }) }), marks || role === "TEACHER" ? _jsx("p", { className: styles.note, children: _jsx(Link, { className: styles.link, href: "/teacher/marks", children: "Open the mark sheet \u2192" }) }) : null, role === "PRINCIPAL" ? _jsx("p", { className: styles.note, children: _jsx(Link, { className: styles.link, href: "/principal/approvals", children: "Review marks waiting for approval \u2192" }) }) : null] }));
}
function StaffSection() {
    const { role, staff } = useModels();
    const title = role === "VICE_PRINCIPAL" ? "Staff & Teaching" : "Staff Management";
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "STAFF", title: title, subtitle: "Names come from staff accounts. Gender, photograph, address and qualification are not stored." }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Staff", value: formatCount(staff.total) }), _jsx(Kpi, { label: "Teaching", value: formatCount(staff.teaching) }), _jsx(Kpi, { label: "Administrative", value: formatCount(staff.administrative) }), _jsx(Kpi, { label: "Active", value: formatCount(staff.active) })] }), _jsx(SearchTable, { title: "Staff directory", headers: ["Name", "Role", "Category", "Classes", "Status"], rows: staff.rows.map((row) => [row.name, formatRole(row.role), row.category, row.classes, row.status]) })] }));
}
function AttendanceSection() {
    const { role, data, attendance } = useModels();
    const byClass = new Map();
    for (const row of attendance.rows) {
        const bucket = byClass.get(row.class_id) ?? { present: 0, absent: 0, late: 0, other: 0 };
        if (row.status === "PRESENT")
            bucket.present += 1;
        else if (row.status === "ABSENT")
            bucket.absent += 1;
        else if (row.status === "LATE")
            bucket.late += 1;
        else
            bucket.other += 1;
        byClass.set(row.class_id, bucket);
    }
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "ATTENDANCE", title: role === "TEACHER" ? "Class Attendance" : "Attendance & Discipline", subtitle: attendance.today ? "Today's submitted marks." : "No register was submitted today, so the latest loaded marks are shown." }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Present", value: formatCount(attendance.rows.filter((row) => row.status === "PRESENT").length) }), _jsx(Kpi, { label: "Absent", value: formatCount(attendance.rows.filter((row) => row.status === "ABSENT").length) }), _jsx(Kpi, { label: "Late", value: formatCount(attendance.rows.filter((row) => row.status === "LATE").length) }), _jsx(Kpi, { label: "Marks", value: formatCount(attendance.rows.length) })] }), _jsx(Section, { title: "Register by class", children: _jsx(Table, { head: ["Class", "Present", "Absent", "Late", "Other"], children: [...byClass.entries()].length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 5, children: "No attendance records for this view." }) })) : [...byClass.entries()].map(([classId, row]) => (_jsxs("tr", { children: [_jsx("td", { children: classLabel(data, classId) }), _jsx("td", { children: formatCount(row.present) }), _jsx("td", { children: formatCount(row.absent) }), _jsx("td", { children: formatCount(row.late) }), _jsx("td", { children: formatCount(row.other) })] }, classId))) }) }), role !== "BURSAR" ? _jsx("p", { className: styles.note, children: _jsx(Link, { className: styles.link, href: "/attendance", children: "Open the attendance register \u2192" }) }) : null] }));
}
function FinanceSection({ payments }) {
    const { role, finance, data } = useModels();
    const students = new Map(data.students.map((student) => [student.id, student.name]));
    const recent = [...data.payments].sort((a, b) => (b.received_at || b.created_at).localeCompare(a.received_at || a.created_at));
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "FINANCE", title: payments ? "Payments & Receipts" : "Financial Overview", subtitle: "Totals follow invoice amounts for the selected year. Only confirmed payments count as collected." }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Expected", value: formatMoney(finance.expected) }), _jsx(Kpi, { label: "Collected", value: formatMoney(finance.collected), note: formatPercent(finance.rate, 1) }), _jsx(Kpi, { label: "Outstanding", value: formatMoney(finance.outstanding) }), _jsx(Kpi, { label: "This week", value: formatMoney(finance.week), note: "Confirmed receipts in the last 7 days" })] }), payments ? (_jsx(SearchTable, { title: "Payments", headers: ["Student", "Amount", "Method", "Date", "Status"], rows: recent.map((row) => [
                    row.student_id != null ? students.get(row.student_id) || `Student ${row.student_id}` : "—",
                    formatMoney(row.amount),
                    row.method || "—",
                    formatDate(row.received_at || row.created_at),
                    row.status,
                ]) })) : (_jsx(Section, { title: "Collection by class", children: _jsx(Table, { head: ["Class", "Expected", "Collected", "Outstanding", "Rate"], children: finance.byClass.length === 0 ? _jsx("tr", { children: _jsx("td", { colSpan: 5, children: "No invoices for this year." }) }) : finance.byClass.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: row.className }), _jsx("td", { children: formatMoney(row.expected) }), _jsx("td", { children: formatMoney(row.collected) }), _jsx("td", { children: formatMoney(row.outstanding) }), _jsx("td", { children: formatPercent(row.rate, 1) })] }, row.className))) }) })), role === "BURSAR" ? (_jsxs("p", { className: styles.note, children: [_jsx(Link, { className: styles.link, href: "/fees/cash-payments", children: "Record a payment \u2192" }), " · ", _jsx(Link, { className: styles.link, href: "/fees/invoices", children: "Open invoices \u2192" })] })) : null] }));
}
function ReportsSection() {
    const { role, filters } = useModels();
    const download = (path, filename) => {
        const params = new URLSearchParams();
        if (filters.year && filters.year !== "all")
            params.set("academic_year", filters.year);
        if (filters.term && filters.term !== "all")
            params.set("term", filters.term);
        const suffix = params.toString() ? `?${params.toString()}` : "";
        api.download(`${path}${suffix}`, filename).catch(() => undefined);
    };
    const reports = [
        role !== "BURSAR" ? ["Academic report", "Approved results for this school", () => download("/exports/academics", "academic-report.csv")] : null,
        role !== "BURSAR" ? ["Attendance report", "Attendance marks recorded for this school", () => download("/exports/attendance", "attendance-report.csv")] : null,
        role === "PRINCIPAL" || role === "VICE_PRINCIPAL" ? ["Staff report", "Staff records for this school", () => download("/exports/staff", "staff-report.csv")] : null,
        role === "PRINCIPAL" ? ["Admissions report", "Student admissions for this school", () => download("/exports/admissions", "admissions-report.csv")] : null,
        role === "PRINCIPAL" || role === "BURSAR" ? ["Financial report", "Invoices for the selected year", () => download("/exports/finance", "financial-report.csv")] : null,
    ].filter((item) => item != null);
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "REPORTS", title: role === "BURSAR" ? "Financial Reports" : role === "VICE_PRINCIPAL" ? "Operational Reports" : "School Reports", subtitle: `Exports use the selected year${filters.term === "all" ? "" : " and term"}. Financial reports are limited to principal and bursar.` }), _jsx("div", { className: styles.stats, children: reports.map(([title, detail, action]) => (_jsxs(Card, { children: [_jsx(CardHead, { title: title, subtitle: detail }), _jsx("button", { type: "button", className: styles.btn, onClick: action, children: "Download CSV" })] }, title))) })] }));
}
function OperationsSection() {
    const { role } = useModels();
    const items = role === "BURSAR"
        ? [
            ["/fees/structures", "Fee structures", "Review the fee items configured for classes."],
            ["/fees/cash-payments", "Record a payment", "Post a cash or bank receipt against an invoice."],
            ["/fees/invoices", "Invoices", "Open billed student accounts."],
        ]
        : [
            ["/principal/approvals", "Mark approvals", "Approve or return results submitted by teachers."],
            ["/academics/term-locks", "Term locks", "Close a term so marks can no longer change."],
            ["/fees/structures", "Fee structures", "Configure class fee items. Recording receipts stays with the bursar."],
        ];
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "OPERATIONS", title: role === "BURSAR" ? "Finance Operations" : "School Operations", subtitle: "Only the actions assigned to this role are listed." }), _jsx("div", { className: styles.stats, children: items.map(([href, title, detail]) => (_jsxs(Card, { children: [_jsx(CardHead, { title: title, subtitle: detail }), _jsx(Link, { className: styles.link, href: href, children: "Open \u2192" })] }, href))) })] }));
}
function TimetableSection() {
    const { role, data } = useModels();
    const [teacherId, setTeacherId] = useState("all");
    const teachers = data.teachers || [];
    const rows = [...data.timetable]
        .filter((row) => teacherId === "all" || String(row.teacher_id) === teacherId)
        .sort((a, b) => a.day - b.day || a.period - b.period);
    const teacherName = (id) => teachers.find((teacher) => teacher.id === id)?.name || `Teacher ${id}`;
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "TIMETABLE", title: role === "TEACHER" ? "My Timetable" : role === "VICE_PRINCIPAL" ? "Timetable & Classes" : "School Timetable", subtitle: role === "TEACHER" ? "Lessons assigned to you, with your subjects and classes." : "View every teacher or one teacher. Exchanged slots are tagged." }), role !== "TEACHER" ? _jsxs("label", { className: styles.note, children: ["Teacher ", _jsxs("select", { value: teacherId, onChange: (event) => setTeacherId(event.target.value), children: [_jsx("option", { value: "all", children: "All teachers" }), teachers.map((teacher) => _jsx("option", { value: String(teacher.id), children: teacher.name || `Teacher ${teacher.id}` }, teacher.id))] })] }) : null, _jsx(Section, { title: "Lessons", children: _jsx(Table, { head: ["Day", "Time", "Class", "Subject", "Teacher", "Tag"], children: rows.length === 0 ? _jsx("tr", { children: _jsx("td", { colSpan: 6, children: "No timetable entries are recorded." }) }) : rows.slice(0, 80).map((row) => (_jsxs("tr", { children: [_jsx("td", { children: DAY[row.day] || `Day ${row.day}` }), _jsx("td", { children: row.start && row.end ? `${String(row.start).slice(11, 16) || row.start} – ${String(row.end).slice(11, 16) || row.end}` : "—" }), _jsx("td", { children: classLabel(data, row.class_id) }), _jsx("td", { children: subjectLabel(data, row.subject_id) }), _jsx("td", { children: teacherName(row.teacher_id) }), _jsx("td", { children: row.swapped ? "Swap" : "—" })] }, row.id))) }) }), role === "TEACHER" ? _jsx("p", { className: styles.note, children: _jsx(Link, { className: styles.link, href: "/timetable/personal", children: "Open my timetable and request a swap \u2192" }) }) : _jsx("p", { className: styles.note, children: _jsx(Link, { className: styles.link, href: "/timetable/schedule", children: "Open the full schedule \u2192" }) })] }));
}
function ClassesSection() {
    const { data, population } = useModels();
    const groups = new Map();
    for (const item of data.assignments) {
        const className = classLabel(data, item.class_id);
        const subject = subjectLabel(data, item.subject_id);
        const key = `${item.class_id}-${item.subject_id}`;
        if (!groups.has(key)) {
            groups.set(key, {
                className,
                subject,
                students: data.students.filter((student) => student.class_name === className && isEnrolled(student)).length,
            });
        }
    }
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "MY CLASSES", title: "My Classes & Students", subtitle: `${formatCount(population.enrolled)} enrolled students across the classes assigned to you.` }), groups.size === 0 ? _jsx("div", { className: styles.empty, children: "No teaching assignment is recorded for this account." }) : (_jsx("div", { className: styles.stats, children: [...groups.values()].map((item) => (_jsx(Card, { children: _jsx(CardHead, { title: item.className, subtitle: `${item.subject} · ${formatCount(item.students)} enrolled students` }) }, `${item.className}-${item.subject}`))) }))] }));
}
