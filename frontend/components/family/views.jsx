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
import { StudentAssignmentsPanel } from "@/components/assignments/student-panel";
import { LibraryReaderPanel } from "@/components/library/reader-panel";
import { useFamily } from "./context";
import { useGreeting } from "@/lib/greeting";
import { tx } from "@/lib/i18n/translate";
import { FamilyDocuments } from "./documents";
import { downloadsDisabledMessage, isDownloadBlocked, useDownloadsAllowed } from "@/lib/downloads";
import { alertDialog } from "@/lib/dialog";
const DAY = ["", "common.monday", "common.tuesday", "common.wednesday", "common.thursday", "common.friday", "common.saturday", "common.sunday"];
function greeting(part, name) {
    const words = name.split(" ").filter(Boolean);
    const titled = /^(mr|mrs|ms|miss|dr|mme)$/i.test(words[0] || "");
    const who = titled ? name : words[0] || tx("common.there");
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
    return (_jsx(Card, { children: _jsxs(Empty, { children: [student.name, " ", tx("common.is-linked-as"), " ", student.relationship.toLowerCase(), ". ", tx("common.records-hidden-until-verified")] }) }));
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
    api.download(`/fees/receipts/${payment.receipt_id}/download`, `${payment.receipt_number || "receipt"}.pdf`).catch((caught) => {
        alertDialog({
            title: isDownloadBlocked(caught) ? "Downloads are disabled" : "Download failed",
            message: isDownloadBlocked(caught) ? downloadsDisabledMessage() : caught?.message || tx("common.the-document-could-not-be-generated"),
            tone: isDownloadBlocked(caught) ? "warning" : "error",
        });
    });
}
function Dashboard() {
    const { role, name, student, performance } = useFamily();
    const part = useGreeting();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const downloadsAllowed = useDownloadsAllowed();
    if (!student)
        return _jsx(NoStudent, {});
    const average = performance?.summary.overall_average_20 ?? null;
    const year = student.academic_year;
    const term = performance?.student.academic_year === year ? performance?.student.term : null;
    const confirmed = (student.payments || []).filter((payment) => payment.status === "CONFIRMED").slice(0, 5);
    const subtitle = role === "PARENT"
        ? `${student.name} · ${classLine(student)}${year ? ` · ${year}` : ""}`
        : `${classLine(student)}${year ? ` · ${year}` : ""}${term ? ` · ${university ? tx("common.semester") : tx("common.term")} ${term}` : ""}`;
    return (_jsxs(_Fragment, { children: [
        _jsx(PageHead, { eyebrow: role === "PARENT" ? tx("common.parent") : tx("common.student"), title: greeting(part, role === "PARENT" ? name : student.name), subtitle: subtitle }),
        _jsx(ChildBar, {}),
        student.limited ? (_jsx(Limited, { student: student })) : (_jsxs(_Fragment, { children: [
            _jsxs(KpiGrid, { children: [
                _jsx(Kpi, { label: tx("common.class"), value: student.class_name || "—", note: student.stream_name || student.academic_year || tx("common.no-active-enrolment") }),
                _jsx(Kpi, { label: tx("common.attendance"), value: formatPercent(student.attendance.rate, 1), note: student.attendance.marked ? `${student.attendance.marked} ${tx("common.marks-recorded")}` : tx("common.no-attendance-recorded") }),
                _jsx(Kpi, { label: tx("common.published-average"), value: average == null ? "—" : `${average.toFixed(1)}/20`, note: performance ? `${performance.summary.graded_courses} ${tx("common.graded-subjects").toLowerCase()}` : tx("common.no-published-results-yet") }),
                _jsx(Kpi, { label: tx("common.subjects"), value: String(student.subjects.length || performance?.summary.registered_courses || 0), note: tx("common.assigned-to-this-class") }),
                role === "PARENT" ? _jsx(Kpi, { label: tx("common.fee-balance"), value: formatMoney(student.fees.balance), note: tx("common.unpaid-invoices") }) : null,
            ] }),
            _jsxs("div", { className: styles.gridEven, children: [
                _jsxs(Card, { children: [
                    _jsx(CardHead, { title: tx("common.today-s-lessons"), subtitle: student.academic_year || undefined }),
                    _jsx(TodayLessons, { student: student }),
                ] }),
                _jsxs(Card, { children: [
                    _jsx(CardHead, { title: tx("common.attendance") }),
                    _jsxs("p", { className: styles.sub, children: [tx("common.present"), " ", student.attendance.present, " · ", tx("common.late"), " ", student.attendance.late, " · ", tx("common.absent"), " ", student.attendance.absent, " · ", tx("common.excused"), " ", student.attendance.excused] }),
                    _jsx(Pill, { tone: rateTone(student.attendance.rate), children: formatPercent(student.attendance.rate, 1) }),
                ] }),
            ] }),
            role === "PARENT" ? (_jsxs(Card, { children: [
                _jsx(CardHead, { title: tx("common.payments"), subtitle: tx("common.confirmed-payments-for-this-child") }),
                confirmed.length ? (_jsx(Table, { head: [tx("common.date"), tx("common.amount"), tx("common.receipt")], children: confirmed.map((payment) => (_jsxs("tr", { children: [
                    _jsx("td", { children: formatDate(payment.created_at) }),
                    _jsx("td", { children: formatMoney(payment.amount) }),
                    _jsx("td", { children: payment.receipt_id
                        ? (_jsx("button", { type: "button", className: styles.btnGhost, disabled: !downloadsAllowed, title: downloadsAllowed ? undefined : downloadsDisabledMessage(), onClick: () => downloadReceipt(payment), children: payment.receipt_number || tx("common.download") }))
                        : "—" }),
                ] }, payment.id))) })) : (_jsx(Empty, { children: tx("common.no-confirmed-payment-yet") })),
            ] })) : null,
        ] })),
    ] }));
}
function TodayLessons({ student }) {
    const today = new Date().getDay();
    const day = today === 0 ? 7 : today;
    const rows = student.timetable.filter((lesson) => lesson.day === day);
    if (!rows.length)
        return _jsx(Empty, { children: tx("common.no-lessons-scheduled-for-today") });
    return (_jsx(Table, { head: [tx("common.period"), tx("common.time"), tx("common.subject")], children: rows.map((lesson) => (_jsxs("tr", { children: [_jsx("td", { children: lesson.period }), _jsx("td", { children: lesson.start && lesson.end ? `${lesson.start}–${lesson.end}` : "—" }), _jsx("td", { children: lesson.subject })] }, lesson.id))) }));
}
function Profile() {
    const { student, role } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.profile"), title: student.name, subtitle: classLine(student) }), _jsx(ChildBar, {}), _jsx(Card, { children: _jsxs(Table, { head: [tx("common.detail"), tx("common.record")], children: [_jsxs("tr", { children: [_jsx("td", { children: tx("common.class") }), _jsx("td", { children: classLine(student) })] }), _jsxs("tr", { children: [_jsx("td", { children: tx("common.academic-year") }), _jsx("td", { children: student.academic_year || "—" })] }), _jsxs("tr", { children: [_jsx("td", { children: tx("common.registration-year") }), _jsx("td", { children: student.registration_year || "—" })] }), _jsxs("tr", { children: [_jsx("td", { children: tx("common.date-of-registration") }), _jsx("td", { children: formatDate(student.registered_at) })] }), _jsxs("tr", { children: [_jsx("td", { children: tx("common.status") }), _jsx("td", { children: student.status })] }), _jsxs("tr", { children: [_jsx("td", { children: tx("common.gender") }), _jsx("td", { children: student.gender || "—" })] }), _jsxs("tr", { children: [_jsx("td", { children: tx("common.date-of-birth") }), _jsx("td", { children: formatDate(student.dob) })] }), role === "PARENT" ? _jsxs("tr", { children: [_jsx("td", { children: tx("common.relationship") }), _jsx("td", { children: student.relationship })] }) : null, role === "PARENT" ? _jsxs("tr", { children: [_jsx("td", { children: tx("common.link") }), _jsx("td", { children: student.verified ? tx("common.verified") : tx("common.waiting-for-the-school") })] }) : null] }) })] }));
}
function Subjects() {
    const { student, performance } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    const courses = performance?.courses ?? [];
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.academics"), title: tx("common.subjects"), subtitle: classLine(student) }), _jsx(ChildBar, {}), courses.length ? (_jsx(Card, { children: _jsx(Table, { head: [tx("common.subject"), tx("common.published-average"), tx("common.grade"), tx("common.trend")], children: courses.map((course) => (_jsxs("tr", { children: [_jsx("td", { children: course.name }), _jsx("td", { children: course.average_20 == null ? "—" : `${course.average_20.toFixed(1)}/20` }), _jsx("td", { children: course.grade || "—" }), _jsx("td", { children: _jsx(Pill, { tone: course.trend === "IMPROVED" ? "good" : course.trend === "DECLINED" ? "bad" : "info", children: course.trend.replaceAll("_", " ").toLowerCase() }) })] }, course.name))) }) })) : student.subjects.length ? (_jsx(Card, { children: _jsx(Table, { head: [tx("common.subject"), tx("common.code")], children: student.subjects.map((subject) => (_jsxs("tr", { children: [_jsx("td", { children: subject.name }), _jsx("td", { children: subject.code || "—" })] }, subject.id))) }) })) : (_jsx(Card, { children: _jsx(Empty, { children: tx("common.no-subjects-are-assigned-to-this-class-yet") }) }))] }));
}
function Timetable() {
    const { student } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.timetable"), title: tx("common.class-timetable"), subtitle: student.academic_year || classLine(student) }), _jsx(ChildBar, {}), _jsx(Card, { children: student.timetable.length ? (_jsx(Table, { head: [tx("common.day"), tx("common.period"), tx("common.time"), tx("common.subject")], children: student.timetable.map((lesson) => (_jsxs("tr", { children: [_jsx("td", { children: tx(DAY[lesson.day]) || lesson.day }), _jsx("td", { children: lesson.period }), _jsx("td", { children: lesson.start && lesson.end ? `${lesson.start}–${lesson.end}` : "—" }), _jsx("td", { children: lesson.subject })] }, lesson.id))) })) : (_jsx(Empty, { children: tx("common.no-timetable-published-for-this-student") })) })] }));
}
function examKind(exam) {
    return (exam.type || "").toUpperCase();
}
function examLabel(exam) {
    if (examKind(exam) === "SEQUENCE")
        return exam.sequence ? `${tx("common.sequence")} ${exam.sequence}` : tx("common.sequence");
    if (examKind(exam) === "EXAM")
        return tx("common.exam");
    return exam.type || "—";
}
function Examinations({ examinations }) {
    const [kind, setKind] = useState("ALL");
    const rows = examinations.filter((exam) => kind === "ALL" || examKind(exam) === kind);
    const empty = kind === "SEQUENCE"
        ? tx("common.no-sequence-records-for-this-class")
        : kind === "EXAM"
            ? tx("common.no-exam-records-for-this-class")
            : tx("common.no-examinations-are-on-the-calendar-for-this-class");
    const filter = examinations.length ? (_jsxs("label", { className: styles.field, children: [
        _jsx("span", { children: tx("common.show") }),
        _jsxs("select", { className: styles.select, value: kind, onChange: (event) => setKind(event.target.value), children: [
            _jsx("option", { value: "ALL", children: tx("common.all") }),
            _jsx("option", { value: "SEQUENCE", children: tx("common.sequence") }),
            _jsx("option", { value: "EXAM", children: tx("common.exam") }),
        ] }),
    ] })) : null;
    return (_jsx(Section, { title: tx("common.examinations"), action: filter, children: _jsx(Card, { children: rows.length ? (_jsx(Table, { head: [tx("common.date"), tx("common.subject"), tx("common.type"), tx("common.term"), tx("common.published")], children: rows.map((exam) => (_jsxs("tr", { children: [
        _jsx("td", { children: formatDate(exam.date) }),
        _jsx("td", { children: exam.subject }),
        _jsx("td", { children: examLabel(exam) }),
        _jsx("td", { children: exam.term }),
        _jsx("td", { children: _jsx(Pill, { tone: exam.published ? "good" : "info", children: exam.published ? tx("common.published") : tx("common.scheduled") }) }),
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
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.results"), title: tx("common.published-results"), subtitle: tx("common.unpublished-marks-are-not-shown"), children: history.length > 1 ? (_jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.period") }), _jsx("select", { className: styles.select, value: period || `${performance?.student.academic_year}|${performance?.student.term}`, onChange: (event) => setPeriod(event.target.value), children: history.map((item) => (_jsxs("option", { value: `${item.academic_year}|${item.term}`, children: [item.academic_year, " \u00B7 ", tx(university ? "common.semester" : "common.term"), " ", item.term] }, `${item.academic_year}|${item.term}`))) })] })) : null }), _jsx(ChildBar, {}), !performance ? (_jsx(Card, { children: _jsx(Empty, { children: tx("common.no-published-results-for-this-student") }) })) : (_jsxs(_Fragment, { children: [_jsxs(KpiGrid, { children: [_jsx(Kpi, { label: tx("common.average"), value: performance.summary.overall_average_20 == null ? "—" : `${performance.summary.overall_average_20.toFixed(1)}/20` }), _jsx(Kpi, { label: tx("common.graded-subjects"), value: String(performance.summary.graded_courses), note: `${performance.summary.registered_courses} ${tx("common.registered").toLowerCase()}` })] }), _jsx(Section, { title: tx("common.trend"), children: _jsx(Card, { children: _jsx(TrendChart, { points: history.filter((item) => item.average_20 != null).map((item) => ({
                                    label: `${university ? "S" : "T"}${item.term}`,
                                    value: item.average_20 || 0,
                                })) }) }) }), _jsx(Card, { children: _jsx(Table, { head: [tx("common.subject"), tx("common.published-average"), tx("common.grade"), tx("common.trend")], children: performance.courses.map((course) => (_jsxs("tr", { children: [_jsx("td", { children: course.name }), _jsx("td", { children: course.average_20 == null ? "—" : `${course.average_20.toFixed(1)}/20` }), _jsx("td", { children: course.grade || "—" }), _jsx("td", { children: _jsx(Pill, { tone: course.trend === "IMPROVED" ? "good" : course.trend === "DECLINED" ? "bad" : "info", children: course.trend.replaceAll("_", " ").toLowerCase() }) })] }, course.name))) }) })] })), _jsx(Examinations, { examinations: student.examinations }, student.id)] }));
}
const feeHoldMessage = () => tx("common.fee-hold-message");
function Cards() {
    const { student } = useFamily();
    const [notice, setNotice] = useState(null);
    const downloadsAllowed = useDownloadsAllowed();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    const owing = Number(student.fees?.balance || 0) > 0;
    const periodLabel = (card) => `${card.period_type === "SEMESTER" ? tx("common.semester") : tx("common.term")} ${card.term}`;
    async function openCard(card, download) {
        if (!downloadsAllowed) {
            setNotice(downloadsDisabledMessage());
            return;
        }
        if (owing) {
            setNotice(feeHoldMessage());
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
            if (isDownloadBlocked(caught)) {
                setNotice(downloadsDisabledMessage());
                return;
            }
            const message = caught instanceof Error ? caught.message : feeHoldMessage();
            setNotice(message.toLowerCase().includes("outstanding") ? feeHoldMessage() : message);
        }
    }
    const links = (card) => (_jsxs("span", { className: styles.actions, children: [
        _jsx("a", { href: "#report-card", className: styles.link, onClick: (event) => { event.preventDefault(); void openCard(card, false); }, children: tx("common.view") }),
        _jsx("a", { href: "#report-card", className: styles.link, onClick: (event) => { event.preventDefault(); void openCard(card, true); }, children: tx("common.download") }),
    ] }));
    return (_jsxs(_Fragment, { children: [
        _jsx(PageHead, { eyebrow: tx("common.report-cards"), title: tx("common.report-cards"), subtitle: tx("common.draft-cards-stay-with-the-school-until-they-are-published") }),
        _jsx(ChildBar, {}),
        _jsx(Card, { children: student.report_cards.length ? (_jsxs(_Fragment, { children: [
            owing || notice || !downloadsAllowed ? (_jsx("p", { className: `${styles.note} ${styles.negative}`, children: notice || (!downloadsAllowed ? downloadsDisabledMessage() : feeHoldMessage()) })) : null,
            _jsx(Table, { head: [tx("common.year"), tx("common.term"), tx("common.status"), tx("common.report-card")], children: student.report_cards.map((card) => (_jsxs("tr", { children: [
                _jsx("td", { children: card.academic_year }),
                _jsx("td", { children: periodLabel(card) }),
                _jsx("td", { children: _jsx(Pill, { tone: statusTone(card.status), children: card.status }) }),
                _jsx("td", { children: links(card) }),
            ] }, card.id))) }),
        ] })) : (_jsx(Empty, { children: tx("common.no-published-report-card-yet") })) }),
        _jsx(FamilyDocuments, { student: student }),
    ] }));
}
function Attendance() {
    const { role, student, reload } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.attendance"), title: tx("common.attendance"), subtitle: `${student.attendance.marked} ${tx("common.marks-on-record")}` }), _jsx(ChildBar, {}), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: tx("common.rate"), value: formatPercent(student.attendance.rate, 1) }), _jsx(Kpi, { label: tx("common.present"), value: String(student.attendance.present) }), _jsx(Kpi, { label: tx("common.absent"), value: String(student.attendance.absent) }), _jsx(Kpi, { label: tx("common.excused"), value: String(student.attendance.excused) })] }), _jsx(Card, { children: student.attendance_rows.length ? (_jsx(Table, { head: [tx("common.date"), tx("common.subject"), tx("common.status"), tx("common.reason"), role === "PARENT" ? tx("common.action") : ""], children: student.attendance_rows.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: formatDate(row.date) }), _jsx("td", { children: row.subject }), _jsx("td", { children: _jsx(Pill, { tone: statusTone(row.status), children: row.status }) }), _jsx("td", { children: row.reason || "—" }), _jsx("td", { children: role === "PARENT" && row.status === "ABSENT" ? _jsx(Justify, { rowId: row.id, onDone: reload }) : null })] }, row.id))) })) : (_jsx(Empty, { children: tx("common.no-attendance-has-been-marked") })) })] }));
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
            setMessage(caught instanceof Error ? caught.message : tx("common.could-not-submit"));
        }
    };
    return (_jsxs("div", { className: styles.actions, children: [_jsx("input", { className: styles.search, value: reason, placeholder: tx("common.reason"), onChange: (event) => setReason(event.target.value) }), _jsx("button", { type: "button", className: styles.btn, disabled: !reason.trim(), onClick: () => void submit(), children: tx("common.explain") }), message ? _jsx("span", { className: styles.sub, children: message }) : null] }));
}
function Fees() {
    const { student } = useFamily();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.fees"), title: tx("common.school-fees"), subtitle: tx("common.balances-are-unpaid-invoices") }), _jsx(ChildBar, {}), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: tx("common.invoiced"), value: formatMoney(student.fees.invoiced) }), _jsx(Kpi, { label: tx("common.paid"), value: formatMoney(student.fees.paid) }), _jsx(Kpi, { label: tx("common.balance"), value: formatMoney(student.fees.balance) })] }), _jsx(Card, { children: student.invoices.length ? (_jsx(Table, { head: [tx("common.year"), tx("common.invoiced"), tx("common.paid"), tx("common.balance"), tx("common.status")], children: student.invoices.map((invoice) => (_jsxs("tr", { children: [_jsx("td", { children: invoice.academic_year }), _jsx("td", { children: formatMoney(invoice.total_amount) }), _jsx("td", { children: formatMoney(invoice.paid_amount) }), _jsx("td", { children: formatMoney(invoice.balance) }), _jsx("td", { children: _jsx(Pill, { tone: statusTone(invoice.status), children: invoice.status }) })] }, invoice.id))) })) : (_jsx(Empty, { children: tx("common.no-invoices-for-this-student") })) })] }));
}
function methodLabel(method) {
    if (method === "MOMO")
        return tx("common.mtn-momo");
    if (method === "ORANGE")
        return tx("common.orange-money");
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
                    ? tx("common.payment-confirmed-the-receipt-is-on-this-page")
                    : `${tx("common.payment-prefix")} ${payment.status.toLowerCase()}.`);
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
            return { error: tx("common.enter-the-child-s-admission-number") };
        if (!child || !selected)
            return { error: tx("common.that-admission-number-is-not-linked-to-a-child-with-an-open-invoice") };
        if (!phone.trim() || phone.trim().length < 8)
            return { error: tx("common.enter-the-mobile-money-number-that-will-approve-the-payment") };
        if (!Number.isFinite(value) || value <= 0 || value > selected.balance)
            return { error: tx("common.enter-an-amount-up-to-the-invoice-balance") };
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
            setNotice(tx("common.code-sent-by-0-to-1-the-payment-is-sent-only-aft").replace("{0}", String(result.channel)).replace("{1}", String(result.destination)));
        }
        catch (caught) {
            setLock(lockDetails(caught));
            setError(caught instanceof Error ? caught.message : tx("common.the-code-could-not-be-sent"));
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
            setError(prepared.error || tx("common.request-a-code-first"));
            return;
        }
        if (!code.trim()) {
            setError(tx("common.enter-the-code-that-was-sent-to-you"));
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
            setNotice(result.message || tx("common.approve-payment-request-on-your-phone"));
            reload();
        }
        catch (caught) {
            setLock(lockDetails(caught));
            setError(caught instanceof Error ? caught.message : tx("common.the-code-could-not-be-confirmed"));
        }
        finally {
            setBusy(false);
        }
    };
    return (_jsxs(Card, { children: [_jsx(CardHead, { title: tx("common.pay-with-mobile-money"), subtitle: tx("common.enter-child-admission-number-for-payment") }), _jsxs("div", { className: styles.filters, children: [_jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.admission-number") }), _jsx("input", { className: styles.search, value: admission, placeholder: "REG-00-00000", onChange: (event) => setAdmission(event.target.value) })] }), child ? (_jsx("p", { className: styles.sub, children: child.name })) : null, _jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.invoice") }), _jsx("select", { className: styles.select, value: selected?.id ?? "", onChange: (event) => setInvoiceId(event.target.value), children: openInvoices.length ? openInvoices.map((invoice) => (_jsxs("option", { value: invoice.id, children: [invoice.academic_year, " \u00B7 ", formatMoney(invoice.balance), " " + tx("common.due")] }, invoice.id))) : _jsx("option", { value: "", children: tx("common.no-open-invoice") }) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.amount-xaf") }), _jsx("input", { className: styles.search, inputMode: "numeric", value: amount, onChange: (event) => setAmount(event.target.value) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.network") }), _jsxs("select", { className: styles.select, value: provider, onChange: (event) => setProvider(event.target.value), children: [_jsx("option", { value: "MTN", children: tx("common.mtn-momo") }), _jsx("option", { value: "ORANGE", children: tx("common.orange-money") })] })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.mobile-money-number") }), _jsx("input", { className: styles.search, value: phone, placeholder: "6XXXXXXXX", onChange: (event) => setPhone(event.target.value) })] }), _jsx("button", { type: "button", className: styles.btnGhost, disabled: busy || Boolean(lock), onClick: () => void sendCode(), children: busy ? tx("common.please-wait") : tx("common.send-code") }), challengeId ? (_jsxs("label", { className: styles.field, children: [_jsx("span", { children: tx("common.confirmation-code") }), _jsx("input", { className: styles.search, value: code, inputMode: "numeric", onChange: (event) => setCode(event.target.value) })] })) : null, challengeId ? (_jsx("button", { type: "button", className: styles.btn, disabled: busy || Boolean(lock), onClick: () => void confirmCode(), children: tx("common.confirm-and-pay") })) : null] }), error ? _jsx("p", { className: styles.note, children: error }) : null, lock ? (_jsxs("p", { className: styles.note, children: [tx("common.contact-platform-administration-on"), " ", _jsx("a", { href: lock.support_whatsapp, children: tx("common.whatsapp") }), " ", tx("common.or-by"), " ", _jsx("a", { href: `mailto:${lock.support_email}`, children: tx("common.email") }), "."] })) : null, notice ? _jsx("p", { className: styles.note, children: notice }) : null] }));
}
function Payments() {
    const { student, students, role, reload } = useFamily();
    const downloadsAllowed = useDownloadsAllowed();
    if (!student)
        return _jsx(NoStudent, {});
    if (student.limited)
        return _jsx(Limited, { student: student });
    return (_jsxs(_Fragment, { children: [_jsx(PageHead, { eyebrow: tx("common.payments"), title: tx("common.payments"), subtitle: tx("common.payments-subtitle") }), _jsx(ChildBar, {}), role === "PARENT" ? _jsx(MomoPay, { students: students, reload: reload }) : null, _jsx(Card, { children: student.payments.length ? (_jsx(Table, { head: [tx("common.date"), tx("common.purpose"), tx("common.method"), tx("common.amount"), tx("common.receipt"), tx("common.status")], children: student.payments.map((payment) => (_jsxs("tr", { children: [_jsx("td", { children: formatDate(payment.created_at) }), _jsx("td", { children: payment.purpose }), _jsx("td", { children: methodLabel(payment.method) }), _jsx("td", { children: formatMoney(payment.amount) }), _jsx("td", { children: payment.receipt_number || "\u2014" }), _jsx("td", { children: _jsx(Pill, { tone: statusTone(payment.status), children: payment.status }) })] }, payment.id))) })) : (_jsx(Empty, { children: tx("common.no-payments-recorded") })) })] }));
}
function CopyNumber({ label, value }) {
    const [copied, setCopied] = useState(false);
    if (!value) {
        return (_jsx("p", { className: styles.sub, children: [label, " ", tx("common.is-not-on-file-yet")] }));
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
        _jsx("button", { type: "button", className: styles.btnGhost, onClick: () => void copy(), children: copied ? tx("common.copied") : tx("common.copy") }),
    ] }));
}
function Children() {
    const { students, setSelectedId, student } = useFamily();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const numberLabel = university ? tx("common.matriculation-number") : tx("common.admission-number");
    if (!students.length)
        return _jsx(NoStudent, {});
    return (_jsxs(_Fragment, { children: [
        _jsx(PageHead, { eyebrow: tx("common.children"), title: tx("common.my-children"), subtitle: tx("common.copy-a-child-s-0-then-use-it-when-you-pay").replace("{0}", numberLabel.toLowerCase()) }),
        _jsx("div", { className: styles.gridEven, children: students.map((item) => (_jsxs(Card, { children: [
            _jsx(CardHead, { title: item.name, subtitle: `${item.relationship} · ${item.verified ? tx("common.verified") : tx("common.not-confirmed")}` }),
            _jsx("p", { className: styles.sub, children: classLine(item) }),
            _jsx(CopyNumber, { label: numberLabel, value: item.registration_number }),
            _jsxs("p", { className: styles.sub, children: [tx("common.attendance") + " ", formatPercent(item.attendance.rate, 1), " · " + tx("common.balance") + " ", formatMoney(item.fees.balance)] }),
            _jsx("button", { type: "button", className: item.id === student?.id ? styles.btn : styles.btnGhost, onClick: () => setSelectedId(item.id), children: tx("common.view-records") }),
        ] }, item.id))) }),
    ] }));
}
export function FamilyHome() {
    return _jsx(Dashboard, {});
}
function FamilyLibrary() {
    const { role, student } = useFamily();
    return _jsx(LibraryReaderPanel, { studentId: role === "PARENT" ? student?.id : null, canReserve: role === "STUDENT" }, student?.id || "me");
}
function FamilyAssignments() {
    const { role, student } = useFamily();
    return _jsx(StudentAssignmentsPanel, { studentId: role === "PARENT" ? student?.id : null, canSubmit: role === "STUDENT" }, student?.id || "me");
}
export function FamilySection({ section }) {
    const { role } = useFamily();
    const features = useAuthStore((state) => state.authorization?.features);
    const allowed = portalLinks(role).some((link) => link.section === section && (!features || features.includes(link.feature)));
    if (!allowed) {
        return (_jsxs("div", { className: `${styles.card} ${styles.restricted}`, children: [_jsx("h1", { className: styles.title, children: tx("common.outside-your-role") }), _jsx("p", { className: styles.sub, children: tx("common.this-module-is-not-included-in-your-portal") })] }));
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
    if (section === "assignments")
        return _jsx(FamilyAssignments, {});
    if (section === "library")
        return _jsx(FamilyLibrary, {});
    return null;
}
