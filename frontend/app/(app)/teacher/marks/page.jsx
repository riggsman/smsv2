import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { isUniversityInstitution, periodName, periodNumbers } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { api, ApiError } from "@/lib/api/client";
import styles from "../../marks.module.css";
const COMPONENTS = [
    { key: "CA1", type: "CA", sequence: 1, max: 20 },
    { key: "CA2", type: "CA", sequence: 2, max: 20 },
    { key: "CA3", type: "CA", sequence: 3, max: 20 },
    { key: "EXAM", type: "EXAM", sequence: null, max: 40 },
];
const grade = (total) => total >= 80 ? "A" : total >= 70 ? "B" : total >= 60 ? "C" : total >= 50 ? "D" : total >= 40 ? "E" : "F";
const initials = (name) => name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
const errorText = (error, fallback) => error instanceof ApiError || error instanceof Error ? error.message : fallback;
export default function TeacherMarksPage() {
    const { user, authorization } = useAuthStore();
    const university = isUniversityInstitution(user?.institutionTypeCode);
    const canEdit = user?.role === "TEACHER";
    const canView = canEdit || ["SCHOOL_ADMIN", "PRINCIPAL", "BURSAR", "SUPER_ADMIN"].includes(user?.role ?? "");
    const downloadsAllowed = authorization?.subscription?.allow_downloads !== false;
    const downloadsBlockedMessage = tx("subscription.downloads-are-disabled-because-your-subscription-has-expired-resubscribe-or");
    const [assignments, setAssignments] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [selected, setSelected] = useState("");
    const [term, setTerm] = useState(1);
    const [search, setSearch] = useState("");
    const [roster, setRoster] = useState([]);
    const [assessments, setAssessments] = useState([]);
    const [grades, setGrades] = useState([]);
    const [locks, setLocks] = useState([]);
    const [rows, setRows] = useState([]);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const [lastSaved, setLastSaved] = useState(tx("academic.not-saved-yet-in-this-session"));
    const active = assignments.find((item) => `${item.id}` === selected) ?? null;
    const nameOf = (list, id) => list.find((item) => item.id === id)?.name ?? `#${id}`;
    const assignmentLabel = useCallback((item) => `${nameOf(subjects, item.subject_id)} · ${nameOf(classes, item.class_id)} · ${nameOf(streams, item.stream_id)} · ${item.academic_year}`, [classes, streams, subjects]);
    const loadReference = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [teacherAssignments, classList, streamList, subjectList, assessmentList] = await Promise.all([
                canEdit ? api.get("/teachers/my-assignments") : Promise.resolve([]),
                api.get("/academic/classes"),
                api.get("/academic/streams"),
                api.get("/academic/subjects"),
                api.get("/academics/assessments?limit=1000"),
            ]);
            let options = teacherAssignments || [];
            if (!canEdit) {
                const seen = new Set();
                options = (assessmentList || []).flatMap((item) => {
                    const key = `${item.academic_year}:${item.class_id}:${item.stream_id}:${item.subject_id}`;
                    if (seen.has(key))
                        return [];
                    seen.add(key);
                    return [{
                            id: -seen.size,
                            academic_year: item.academic_year,
                            teacher_id: 0,
                            subject_id: item.subject_id,
                            class_id: item.class_id,
                            stream_id: item.stream_id,
                        }];
                });
            }
            setClasses(classList || []);
            setStreams(streamList || []);
            setSubjects(subjectList || []);
            setAssignments(options);
            setSelected((previous) => options.some((item) => `${item.id}` === previous) ? previous : `${options[0]?.id ?? ""}`);
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.could-not-load-the-mark-records")));
        }
        finally {
            setLoading(false);
        }
    }, [canEdit]);
    useEffect(() => {
        if (canView)
            void loadReference();
    }, [canView, loadReference]);
    const loadSheet = useCallback(async () => {
        if (!active || !canView)
            return;
        setError(null);
        try {
            const [enrollmentList, studentList, assessmentList, gradeList, lockList] = await Promise.all([
                api.get(`/admission/enrollments?academic_year=${encodeURIComponent(active.academic_year)}&class_id=${active.class_id}&stream_id=${active.stream_id}&status=ACTIVE&limit=1000`),
                api.get("/admission/students?limit=1000"),
                api.get(`/academics/assessments?academic_year=${encodeURIComponent(active.academic_year)}&class_id=${active.class_id}&stream_id=${active.stream_id}&subject_id=${active.subject_id}&term=${term}&limit=1000`),
                api.get(`/academics/grades?subject_id=${active.subject_id}&limit=1000`),
                api.get(`/academics/terms/locks?academic_year=${encodeURIComponent(active.academic_year)}`),
            ]);
            const studentById = new Map((studentList || []).map((student) => [student.id, student]));
            const enrolled = (enrollmentList || [])
                .map((enrollment) => studentById.get(enrollment.student_id))
                .filter((student) => !!student);
            setRoster(enrolled);
            setAssessments(assessmentList || []);
            setGrades(gradeList || []);
            setLocks(lockList || []);
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.could-not-load-the-mark-sheet")));
        }
    }, [active?.id, term, canView]);
    useEffect(() => {
        void loadSheet();
    }, [loadSheet]);
    const componentAssessment = useCallback((key) => {
        const spec = COMPONENTS.find((component) => component.key === key);
        if (!spec)
            return undefined;
        return assessments.find((item) => item.type === spec.type && (spec.sequence === null || item.sequence === spec.sequence));
    }, [assessments]);
    const missingComponents = COMPONENTS.filter((component) => !componentAssessment(component.key));
    const locked = !!active && locks.some((item) => item.academic_year === active.academic_year &&
        item.term === term &&
        item.class_id === active.class_id &&
        item.stream_id === active.stream_id &&
        item.subject_id === active.subject_id);
    useEffect(() => {
        const byKey = new Map();
        grades.forEach((item) => byKey.set(`${item.student_id}:${item.assessment_id}`, item));
        setRows((previous) => {
            const editing = new Map(previous.map((row) => [row.student.id, row]));
            return roster
                .filter((student) => student.name.toLowerCase().includes(search.toLowerCase()) || `${student.id}`.includes(search))
                .map((student) => {
                const existing = editing.get(student.id);
                if (existing?.editing && canEdit)
                    return existing;
                const marks = COMPONENTS.map((component) => {
                    const assessment = componentAssessment(component.key);
                    const saved = assessment ? byKey.get(`${student.id}:${assessment.id}`) : undefined;
                    return saved ? `${saved.mark}` : "";
                });
                return { student, marks, editing: false, original: marks };
            });
        });
    }, [roster, grades, assessments, search, componentAssessment, canEdit]);
    const isValid = (marks) => marks.every((value, index) => value !== "" && Number(value) >= 0 && Number(value) <= COMPONENTS[index].max);
    const total = (marks) => marks.every((value) => value !== "") ? marks.reduce((sum, value) => sum + Number(value), 0) : null;
    const completeCount = rows.filter((row) => isValid(row.marks)).length;
    const statusFor = (studentId) => {
        const componentIds = COMPONENTS.map((component) => componentAssessment(component.key)?.id).filter((id) => !!id);
        const studentGrades = grades.filter((item) => item.student_id === studentId && componentIds.includes(item.assessment_id));
        if (studentGrades.length === 0)
            return { label: "—", reason: null };
        if (studentGrades.some((item) => item.approval_status === "REJECTED")) {
            return {
                label: tx("status.rejected"),
                reason: studentGrades.find((item) => item.rejection_reason)?.rejection_reason ?? null,
            };
        }
        if (studentGrades.every((item) => item.approval_status === "APPROVED")) {
            return { label: tx("status.approved"), reason: null };
        }
        if (studentGrades.some((item) => item.approval_status === "SUBMITTED")) {
            return { label: tx("status.submitted"), reason: null };
        }
        return { label: tx("status.draft"), reason: null };
    };
    const updateMark = (studentId, index, value) => {
        if (!canEdit)
            return;
        setRows((previous) => previous.map((row) => row.student.id === studentId && row.editing
            ? { ...row, marks: row.marks.map((mark, markIndex) => (markIndex === index ? value : mark)) }
            : row));
    };
    const startEdit = (studentId) => {
        if (!canEdit)
            return;
        setRows((previous) => previous.map((row) => (row.student.id === studentId ? { ...row, editing: true } : row)));
    };
    const cancelEdit = (studentId) => {
        if (!canEdit)
            return;
        setRows((previous) => previous.map((row) => row.student.id === studentId ? { ...row, editing: false, marks: row.original } : row));
    };
    const createMissing = async () => {
        if (!active || !canEdit)
            return;
        setBusy(true);
        setError(null);
        try {
            const today = new Date().toISOString().slice(0, 10);
            for (const component of missingComponents) {
                await api.post("/academics/assessments", {
                    academic_year: active.academic_year,
                    class_id: active.class_id,
                    stream_id: active.stream_id,
                    subject_id: active.subject_id,
                    term,
                    sequence: component.sequence ?? undefined,
                    type: component.type,
                    date: today,
                    max_mark: component.max,
                });
            }
            setNotice(tx("academic.mark-components-created"));
            await loadSheet();
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.could-not-create-components")));
        }
        finally {
            setBusy(false);
        }
    };
    const saveRow = async (studentId) => {
        const row = rows.find((item) => item.student.id === studentId);
        if (!row || !active || !canEdit)
            return;
        if (locked) {
            setError(tx("academic.this-term-is-locked-marks-are-read-only"));
            return;
        }
        if (!isValid(row.marks)) {
            setError(tx("validation.enter-a-valid-mark-for-every-component"));
            return;
        }
        setBusy(true);
        setError(null);
        try {
            const existing = new Map(grades.map((item) => [`${item.student_id}:${item.assessment_id}`, item]));
            for (let index = 0; index < COMPONENTS.length; index++) {
                const assessment = componentAssessment(COMPONENTS[index].key);
                if (!assessment)
                    continue;
                const mark = Number(row.marks[index]);
                const saved = existing.get(`${studentId}:${assessment.id}`);
                if (saved) {
                    if (saved.mark !== mark)
                        await api.patch(`/academics/grades/${saved.id}`, { mark });
                }
                else {
                    await api.post("/academics/grades", {
                        assessment_id: assessment.id,
                        student_id: studentId,
                        mark,
                        max_mark: assessment.max_mark,
                    });
                }
            }
            setNotice(tx("academic.marks-saved"));
            setLastSaved(new Date().toLocaleTimeString());
            await loadSheet();
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.could-not-save-marks")));
        }
        finally {
            setBusy(false);
        }
    };
    const validateAll = () => {
        const invalid = rows.reduce((count, row) => count +
            COMPONENTS.filter((_, index) => row.marks[index] === "" || Number(row.marks[index]) < 0 || Number(row.marks[index]) > COMPONENTS[index].max).length, 0);
        setNotice(invalid
            ? tx("academic.invalid-mark-s-are-missing-or-out-of-range").replace("${invalid}", String(invalid))
            : tx("academic.validation-passed"));
    };
    const submitAll = async () => {
        if (!active || !canEdit)
            return;
        const invalid = rows.reduce((count, row) => count +
            COMPONENTS.filter((_, index) => row.marks[index] === "" || Number(row.marks[index]) < 0 || Number(row.marks[index]) > COMPONENTS[index].max).length, 0);
        if (invalid) {
            setError(tx("academic.invalid-mark-s-must-be-completed-before-submission").replace("${invalid}", String(invalid)));
            return;
        }
        setBusy(true);
        setError(null);
        try {
            const result = await api.post("/academics/grades/submit", {
                academic_year: active.academic_year,
                term,
                class_id: active.class_id,
                stream_id: active.stream_id,
                subject_id: active.subject_id,
            });
            setNotice(tx("academic.result-submitted-mark-s-submitted-for-approval").replace("${result.submitted}", String(result.submitted)));
            await loadSheet();
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.could-not-submit-marks")));
        }
        finally {
            setBusy(false);
        }
    };
    const exportCsv = async () => {
        if (!downloadsAllowed) {
            setError(downloadsBlockedMessage);
            return;
        }
        if (!active)
            return;
        const params = new URLSearchParams({
            academic_year: active.academic_year,
            term: String(term),
            class_id: String(active.class_id),
            stream_id: String(active.stream_id),
            subject_id: String(active.subject_id),
        });
        if (search.trim())
            params.set("search", search.trim());
        try {
            await api.download(`/exports/marks?${params.toString()}`, "mark-sheet.csv");
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.could-not-submit-marks")));
        }
    };
    const downloadClassList = async () => {
        if (!downloadsAllowed) {
            setError(downloadsBlockedMessage);
            return;
        }
        if (!active)
            return;
        const params = new URLSearchParams({
            academic_year: active.academic_year,
            class_id: String(active.class_id),
            stream_id: String(active.stream_id),
        });
        try {
            await api.download(`/class-lists?${params.toString()}`, `class-list-${nameOf(classes, active.class_id)}-${nameOf(streams, active.stream_id)}.xlsx`);
        }
        catch (caught) {
            setError(errorText(caught, tx("academic.download-class-list")));
        }
    };
    if (!canView) {
        return (_jsxs("div", { className: styles.page, children: [_jsx("h1", { className: styles.title, children: tx("academic.mark-registration") }), _jsx("div", { className: styles.info, children: tx("academic.mark-registration-is-for-teachers-and-school-administrators-with-access") })] }));
    }
    return (_jsxs("div", { className: styles.page, children: [_jsxs("div", { className: styles.heading, children: [_jsxs("div", { children: [_jsx("div", { className: styles.eyebrow, children: canEdit ? tx("navigation.teacher-workspace") : tx("academic.read-only-record") }), _jsx("h1", { className: styles.title, children: tx("academic.student-mark-registration") }), _jsx("p", { className: styles.subtitle, children: tx("academic.review-ca-1-3-out-of-20-and-the-exam") })] }), _jsxs("div", { className: styles.actions, children: [_jsxs("button", { className: styles.btn, onClick: downloadClassList, disabled: !active || !downloadsAllowed, children: ["\u2193 ", tx("academic.download-class-list")] }), _jsxs("button", { className: styles.btn, onClick: exportCsv, disabled: rows.length === 0 || !downloadsAllowed, children: ["\u2193 ", tx("common.export-mark-sheet")] }), _jsxs("button", { className: styles.btn, onClick: () => setNotice(tx("academic.check-each-component-against-the-approved-mark-sheet")), children: ["? ", tx("common.help-guide")] })] })] }), !downloadsAllowed && (_jsxs("div", { className: styles.info, children: [downloadsBlockedMessage, " ", _jsx(Link, { href: "/subscription", className: "font-medium underline", children: tx("common.manage-subscription") })] })), !canEdit && (_jsx("div", { className: styles.readOnly, children: tx("academic.read-only-view-school-administrators-can-review-marks-but-cannot") })), error && _jsx("div", { className: styles.error, children: error }), notice && _jsx("div", { className: styles.notice, children: notice }), loading ? (_jsx("div", { className: styles.info, children: tx("common.loading-2") })) : assignments.length === 0 ? (_jsx("div", { className: styles.info, children: canEdit
                    ? tx("academic.you-have-no-course-assignments-for-the-current-year")
                    : tx("academic.no-mark-records-are-available-yet") })) : (_jsxs(_Fragment, { children: [_jsxs("section", { className: styles.stats, children: [_jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: tx("academic.students-on-class-list") }), _jsx("div", { className: styles.statValue, children: roster.length }), _jsx("div", { className: styles.statSub, children: active ? `${nameOf(classes, active.class_id)} · ${nameOf(streams, active.stream_id)}` : "" })] }), _jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: tx("academic.students-with-complete-marks") }), _jsx("div", { className: `${styles.statValue} ${styles.green}`, children: completeCount }), _jsx("div", { className: styles.statSub, children: tx("academic.all-assessment-components-entered") })] }), _jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: tx("academic.marks-requiring-attention") }), _jsx("div", { className: `${styles.statValue} ${styles.orange}`, children: roster.length - completeCount }), _jsx("div", { className: styles.statSub, children: tx("academic.missing-or-invalid-entries") })] }), _jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: tx("academic.registration-status") }), _jsx("div", { className: `${styles.statValue} ${styles.statValueSmall}`, children: locked ? tx("status.locked") : canEdit ? tx("common.open-2") : tx("common.read-only") }), _jsx("div", { className: styles.statSub, children: locked ? tx("academic.set-by-the-principal") : canEdit ? tx("academic.draft-in-progress") : tx("common.review-access-only") })] })] }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsxs("div", { children: [_jsx("h2", { className: styles.panelTitle, children: active ? `${nameOf(subjects, active.subject_id)} · ${nameOf(classes, active.class_id)} ${nameOf(streams, active.stream_id)}` : "—" }), _jsx("p", { className: styles.panelSub, children: active
                                                    ? `${active.academic_year} · ${nameOf(subjects, active.subject_id)} · ${canEdit ? tx("academic.assigned-course") : tx("common.record-view")}`
                                                    : "" })] }), _jsx("span", { className: `${styles.status} ${locked ? "" : styles.statusOpen}`, children: locked ? "● " + tx("academic.term-locked") : "● " + tx("academic.mark-entry-open") })] }), _jsxs("div", { className: styles.toolbar, children: [_jsxs("div", { className: styles.field, children: [_jsx("label", { htmlFor: "assignment", children: tx("academic.course-offering") }), _jsx("select", { id: "assignment", className: styles.control, value: selected, onChange: (event) => setSelected(event.target.value), children: assignments.map((item) => (_jsx("option", { value: item.id, children: assignmentLabel(item) }, item.id))) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { htmlFor: "period", children: tx("academic.assessment-period") }), _jsx("select", { id: "period", className: styles.control, value: term, onChange: (event) => setTerm(Number(event.target.value)), children: periodNumbers(university).map((value) => (_jsx("option", { value: value, children: university ? periodName(true, value) : tx(`academic.term-${value}`) }, value))) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { htmlFor: "search", children: tx("academic.search-student") }), _jsx("input", { id: "search", className: styles.control, value: search, onChange: (event) => setSearch(event.target.value), placeholder: tx("common.name-or-student-id") })] }), _jsx("button", { className: styles.btn, onClick: () => setSearch(""), children: tx("common.clear-filters") })] }), missingComponents.length > 0 && active && canEdit && (_jsxs("div", { className: styles.notice, children: [_jsxs("span", { children: [tx("academic.missing-components"), " ", missingComponents.map((component) => component.key).join(", ")] }), _jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: createMissing, disabled: busy || locked, children: tx("academic.create-components") })] })), _jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: tx("common.student") }), COMPONENTS.map((component) => (_jsxs("th", { children: [component.key, " ", _jsxs("span", { className: styles.outof, children: ["/", component.max] })] }, component.key))), _jsxs("th", { children: [tx("common.total"), " ", _jsx("span", { className: styles.outof, children: "/100" })] }), _jsx("th", { children: tx("academic.grade") }), _jsx("th", { children: tx("academic.entry") }), _jsx("th", { children: tx("subscription.action") })] }) }), _jsxs("tbody", { children: [rows.length === 0 && (_jsx("tr", { children: _jsx("td", { colSpan: COMPONENTS.length + 5, className: styles.tableFoot, children: tx("common.no-students-enrolled-for-this-class-and-stream") }) })), rows.map((row) => {
                                                    const totalMark = total(row.marks);
                                                    const status = statusFor(row.student.id);
                                                    const complete = isValid(row.marks);
                                                    return (_jsxs("tr", { children: [_jsx("td", { children: _jsxs("div", { className: styles.student, children: [_jsx("div", { className: styles.avatar, children: initials(row.student.name) }), _jsxs("div", { children: [_jsx("span", { className: styles.studentName, children: row.student.name }), _jsxs("span", { className: styles.studentId, children: ["ID ", row.student.id] })] })] }) }), COMPONENTS.map((component, index) => {
                                                                const invalid = row.marks[index] !== "" && (Number(row.marks[index]) < 0 || Number(row.marks[index]) > component.max);
                                                                return (_jsx("td", { children: _jsx("input", { type: "number", min: 0, max: component.max, value: row.marks[index], disabled: !canEdit || !row.editing || locked || !componentAssessment(component.key), onChange: (event) => updateMark(row.student.id, index, event.target.value), className: `${styles.mark} ${invalid ? styles.invalid : ""}`, "aria-label": `${component.key} ${row.student.name}` }) }, component.key));
                                                            }), _jsx("td", { className: styles.total, children: totalMark === null ? "—" : totalMark.toFixed(1) }), _jsx("td", { children: totalMark === null ? (_jsx("span", { className: styles.pending, children: tx("status.pending") })) : (_jsx("span", { className: styles.grade, children: grade(totalMark) })) }), _jsxs("td", { children: [_jsx("span", { className: `${styles.rowState} ${complete ? styles.saved : ""}`, children: complete ? "● " + tx("status.complete") : "○ " + tx("status.incomplete") }), _jsx("div", { className: styles.statSub, children: status.label }), status.reason && _jsx("div", { className: styles.error, children: status.reason })] }), _jsx("td", { children: !canEdit ? (_jsx("span", { className: styles.readOnly, children: tx("common.view-only") })) : row.editing ? (_jsxs("div", { className: styles.actions, children: [_jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => saveRow(row.student.id), disabled: busy || locked, children: tx("common.save") }), _jsx("button", { className: styles.btn, onClick: () => cancelEdit(row.student.id), disabled: busy, children: tx("common.cancel") })] })) : (_jsxs("button", { className: styles.btn, onClick: () => startEdit(row.student.id), disabled: locked, children: ["\u270E ", tx("common.edit")] })) })] }, row.student.id));
                                                })] })] }) }), _jsxs("div", { className: styles.tableFoot, children: [_jsxs("div", { className: styles.legend, children: [_jsxs("span", { children: [_jsx("i", { className: styles.dot }), " ", tx("status.complete")] }), _jsxs("span", { children: [_jsx("i", { className: styles.dotGray }), " ", tx("status.incomplete")] })] }), _jsxs("span", { children: [tx("common.showing"), " ", rows.length, " ", tx("academic.student-s")] })] })] }), _jsxs("div", { className: styles.bottom, children: [_jsxs("p", { children: [tx("academic.last-saved"), " ", _jsx("b", { children: lastSaved })] }), canEdit ? (_jsxs("div", { className: styles.bottomActions, children: [_jsx("button", { className: styles.btn, onClick: validateAll, disabled: rows.length === 0, children: tx("academic.validate-marks") }), _jsxs("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: submitAll, disabled: busy || locked || rows.length === 0, children: [tx("academic.submit-for-approval"), " \u2192"] })] })) : (_jsx("span", { className: styles.readOnly, children: tx("academic.marks-cannot-be-changed-from-an-administrator-view") }))] })] }))] }));
}
