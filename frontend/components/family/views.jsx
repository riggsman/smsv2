import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { portalLinks } from "@/lib/access/role-portals";
import { formatDate, formatMoney, formatPercent } from "@/components/proprietor/analytics";
import { Card, CardHead, Empty, Kpi, KpiGrid, PageHead, Pill, Section, Table, TrendChart } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { NotesPanel } from "@/components/notes/panel";
import { useFamily } from "./context";
import { useGreeting } from "@/lib/greeting";
import { tx } from "@/lib/i18n/translate";
const DAY = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
function greeting(part, name) {
    const words = name.split(" ").filter(Boolean);
    const titled = /^(mr|mrs|ms|miss|dr|mme)$/i.test(words[0] || "");
    const who = titled ? name : words[0] || "there";
    return `${part}, ${who}`;
}
function classLine(student) {
    if (!student.class_name)
        return tx("common.no-active-class");
    return student.stream_name ? `${student.class_name} ${student.stream_name}` : student.class_name;
}
function rateTone(rate) {
    if (rate == null)
        return "info";
    if (rate >= 90)
        return "good";
    if (rate >= 75)
        return "watch";
    return "bad";
}
function statusTone(status) {
    if (status === "PRESENT" || status === "PAID" || status === "CONFIRMED" || status === "PUBLISHED" || status === "DOWNLOADED")
        return "good";
    if (status === "LATE" || status === "PARTIAL" || status === "PENDING")
        return "watch";
    if (status === "ABSENT" || status === "UNPAID" || status === "FAILED")
        return "bad";
    return "info";
}
function ChildBar() {
    const { role, students, student, setSelectedId } = useFamily();
    if (role !== "PARENT" || students.length < 2 || !student)
        return null;
    return (_jsx("div", { className: `${styles.actions} ${styles.noPrint}`, children: students.map((item) => (_jsx("button", { type: "button", className: item.id === student.id ? styles.btn : styles.btnGhost, onClick: () => setSelectedId(item.id), children: item.name }, item.id))) }));
}
function Limited({ student }) {
    return (_jsx(Card, { children: _jsxs(Empty, { children: [student.name, " is linked as ", student.relationship.toLowerCase(), ", and the school has not confirmed that link. Records stay hidden until it is verified."] }) }));
}
function NoStudent() {
    const { role } = useFamily();
    return (_jsx(Card, { children: _jsx(Empty, { children: role === "PARENT"
                ? tx("common.no-children-are-linked-to-this-account")
                : tx("common.this-account-has-no-student-profile-at-the-school") }) }));
}
function downloadReceipt(payment) {
    if (!payment.receipt_id)
        return;
    void api.download(`/fees/receipts/${payment.receipt_id}/download`, `${payment.receipt_number || "receipt"}.pdf`);
}
function Dashboard() {
    const { role, name, student, performance } = useFamily();
    const part = useGreeting();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    if (!student)
        return _jsx(NoStudent, {});
    const average = performance?.summary.overall_average_20 ?? null;
    const year = student.academic_year;
    const term = performance?.student.academic_year === year ? performance?.student.term : null;
    const confirmed = (student.payments || []).filter((payment) => payment.status === "CONFIRMED").slice(0, 5);
    const subtitle = role === "PARENT"
        ? `${student.name} · ${classLine(student)}${year ? ` · ${year}` : ""}`
        : `${classLine(student)}${year ? ` · ${year}` : ""}${term ? ` · ${university ? "Semester" : "Term"} ${term}` : ""}`;
    return (_jsxs(_Fragment, { children: [
        _jsx(PageHead, { eyebrow: role === "PARENT" ? "PARENT" : "STUDENT", title: greeting(part, role === "PARENT" ? name : student.name), subtitle: subtitle }),
        _jsx(ChildBar, {}),
        student.limited ? (_jsx(Limited, { student: student })) : (_jsxs(_Fragment, { children: [
            _jsxs(KpiGrid, { children: [
                _jsx(Kpi, { label: "Class", value: student.class_name || "—", note: student.stream_name || student.academic_year || "No active enrolment" }),
                _jsx(Kpi, { label: "Attendance", value: formatPercent(student.attendance.rate, 1), note: student.attendance.marked ? `${student.attendance.marked} marks recorded` : "No attendance recorded" }),
                _jsx(Kpi, { label: "Published average", value: average == null ? "—" : `${average.toFixed(1)}/20`, note: performance ? `${performance.summary.graded_courses} graded subjects` : "No published results yet" }),
                _jsx(Kpi, { label: "Subjects", value: String(student.subjects.length || performance?.summary.registered_courses || 0), note: "Assigned to this class" }),
                role === "PARENT" ? _jsx(Kpi, { label: "Fee balance", value: formatMoney(student.fees.balance), note: "Unpaid invoices" }) : null,
            ] }),
            _jsxs("div", { className: styles.gridEven, children: [
                _jsxs(Card, { children: [
                    _jsx(CardHead, { title: "Today's lessons", subtitle: student.academic_year || undefined }),
                    _jsx(TodayLessons, { student: student }),
                ] }),
                _jsxs(Card, { children: [
                    _jsx(CardHead, { title: "Attendance" }),
                    _jsxs("p", { className: styles.sub, children: ["Present ", student.attendance.present, " · Late ", student.attendance.late, " · Absent ", student.attendance.absent, " · Excused ", student.attendance.excused] }),
                    _jsx(Pill, { tone: rateTone(student.attendance.rate), children: formatPercent(student.attendance.rate, 1) }),
                ] }),
            ] }),
            role === "PARENT" ? (_jsxs(Card, { children: [
                _jsx(CardHead, { title: "Payments", subtitle: "Confirmed payments for this child" }),
                confirmed.length ? (_jsx(Table, { head: ["Date", "Amount", "Receipt"], children: confirmed.map((payment) => (_jsxs("tr", { children: [
                    _jsx("td", { children: formatDate(payment.created_at) }),
                    _jsx("td", { children: formatMoney(payment.amount) }),
                    _jsx("td", { children: payment.receipt_id
                        ? (_jsx("button", { type: "button", className: styles.btnGhost, onClick: () => downloadReceipt(payment), children: payment.receipt_number || "Download" }))
                        : "—" }),
                ] }, payment.id))) })) : (_jsx(Empty, { children: "No confirmed payment yet." })),
            ] })) : null,
        ] })),
    ] }));
}
function TodayLessons({ student }) {
    const today = new Date().getDay();
    const day = today === 0 ? 7 : today;
    const rows = student.timetable.filter((lesson) => lesson.day === day);
    if (!rows.length)
        return _jsx(Empty, { children: "No lessons on today's timetable." });
    return (_jsx(Table, { head: ["Period", "Time", "Subject"], children: rows.map((lesson) => (_jsxs("tr", { children: [_jsx("td", { children: lesson.period }), _jsx("td", { children: lesson.start && lesson.end ? `${lesson.start}–${lesson.end}` : "—" }), _jsx("td", { children: lesson.subject })] }, lesson.id))) }));
}
function Profile() {
    const { student, role } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "PROFILE", title: student.name, subtitle: classLine(student) }), _jsx(ChildBar, {}), _jsx(Card, { children: _jsxs(Table, { head: ["Detail", "Record"], children: [_jsxs("tr", { children: [_jsx("td", { children: "Class" }), _jsx("td", { children: classLine(student) })] }), _jsxs("tr", { children: [_jsx("td", { children: "Academic year" }), _jsx("td", { children: student.academic_year || "—" })] }), _jsxs("tr", { children: [_jsx("td", { children: "Registration year" }), _jsx("td", { children: student.registration_year || "—" })] }), _jsxs("tr", { children: [_jsx("td", { children: "Date of registration" }), _jsx("td", { children: formatDate(student.registered_at) })] }), _jsxs("tr", { children: [_jsx("td", { children: "Status" }), _jsx("td", { children: student.status })] }), _jsxs("tr", { children: [_jsx("td", { children: "Gender" }), _jsx("td", { children: student.gender || "—" })] }), _jsxs("tr", { children: [_jsx("td", { children: "Date of birth" }), _jsx("td", { children: formatDate(student.dob) })] }), role === "PARENT" ? _jsxs("tr", { children: [_jsx("td", { children: "Relationship" }), _jsx("td", { children: student.relationship })] }) : null, role === "PARENT" ? _jsxs("tr", { children: [_jsx("td", { children: "Link" }), _jsx("td", { children: student.verified ? "Verified" : "Waiting for the school" })] }) : null] }) })] }));
}
function Subjects() {
    const { student, performance } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    const courses = performance?.courses ?? [];
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "ACADEMICS", title: "Subjects", subtitle: classLine(student) }), _jsx(ChildBar, {}), courses.length ? (_jsx(Card, { children: _jsx(Table, { head: ["Subject", "Published average", "Grade", "Trend"], children: courses.map((course) => (_jsxs("tr", { children: [_jsx("td", { children: course.name }), _jsx("td", { children: course.average_20 == null ? "—" : `${course.average_20.toFixed(1)}/20` }), _jsx("td", { children: course.grade || "—" }), _jsx("td", { children: _jsx(Pill, { tone: course.trend === "IMPROVED" ? "good" : course.trend === "DECLINED" ? "bad" : "info", children: course.trend.replaceAll("_", " ").toLowerCase() }) })] }, course.name))) }) })) : student.subjects.length ? (_jsx(Card, { children: _jsx(Table, { head: ["Subject", "Code"], children: student.subjects.map((subject) => (_jsxs("tr", { children: [_jsx("td", { children: subject.name }), _jsx("td", { children: subject.code || "—" })] }, subject.id))) }) })) : (_jsx(Card, { children: _jsx(Empty, { children: "No subjects are assigned to this class yet." }) }))] }));
}
function Timetable() {
    const { student } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "TIMETABLE", title: "Class timetable", subtitle: student.academic_year || classLine(student) }), _jsx(ChildBar, {}), _jsx(Card, { children: student.timetable.length ? (_jsx(Table, { head: ["Day", "Period", "Time", "Subject"], children: student.timetable.map((lesson) => (_jsxs("tr", { children: [_jsx("td", { children: DAY[lesson.day] || lesson.day }), _jsx("td", { children: lesson.period }), _jsx("td", { children: lesson.start && lesson.end ? `${lesson.start}–${lesson.end}` : "—" }), _jsx("td", { children: lesson.subject })] }, lesson.id))) })) : (_jsx(Empty, { children: "No timetable has been published for this class." })) })] }));
}
function examKind(exam) {
    return (exam.type || "").toUpperCase();
}
function examLabel(exam) {
    if (examKind(exam) === "SEQUENCE")
        return exam.sequence ? `Sequence ${exam.sequence}` : "Sequence";
    if (examKind(exam) === "EXAM")
        return "Exam";
    return exam.type || "—";
}
function Examinations({ examinations }) {
    const [kind, setKind] = useState("ALL");
    const rows = examinations.filter((exam) => kind === "ALL" || examKind(exam) === kind);
    const empty = kind === "SEQUENCE"
        ? "No sequence records for this class."
        : kind === "EXAM"
            ? "No exam records for this class."
            : "No examinations are on the calendar for this class.";
    const filter = examinations.length ? (_jsxs("label", { className: styles.field, children: [
        _jsx("span", { children: "Show" }),
        _jsxs("select", { className: styles.select, value: kind, onChange: (event) => setKind(event.target.value), children: [
            _jsx("option", { value: "ALL", children: "All" }),
            _jsx("option", { value: "SEQUENCE", children: "Sequence" }),
            _jsx("option", { value: "EXAM", children: "Exam" }),
        ] }),
    ] })) : null;
    return (_jsx(Section, { title: "Examinations", action: filter, children: _jsx(Card, { children: rows.length ? (_jsx(Table, { head: ["Date", "Subject", "Type", "Term", "Published"], children: rows.map((exam) => (_jsxs("tr", { children: [
        _jsx("td", { children: formatDate(exam.date) }),
        _jsx("td", { children: exam.subject }),
        _jsx("td", { children: examLabel(exam) }),
        _jsx("td", { children: exam.term }),
        _jsx("td", { children: _jsx(Pill, { tone: exam.published ? "good" : "info", children: exam.published ? "Published" : "Scheduled" }) }),
    ] }, exam.id))) })) : (_jsx(Empty, { children: empty })) }) }));
}
function Results() {
    const { student, performance, period, setPeriod } = useFamily();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    const history = performance?.history ?? [];
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "RESULTS", title: "Published results", subtitle: "Unpublished marks are not shown.", children: history.length > 1 ? (_jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Period" }), _jsx("select", { className: styles.select, value: period || `${performance?.student.academic_year}|${performance?.student.term}`, onChange: (event) => setPeriod(event.target.value), children: history.map((item) => (_jsxs("option", { value: `${item.academic_year}|${item.term}`, children: [item.academic_year, " \u00B7 ", university ? "Semester" : "Term", " ", item.term] }, `${item.academic_year}|${item.term}`))) })] })) : null }), _jsx(ChildBar, {}), !performance ? (_jsx(Card, { children: _jsx(Empty, { children: "No published results for this student yet." }) })) : (_jsxs(_Fragment, { children: [_jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Average", value: performance.summary.overall_average_20 == null ? "—" : `${performance.summary.overall_average_20.toFixed(1)}/20` }), _jsx(Kpi, { label: "Graded subjects", value: String(performance.summary.graded_courses), note: `${performance.summary.registered_courses} registered` })] }), _jsx(Section, { title: "Trend", children: _jsx(Card, { children: _jsx(TrendChart, { points: history.filter((item) => item.average_20 != null).map((item) => ({
                                    label: `${university ? "S" : "T"}${item.term}`,
                                    value: item.average_20 || 0,
                                })) }) }) }), _jsx(Card, { children: _jsx(Table, { head: ["Subject", "Published average", "Grade", "Trend"], children: performance.courses.map((course) => (_jsxs("tr", { children: [_jsx("td", { children: course.name }), _jsx("td", { children: course.average_20 == null ? "—" : `${course.average_20.toFixed(1)}/20` }), _jsx("td", { children: course.grade || "—" }), _jsx("td", { children: _jsx(Pill, { tone: course.trend === "IMPROVED" ? "good" : course.trend === "DECLINED" ? "bad" : "info", children: course.trend.replaceAll("_", " ").toLowerCase() }) })] }, course.name))) }) })] })), _jsx(Examinations, { examinations: student.examinations }, student.id)] }));
}
const FEE_HOLD = "You cannot access this right now due to your outstanding fee.";
function Cards() {
    const { student } = useFamily();
    const [notice, setNotice] = useState(null);
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    const owing = Number(student.fees?.balance || 0) > 0;
    const periodLabel = (card) => `${card.period_type === "SEMESTER" ? "Semester" : "Term"} ${card.term}`;
    async function openCard(card, download) {
        if (owing) {
            setNotice(FEE_HOLD);
            return;
        }
        const path = `/family/report-cards/${card.id}/file?disposition=${download ? "attachment" : "inline"}`;
        const filename = `report-card-${card.academic_year}-term-${card.term}.pdf`;
        try {
            if (download)
                await api.download(path, filename);
            else
                await api.open(path);
            setNotice(null);
        }
        catch (caught) {
            const message = caught instanceof Error ? caught.message : FEE_HOLD;
            setNotice(message.toLowerCase().includes("outstanding") ? FEE_HOLD : message);
        }
    }
    const links = (card) => (_jsxs("span", { className: styles.actions, children: [
        _jsx("a", { href: "#report-card", className: styles.link, onClick: (event) => { event.preventDefault(); void openCard(card, false); }, children: "View" }),
        _jsx("a", { href: "#report-card", className: styles.link, onClick: (event) => { event.preventDefault(); void openCard(card, true); }, children: "Download" }),
    ] }));
    return (_jsxs(_Fragment, { children: [
        _jsx(PageHead, { eyebrow: "REPORT CARDS", title: "Report cards", subtitle: "Draft cards stay with the school until they are published." }),
        _jsx(ChildBar, {}),
        _jsx(Card, { children: student.report_cards.length ? (_jsxs(_Fragment, { children: [
            owing || notice ? (_jsx("p", { className: `${styles.note} ${styles.negative}`, children: notice || FEE_HOLD })) : null,
            _jsx(Table, { head: ["Year", "Term", "Status", "Report card"], children: student.report_cards.map((card) => (_jsxs("tr", { children: [
                _jsx("td", { children: card.academic_year }),
                _jsx("td", { children: periodLabel(card) }),
                _jsx("td", { children: _jsx(Pill, { tone: statusTone(card.status), children: card.status }) }),
                _jsx("td", { children: links(card) }),
            ] }, card.id))) }),
        ] })) : (_jsx(Empty, { children: "No published report card yet." })) }),
    ] }));
}
function Attendance() {
    const { role, student, reload } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "ATTENDANCE", title: "Attendance", subtitle: `${student.attendance.marked} marks on record` }), _jsx(ChildBar, {}), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Rate", value: formatPercent(student.attendance.rate, 1) }), _jsx(Kpi, { label: "Present", value: String(student.attendance.present) }), _jsx(Kpi, { label: "Absent", value: String(student.attendance.absent) }), _jsx(Kpi, { label: "Excused", value: String(student.attendance.excused) })] }), _jsx(Card, { children: student.attendance_rows.length ? (_jsx(Table, { head: ["Date", "Subject", "Status", "Reason", role === "PARENT" ? "Action" : ""], children: student.attendance_rows.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: formatDate(row.date) }), _jsx("td", { children: row.subject }), _jsx("td", { children: _jsx(Pill, { tone: statusTone(row.status), children: row.status }) }), _jsx("td", { children: row.reason || "—" }), _jsx("td", { children: role === "PARENT" && row.status === "ABSENT" ? _jsx(Justify, { rowId: row.id, onDone: reload }) : null })] }, row.id))) })) : (_jsx(Empty, { children: "No attendance has been marked." })) })] }));
}
function Justify({ rowId, onDone }) {
    const [reason, setReason] = useState("");
    const [message, setMessage] = useState(null);
    const submit = async () => {
        setMessage(null);
        try {
            await api.post("/parent/absence/justify", { student_attendance_id: rowId, reason });
            setReason("");
            onDone();
        }
        catch (caught) {
            setMessage(caught instanceof Error ? caught.message : "Could not submit");
        }
    };
    return (_jsxs("div", { className: styles.actions, children: [_jsx("input", { className: styles.search, value: reason, placeholder: "Reason", onChange: (event) => setReason(event.target.value) }), _jsx("button", { type: "button", className: styles.btn, disabled: !reason.trim(), onClick: () => void submit(), children: "Explain" }), message ? _jsx("span", { className: styles.sub, children: message }) : null] }));
}
function Fees() {
    const { student } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "FEES", title: "School fees", subtitle: "Balances are unpaid invoices." }), _jsx(ChildBar, {}), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Invoiced", value: formatMoney(student.fees.invoiced) }), _jsx(Kpi, { label: "Paid", value: formatMoney(student.fees.paid) }), _jsx(Kpi, { label: "Balance", value: formatMoney(student.fees.balance) })] }), _jsx(Card, { children: student.invoices.length ? (_jsx(Table, { head: ["Year", "Invoiced", "Paid", "Balance", "Status"], children: student.invoices.map((invoice) => (_jsxs("tr", { children: [_jsx("td", { children: invoice.academic_year }), _jsx("td", { children: formatMoney(invoice.total_amount) }), _jsx("td", { children: formatMoney(invoice.paid_amount) }), _jsx("td", { children: formatMoney(invoice.balance) }), _jsx("td", { children: _jsx(Pill, { tone: statusTone(invoice.status), children: invoice.status }) })] }, invoice.id))) })) : (_jsx(Empty, { children: "No invoices for this student." })) })] }));
}
function methodLabel(method) {
    if (method === "MOMO")
        return "MTN MoMo";
    if (method === "ORANGE")
        return "Orange Money";
    return method;
}
function lockDetails(caught) {
    const details = caught && caught.details;
    if (!details || typeof details !== "object" || !details.support_email)
        return null;
    return details;
}
function MomoPay({ students, reload }) {
    const [admission, setAdmission] = useState("");
    const child = students.find((item) => item.registration_number
        && item.registration_number.toLowerCase() === admission.trim().toLowerCase()
        && !item.limited);
    const openInvoices = (child?.invoices || []).filter((invoice) => invoice.balance > 0);
    const [invoiceId, setInvoiceId] = useState("");
    const selected = openInvoices.find((invoice) => String(invoice.id) === String(invoiceId)) || openInvoices[0];
    const [amount, setAmount] = useState("");
    const [provider, setProvider] = useState("MTN");
    const [phone, setPhone] = useState("");
    const [code, setCode] = useState("");
    const [challengeId, setChallengeId] = useState(null);
    const [busy, setBusy] = useState(false);
    const [notice, setNotice] = useState(null);
    const [error, setError] = useState(null);
    const [lock, setLock] = useState(null);
    const [pendingId, setPendingId] = useState(null);
    useEffect(() => {
        if (!selected)
            return;
        setAmount(String(selected.balance));
    }, [selected?.id]);
    useEffect(() => {
        if (!pendingId)
            return undefined;
        let active = true;
        const timer = setInterval(async () => {
            try {
                const payment = await api.get(`/fees/payments/${pendingId}`);
                if (!active || payment.status === "PENDING")
                    return;
                setNotice(payment.status === "CONFIRMED"
                    ? "Payment confirmed. The receipt is on this page."
                    : `Payment ${payment.status.toLowerCase()}.`);
                setPendingId(null);
                reload();
            }
            catch {
                /* keep the request pending until the next check */
            }
        }, 4000);
        return () => {
            active = false;
            clearInterval(timer);
        };
    }, [pendingId, reload]);
    const paymentBody = () => {
        const value = Number(amount);
        if (!admission.trim())
            return { error: "Enter the child's admission number." };
        if (!child || !selected)
            return { error: "That admission number is not linked to a child with an open invoice." };
        if (!phone.trim() || phone.trim().length < 8)
            return { error: "Enter the Mobile Money number that will approve the payment." };
        if (!Number.isFinite(value) || value <= 0 || value > selected.balance)
            return { error: "Enter an amount up to the invoice balance." };
        return {
            body: {
                invoice_id: selected.id,
                admission_number: admission.trim(),
                amount: Math.round(value),
                provider,
                phone_number: phone.trim(),
            },
        };
    };
    const sendCode = async () => {
        const prepared = paymentBody();
        setError(null);
        setNotice(null);
        setLock(null);
        if (prepared.error) {
            setError(prepared.error);
            return;
        }
        setBusy(true);
        try {
            const result = await api.post("/fees/payments/momo/otp", prepared.body);
            setChallengeId(result.challenge_id);
            setCode("");
            setNotice(`Code sent by ${result.channel} to ${result.destination}. The payment is sent only after you enter that code.`);
        }
        catch (caught) {
            setLock(lockDetails(caught));
            setError(caught instanceof Error ? caught.message : "The code could not be sent");
        }
        finally {
            setBusy(false);
        }
    };
    const confirmCode = async () => {
        const prepared = paymentBody();
        setError(null);
        setLock(null);
        if (prepared.error || !challengeId) {
            setError(prepared.error || "Request a code first.");
            return;
        }
        if (!code.trim()) {
            setError("Enter the code that was sent to you.");
            return;
        }
        setBusy(true);
        try {
            const verified = await api.post("/fees/payments/momo/otp/verify", {
                challenge_id: challengeId,
                code: code.trim(),
            });
            const result = await api.post("/fees/payments/momo/initiate", {
                ...prepared.body,
                idempotency_key: crypto.randomUUID(),
                otp_token: verified.otp_token,
            });
            setPendingId(result.payment_id);
            setChallengeId(null);
            setCode("");
            setNotice(result.message || "Approve the payment request on your phone.");
            reload();
        }
        catch (caught) {
            setLock(lockDetails(caught));
            setError(caught instanceof Error ? caught.message : "The code could not be confirmed");
        }
        finally {
            setBusy(false);
        }
    };
    return (_jsxs(Card, { children: [_jsx(CardHead, { title: "Pay with Mobile Money", subtitle: "Enter the child's admission number so the payment is recorded on that student." }), _jsxs("div", { className: styles.filters, children: [_jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Admission number" }), _jsx("input", { className: styles.search, value: admission, placeholder: "REG-00-00000", onChange: (event) => setAdmission(event.target.value) })] }), child ? (_jsx("p", { className: styles.sub, children: child.name })) : null, _jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Invoice" }), _jsx("select", { className: styles.select, value: selected?.id ?? "", onChange: (event) => setInvoiceId(event.target.value), children: openInvoices.length ? openInvoices.map((invoice) => (_jsxs("option", { value: invoice.id, children: [invoice.academic_year, " \u00B7 ", formatMoney(invoice.balance), " due"] }, invoice.id))) : _jsx("option", { value: "", children: "No open invoice" }) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Amount (XAF)" }), _jsx("input", { className: styles.search, inputMode: "numeric", value: amount, onChange: (event) => setAmount(event.target.value) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Network" }), _jsxs("select", { className: styles.select, value: provider, onChange: (event) => setProvider(event.target.value), children: [_jsx("option", { value: "MTN", children: "MTN MoMo" }), _jsx("option", { value: "ORANGE", children: "Orange Money" })] })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Mobile Money number" }), _jsx("input", { className: styles.search, value: phone, placeholder: "6XXXXXXXX", onChange: (event) => setPhone(event.target.value) })] }), _jsx("button", { type: "button", className: styles.btnGhost, disabled: busy || Boolean(lock), onClick: () => void sendCode(), children: busy ? "Please wait\u2026" : "Send code" }), challengeId ? (_jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Confirmation code" }), _jsx("input", { className: styles.search, value: code, inputMode: "numeric", onChange: (event) => setCode(event.target.value) })] })) : null, challengeId ? (_jsx("button", { type: "button", className: styles.btn, disabled: busy || Boolean(lock), onClick: () => void confirmCode(), children: "Confirm and pay" })) : null] }), error ? _jsx("p", { className: styles.note, children: error }) : null, lock ? (_jsxs("p", { className: styles.note, children: ["Contact platform administration on ", _jsx("a", { href: lock.support_whatsapp, children: "WhatsApp" }), " or by ", _jsx("a", { href: `mailto:${lock.support_email}`, children: "email" }), "."] })) : null, notice ? _jsx("p", { className: styles.note, children: notice }) : null] }));
}
function Payments() {
    const { student, students, role, reload } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: "PAYMENTS", title: "Payments", subtitle: "Pay an open invoice with Mobile Money, or review receipts already recorded." }), _jsx(ChildBar, {}), role === "PARENT" ? _jsx(MomoPay, { students: students, reload: reload }) : null, _jsx(Card, { children: student.payments.length ? (_jsx(Table, { head: ["Date", "Purpose", "Method", "Amount", "Receipt", "Status"], children: student.payments.map((payment) => (_jsxs("tr", { children: [_jsx("td", { children: formatDate(payment.created_at) }), _jsx("td", { children: payment.purpose }), _jsx("td", { children: methodLabel(payment.method) }), _jsx("td", { children: formatMoney(payment.amount) }), _jsx("td", { children: payment.receipt_number || "\u2014" }), _jsx("td", { children: _jsx(Pill, { tone: statusTone(payment.status), children: payment.status }) })] }, payment.id))) })) : (_jsx(Empty, { children: "No payments recorded." })) })] }));
}
function CopyNumber({ label, value }) {
    const [copied, setCopied] = useState(false);
    if (!value) {
        return (_jsx("p", { className: styles.sub, children: `${label} is not on file yet.` }));
    }
    function copyWithSelection() {
        const area = document.createElement("textarea");
        area.value = value;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.left = "-9999px";
        document.body.appendChild(area);
        area.select();
        const ok = document.execCommand("copy");
        document.body.removeChild(area);
        return ok;
    }
    function markCopied() {
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1600);
    }
    function copy() {
        const selected = copyWithSelection();
        if (!navigator.clipboard?.writeText) {
            if (selected)
                markCopied();
            return;
        }
        void navigator.clipboard.writeText(value).then(markCopied).catch(() => {
            if (selected)
                markCopied();
        });
    }
    return (_jsxs("div", { className: styles.actions, children: [
        _jsxs("div", { children: [
            _jsx("div", { className: styles.statLabel, children: label }),
            _jsx("div", { className: styles.scope, children: value }),
        ] }),
        _jsx("button", { type: "button", className: styles.btnGhost, onClick: () => void copy(), children: copied ? "Copied" : "Copy" }),
    ] }));
}
function Children() {
    const { students, setSelectedId, student } = useFamily();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const numberLabel = university ? "Matriculation number" : "Admission number";
    if (!students.length)
        return _jsx(NoStudent, {});
    return (_jsxs(_Fragment, { children: [
        _jsx(PageHead, { eyebrow: "CHILDREN", title: "My children", subtitle: `Copy a child's ${numberLabel.toLowerCase()}, then use it when you pay.` }),
        _jsx("div", { className: styles.gridEven, children: students.map((item) => (_jsxs(Card, { children: [
            _jsx(CardHead, { title: item.name, subtitle: `${item.relationship} · ${item.verified ? "Verified" : "Not confirmed"}` }),
            _jsx("p", { className: styles.sub, children: classLine(item) }),
            _jsx(CopyNumber, { label: numberLabel, value: item.registration_number }),
            _jsxs("p", { className: styles.sub, children: ["Attendance ", formatPercent(item.attendance.rate, 1), " · Balance ", formatMoney(item.fees.balance)] }),
            _jsx("button", { type: "button", className: item.id === student?.id ? styles.btn : styles.btnGhost, onClick: () => setSelectedId(item.id), children: "View records" }),
        ] }, item.id))) }),
    ] }));
}
export function FamilyHome() {
    return _jsx(Dashboard, {});
}
export function FamilySection({ section }) {
    const { role } = useFamily();
    const features = useAuthStore((state) => state.authorization?.features);
    const allowed = portalLinks(role).some((link) => link.section === section && (!features || features.includes(link.feature)));
    if (!allowed) {
        return (_jsxs("div", { className: `${styles.card} ${styles.restricted}`, children: [_jsx("h1", { className: styles.title, children: "Outside your role" }), _jsx("p", { className: styles.sub, children: "This module is not included in your portal." })] }));
    }
    if (section === "profile" || section === "children")
        return role === "PARENT" && section === "children" ? _jsx(Children, {}) : _jsx(Profile, {});
    if (section === "subjects")
        return _jsx(Subjects, {});
    if (section === "timetable")
        return _jsx(Timetable, {});
    if (section === "results")
        return _jsx(Results, {});
    if (section === "cards")
        return _jsx(Cards, {});
    if (section === "attendance")
        return _jsx(Attendance, {});
    if (section === "fees")
        return _jsx(Fees, {});
    if (section === "payments")
        return _jsx(Payments, {});
    if (section === "notes")
        return _jsx(NotesPanel, { audience: "student" });
    return null;
}
