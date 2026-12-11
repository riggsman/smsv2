import { jsxs as _jsxs, jsx as _jsx } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYears } from "@/lib/academic/current-year";
import { isUniversityInstitution, periodNumbers } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import styles from "../../admin.module.css";
export default function TermLocksPage() {
    const { user } = useAuthStore();
    const university = isUniversityInstitution(user?.institutionTypeCode);
    const canEdit = ["SCHOOL_ADMIN", "PRINCIPAL"].includes(user?.role ?? "");
    const [locks, setLocks] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [form, setForm] = useState({ academic_year: "", term: "1", class_id: "", stream_id: "", subject_id: "" });
    const [catalogYears, setCatalogYears] = useState([]);
    const [message, setMessage] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(true);
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [lockRows, classRows, streamRows, subjectRows] = await Promise.all([
                api.get("/academics/terms/locks"),
                api.get("/academic/classes"),
                api.get("/academic/streams"),
                api.get("/academic/subjects"),
            ]);
            setLocks(lockRows);
            setClasses(classRows);
            setStreams(streamRows);
            setSubjects(subjectRows);
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not load term locks");
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => { void load(); }, [load]);
    useEffect(() => {
        readInstitutionAcademicYears().then((catalog) => {
            setCatalogYears(catalog.years);
            const value = catalog.academic_year || catalog.years[0] || "";
            if (value)
                setForm((current) => ({ ...current, academic_year: current.academic_year || value }));
        });
    }, []);
    const nameOf = (options, id) => options.find((item) => item.id === id)?.name ?? `#${id}`;
    const visibleLocks = catalogYears.length
        ? locks.filter((lock) => catalogYears.includes(lock.academic_year))
        : [];
    const years = useMemo(() => Array.from(new Set(visibleLocks.map((lock) => lock.academic_year))).sort(), [visibleLocks]);
    const submit = async (action) => {
        setMessage(null);
        setError(null);
        try {
            const result = await api.post(`/academics/terms/${action}`, {
                academic_year: form.academic_year,
                term: Number(form.term),
                class_id: Number(form.class_id),
                stream_id: Number(form.stream_id),
                subject_id: Number(form.subject_id),
            });
            setMessage(result.message);
            await load();
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : `Could not ${action} term`);
        }
    };
    const unlock = async (lock) => {
        setMessage(null);
        setError(null);
        try {
            const result = await api.post("/academics/terms/unlock", {
                academic_year: lock.academic_year,
                term: lock.term,
                class_id: lock.class_id,
                stream_id: lock.stream_id,
                subject_id: lock.subject_id,
            });
            setMessage(result.message);
            await load();
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not unlock term");
        }
    };
    return (_jsxs("div", { className: styles.page, children: [_jsxs("div", { className: styles.crumb, children: ["EduSphere / ", tx("navigation.tenant-workspace"), " / ", tx("common.term-locks")] }), _jsx("div", { className: styles.head, children: _jsxs("div", { children: [_jsxs("div", { className: `${styles.tag} ${styles.tagTenant}`, children: ["TENANT VIEW \u00B7 ", user?.institutionName || "INSTITUTION"] }), _jsx("h1", { children: tx("common.term-locks") }), _jsx("p", { children: tx("common.freeze-or-reopen-grade-entry-for-a-class-stream-and") })] }) }), !canEdit && _jsx("div", { className: styles.notice, children: tx("common.only-school-administrators-and-principals-can-change-term-locks") }), message && _jsx("div", { className: styles.notice, children: message }), error && _jsx("div", { className: styles.error, children: error }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: tx("common.lock-configuration") }), _jsxs("span", { className: `${styles.pill} ${styles.pillAmber}`, children: [visibleLocks.length, " active locks"] })] }), _jsxs("div", { className: styles.formGrid, children: [_jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Academic year" }), _jsxs("select", { className: styles.input, value: form.academic_year, disabled: !canEdit, onChange: (event) => setForm({ ...form, academic_year: event.target.value }), children: catalogYears.map((item) => _jsx("option", { value: item, children: item }, item)) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: university ? "Semester" : "Term" }), _jsx("select", { className: styles.input, value: form.term, disabled: !canEdit, onChange: (event) => setForm({ ...form, term: event.target.value }), children: periodNumbers(university).map((value) => _jsx("option", { value: String(value), children: value }, value)) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Class" }), _jsxs("select", { className: styles.input, value: form.class_id, disabled: !canEdit, onChange: (event) => setForm({ ...form, class_id: event.target.value }), children: [_jsx("option", { value: "", children: "Select class" }), classes.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Stream" }), _jsxs("select", { className: styles.input, value: form.stream_id, disabled: !canEdit, onChange: (event) => setForm({ ...form, stream_id: event.target.value }), children: [_jsx("option", { value: "", children: "Select stream" }), streams.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }), _jsxs("div", { className: `${styles.field} ${styles.fieldFull}`, children: [_jsx("label", { children: "Subject" }), _jsxs("select", { className: styles.input, value: form.subject_id, disabled: !canEdit, onChange: (event) => setForm({ ...form, subject_id: event.target.value }), children: [_jsx("option", { value: "", children: "Select subject" }), subjects.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] })] }), canEdit && _jsxs("div", { className: styles.formActions, children: [_jsx("button", { className: styles.btn, onClick: () => void submit("unlock"), children: tx("common.reopen-term") }), _jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => void submit("lock"), children: tx("common.lock-term") })] })] }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: tx("common.active-locks") }), _jsxs("span", { className: `${styles.pill} ${styles.pillBlue}`, children: [years.length, " academic years"] })] }), loading ? _jsx("div", { className: styles.empty, children: "Loading\u2026" }) : visibleLocks.length === 0 ? _jsx("div", { className: styles.empty, children: tx("academic.no-terms-are-locked") }) : (_jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: tx("academic.academic-year") }), _jsx("th", { children: tx("common.term") }), _jsx("th", { children: tx("common.class") }), _jsx("th", { children: tx("common.stream") }), _jsx("th", { children: tx("common.subject") }), _jsx("th", { children: tx("common.locked-at") }), canEdit && _jsx("th", { children: tx("common.actions") })] }) }), _jsx("tbody", { children: visibleLocks.map((lock) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: lock.academic_year }) }), _jsx("td", { children: lock.term }), _jsx("td", { children: nameOf(classes, lock.class_id) }), _jsx("td", { children: nameOf(streams, lock.stream_id) }), _jsx("td", { children: nameOf(subjects, lock.subject_id) }), _jsx("td", { children: lock.locked_at ? new Date(lock.locked_at).toLocaleString() : "—" }), canEdit && _jsx("td", { children: _jsx("button", { className: `${styles.btn} ${styles.btnSmall} ${styles.btnDanger}`, onClick: () => void unlock(lock), children: tx("common.unlock") }) })] }, lock.id))) })] }) }))] })] }));
}
