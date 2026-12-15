import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useRef, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import styles from "./admission.module.css";
const documentLabels = [
    { key: "birth_certificate", en: "Birth certificate", fr: "Acte de naissance" },
    { key: "id_front", en: "National ID / passport (front)", fr: "CNI / passeport (recto)" },
    { key: "id_back", en: "National ID / passport (back)", fr: "CNI / passeport (verso)" },
    { key: "report_card", en: "Latest report card", fr: "Dernier bulletin" },
    { key: "transcript", en: "Academic transcript", fr: "Relevé de notes" },
    { key: "ordinary_level", en: "GCE Ordinary Level", fr: "BEPC / O-Level" },
    { key: "advanced_level", en: "GCE Advanced Level", fr: "Baccalauréat / A-Level" },
    { key: "hnd", en: "HND / Diploma", fr: "HND / Diplôme" },
    { key: "bachelor", en: "Bachelor's degree", fr: "Licence" },
    { key: "masters", en: "Master's degree", fr: "Master" },
];
const emptyFiles = {
    id_front: null,
    id_back: null,
    report_card: null,
    transcript: null,
    birth_certificate: null,
    ordinary_level: null,
    advanced_level: null,
    hnd: null,
    bachelor: null,
    masters: null,
};
function createInitialForm(academicYear = "") {
    return {
        name: "",
        dob: "",
        gender: "",
        phone: "",
        email: "",
        birth_place: "",
        address: "",
        institution_type: "SECONDARY",
        student_category: "NEW",
        previous_school: "",
        guardian_name: "",
        guardian_phone: "",
        guardian_email: "",
        guardian_relationship: "GUARDIAN",
        guardian_address: "",
        emergency_name: "",
        emergency_phone: "",
        emergency_email: "",
        emergency_relationship: "GUARDIAN",
        emergency_address: "",
        academic_year: academicYear,
        branch_id: "",
        academic_unit_id: "",
        class_id: "",
        stream_id: "",
        track: "GENERAL",
        series: "",
        parent_id: "",
        relationship: "",
    };
}
function initials(name) {
    return name
        .split(" ")
        .filter(Boolean)
        .slice(0, 2)
        .map((part) => part[0]?.toUpperCase() || "")
        .join("");
}
function formatMoney(value) {
    return `${new Intl.NumberFormat("en-US").format(value || 0)} XAF`;
}
export default function AdmissionPage() {
    const { user } = useAuthStore();
    const lang = user?.language === "EN" ? "EN" : "FR";
    const [activeTab, setActiveTab] = useState("form");
    const [step, setStep] = useState(0);
    const configuredYear = useRef("");
    const [form, setForm] = useState(createInitialForm);
    const [files, setFiles] = useState(emptyFiles);
    const [students, setStudents] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [capacities, setCapacities] = useState([]);
    const [numbering, setNumbering] = useState(null);
    const [numberPreview, setNumberPreview] = useState(null);
    const [search, setSearch] = useState("");
    const [statusFilter, setStatusFilter] = useState("ALL");
    const [page, setPage] = useState(1);
    const [error, setError] = useState(null);
    const [success, setSuccess] = useState(null);
    const [submitting, setSubmitting] = useState(false);
    const [result, setResult] = useState(null);
    const [viewStudent, setViewStudent] = useState(null);
    const [viewDocuments, setViewDocuments] = useState([]);
    const [editStudent, setEditStudent] = useState(null);
    const [editState, setEditState] = useState({
        name: "",
        gender: "",
        status: "ACTIVE",
        phone: "",
        guardian_name: "",
    });
    const copy = {
        admission: tx("common.admission-enrollment"),
        subtitle: tx("common.complete-registration-form-live-enrollment-invoicing-and-all-student-tracking"),
        form: tx("common.admission-form"),
        students: tx("common.registered-students"),
        personal: tx("common.personal-information"),
        academic: tx("common.academic-placement"),
        guardian: tx("common.parent-guardian"),
        documents: tx("common.supporting-documents"),
        review: tx("common.review"),
        payment: tx("finance.payment"),
        continue: tx("common.continue"),
        back: tx("common.back"),
        submit: tx("auth.submit-application"),
        nextStep: tx("common.next-step"),
        view: tx("common.view"),
        edit: tx("common.edit"),
        suspend: tx("common.suspend"),
        activate: tx("common.activate"),
        save: tx("common.save-changes"),
        close: tx("common.close"),
        search: tx("common.search-student-registration-number-or-guardian"),
        allStatuses: tx("common.all-statuses"),
        totalStudents: tx("common.total-students"),
        active: tx("common.active-4"),
        inactive: tx("common.inactive-2"),
        withGuardian: tx("common.with-guardian"),
        registrationNo: tx("common.registration-no"),
        studentName: tx("common.full-name"),
        gender: tx("common.gender"),
        contact: tx("common.phone"),
        class: tx("common.class"),
        stream: tx("common.stream"),
        year: tx("common.year"),
        status: tx("common.status"),
        actions: tx("common.actions"),
        noStudents: tx("common.no-students-found"),
        capacity: tx("common.stream-capacity"),
        selectClass: tx("common.select-a-class-to-view-capacity"),
        noCapacity: tx("common.no-capacity-data"),
        invoice: tx("common.generated-invoice"),
        invoiceNote: tx("common.payment-is-processed-in-fees-invoices-no-amount-is-marked"),
        openInvoices: tx("common.open-invoices"),
        tempPassword: tx("auth.temporary-password"),
        details: tx("common.student-details"),
        documentList: tx("common.documents"),
        noDocuments: tx("common.no-documents-uploaded"),
        requiredError: tx("common.please-complete-the-required-fields-for-this-step"),
    };
    const stepLabels = [copy.personal, copy.academic, copy.guardian, copy.documents, copy.review];
    async function fetchStudents() {
        try {
            const res = await api.get("/admission/students?limit=1000");
            setStudents(res || []);
        }
        catch (err) {
            setError(err.message || "Failed to load students");
        }
    }
    async function fetchStructure() {
        try {
            const [classRes, streamRes] = await Promise.all([
                api.get("/academic/classes"),
                api.get("/academic/streams"),
            ]);
            setClasses(classRes || []);
            setStreams(streamRes || []);
        }
        catch (err) {
            setError(err.message || "Failed to load academic structure");
        }
    }
    async function fetchCapacity(classId, academicYear) {
        if (!classId) {
            setCapacities([]);
            return;
        }
        try {
            const res = await api.get(`/admission/students/0/stream-capacity?academic_year=${encodeURIComponent(academicYear)}&class_id=${classId}`);
            setCapacities(res || []);
        }
        catch {
            setCapacities([]);
        }
    }
    useEffect(() => {
        api.get("/institution/numbering").then(setNumbering).catch(() => setNumbering(null));
    }, []);
    const activeBranches = (numbering?.branches || []).filter((item) => item.is_active);
    const activeUnits = (numbering?.units || []).filter((item) => item.is_active);
    const needsUnit = Boolean(numbering?.is_university);
    useEffect(() => {
        if (step !== 1 || !form.academic_year || (needsUnit && !form.academic_unit_id)) {
            setNumberPreview(null);
            return;
        }
        const query = new URLSearchParams({ academic_year: form.academic_year });
        if (form.branch_id)
            query.set("branch_id", form.branch_id);
        if (form.academic_unit_id)
            query.set("academic_unit_id", form.academic_unit_id);
        let cancelled = false;
        api.get(`/institution/numbering/preview?${query}`)
            .then((res) => { if (!cancelled) setNumberPreview(res?.number || null); })
            .catch(() => { if (!cancelled) setNumberPreview(null); });
        return () => { cancelled = true; };
    }, [step, form.academic_year, form.branch_id, form.academic_unit_id, needsUnit]);
    useEffect(() => {
        void fetchStudents();
        void fetchStructure();
        readInstitutionAcademicYear().then((year) => {
            if (!year)
                return;
            configuredYear.current = year;
            setForm((current) => ({ ...current, academic_year: year }));
        });
    }, []);
    function updateForm(key, value) {
        setForm((current) => ({ ...current, [key]: value }));
    }
    function canContinue() {
        if (step === 0)
            return Boolean(form.name.trim() && form.dob && form.gender);
        if (step === 1)
            return Boolean(form.academic_year.trim() && form.class_id && form.stream_id && (!needsUnit || form.academic_unit_id));
        if (step === 2)
            return Boolean(form.guardian_name.trim() && form.guardian_phone.trim());
        return true;
    }
    function goNext() {
        if (!canContinue()) {
            setError(copy.requiredError);
            return;
        }
        setError(null);
        setStep((current) => Math.min(current + 1, stepLabels.length - 1));
    }
    async function submitApplication() {
        setSubmitting(true);
        setError(null);
        setSuccess(null);
        try {
            const payload = {
                student_name: form.name.trim(),
                dob: form.dob || null,
                gender: form.gender || null,
                phone: form.phone || null,
                email: form.email || null,
                birth_place: form.birth_place || null,
                address: form.address || null,
                institution_type: form.institution_type || null,
                student_category: form.student_category || null,
                previous_school: form.previous_school || null,
                guardian_name: form.guardian_name || null,
                guardian_phone: form.guardian_phone || null,
                guardian_email: form.guardian_email || null,
                guardian_relationship: form.guardian_relationship || null,
                guardian_address: form.guardian_address || null,
                emergency_name: form.emergency_name || null,
                emergency_phone: form.emergency_phone || null,
                emergency_email: form.emergency_email || null,
                emergency_relationship: form.emergency_relationship || null,
                emergency_address: form.emergency_address || null,
                academic_year: form.academic_year.trim(),
                branch_id: form.branch_id ? Number(form.branch_id) : null,
                academic_unit_id: form.academic_unit_id ? Number(form.academic_unit_id) : null,
                class_id: Number(form.class_id),
                stream_id: Number(form.stream_id),
                track: form.track || null,
                series: form.series || null,
                parent_id: form.parent_id ? Number(form.parent_id) : null,
                relationship: form.relationship || null,
            };
            const admission = await api.post("/admission/enroll", payload);
            setResult(admission);
            for (const item of documentLabels) {
                const file = files[item.key];
                if (!file)
                    continue;
                const body = new FormData();
                body.append("document_type", item.key);
                body.append("file", file);
                await api.upload(`/admission/students/${admission.student_id}/documents`, body);
            }
            setStep(stepLabels.length);
            setSuccess(lang === "FR"
                ? `Candidature enregistrée sous le numéro ${admission.registration_number}.`
                : `Application saved as ${admission.registration_number}.`);
            setForm(createInitialForm(configuredYear.current));
            setFiles(emptyFiles);
            setCapacities([]);
            await fetchStudents();
        }
        catch (err) {
            setError(err.message || "Admission failed");
        }
        finally {
            setSubmitting(false);
        }
    }
    async function toggleStatus(student) {
        try {
            await api.patch(`/admission/students/${student.id}`, {
                status: student.status === "ACTIVE" ? "INACTIVE" : "ACTIVE",
            });
            await fetchStudents();
        }
        catch (err) {
            setError(err.message || "Failed to update status");
        }
    }
    async function openView(student) {
        setViewStudent(student);
        setViewDocuments([]);
        try {
            const docs = await api.get(`/admission/students/${student.id}/documents`);
            setViewDocuments(docs || []);
        }
        catch {
            setViewDocuments([]);
        }
    }
    function openEdit(student) {
        setEditStudent(student);
        setEditState({
            name: student.name,
            gender: student.gender || "",
            status: student.status,
            phone: student.phone || "",
            guardian_name: student.guardian_name || "",
        });
    }
    async function saveEdit() {
        if (!editStudent)
            return;
        try {
            await api.patch(`/admission/students/${editStudent.id}`, {
                name: editState.name,
                gender: editState.gender || null,
                status: editState.status,
            });
            await api.patch(`/admission/students/${editStudent.id}/profile`, {
                phone: editState.phone || null,
                guardian_name: editState.guardian_name || null,
            });
            setEditStudent(null);
            await fetchStudents();
        }
        catch (err) {
            setError(err.message || "Failed to update student");
        }
    }
    const filteredStudents = students.filter((student) => {
        const matchesStatus = statusFilter === "ALL" || student.status === statusFilter;
        const needle = search.trim().toLowerCase();
        const matchesSearch = !needle ||
            [student.name, student.registration_number, student.previous_registration_number, student.guardian_name, student.phone, student.class_name]
                .filter(Boolean)
                .some((value) => String(value).toLowerCase().includes(needle));
        return matchesStatus && matchesSearch;
    });
    const pageSize = 10;
    const totalPages = Math.max(1, Math.ceil(filteredStudents.length / pageSize));
    const currentPage = Math.min(page, totalPages);
    const pagedStudents = filteredStudents.slice((currentPage - 1) * pageSize, currentPage * pageSize);
    const activeCount = students.filter((student) => student.status === "ACTIVE").length;
    const guardianCount = students.filter((student) => Boolean(student.guardian_name)).length;
    const field = (key, label, options, props = {}) => {
        const value = form[key];
        const className = `${styles.field} ${props.full ? styles.full : ""}`;
        return (_jsxs("label", { className: className, children: [_jsxs("span", { className: styles.label, children: [label, props.required ? _jsx("span", { className: styles.required, children: "*" }) : null] }), options ? (_jsxs("select", { className: styles.select, value: value, onChange: (event) => updateForm(key, event.target.value), children: [_jsx("option", { value: "", children: "\u2014" }), options.map((option) => (_jsx("option", { value: option.value, children: option.label }, option.value)))] })) : props.textarea ? (_jsx("textarea", { className: styles.textarea, value: value, placeholder: props.placeholder, onChange: (event) => updateForm(key, event.target.value) })) : (_jsx("input", { className: styles.input, type: props.type || "text", value: value, placeholder: props.placeholder, readOnly: props.readOnly, onChange: (event) => updateForm(key, event.target.value) }))] }));
    };
    return (_jsxs("div", { className: styles.page, children: [_jsx("div", { className: styles.header, children: _jsxs("div", { children: [_jsxs("div", { className: styles.eyebrow, children: ["EduSphere \u00B7 ", tx("common.student-affairs")] }), _jsx("h1", { className: styles.title, children: copy.admission }), _jsx("p", { className: styles.subtitle, children: copy.subtitle })] }) }), _jsxs("div", { className: styles.tabs, children: [_jsx("button", { type: "button", className: `${styles.tab} ${activeTab === "form" ? styles.tabActive : ""}`, onClick: () => setActiveTab("form"), children: copy.form }), _jsx("button", { type: "button", className: `${styles.tab} ${activeTab === "students" ? styles.tabActive : ""}`, onClick: () => setActiveTab("students"), children: copy.students })] }), error ? _jsx("div", { className: `${styles.alert} ${styles.alertError}`, children: error }) : null, success ? _jsx("div", { className: `${styles.alert} ${styles.alertSuccess}`, children: success }) : null, activeTab === "form" ? (_jsxs("div", { className: styles.wizardGrid, children: [_jsxs("div", { className: styles.card, children: [_jsxs("div", { className: styles.steps, children: [stepLabels.map((label, index) => (_jsxs("div", { className: `${styles.step} ${step === index ? styles.stepActive : ""} ${step > index ? styles.stepDone : ""}`, children: [_jsx("span", { className: styles.stepNumber, children: index + 1 }), label] }, label))), step === stepLabels.length ? (_jsxs("div", { className: `${styles.step} ${styles.stepDone}`, children: [_jsx("span", { className: styles.stepNumber, children: "\u2713" }), copy.payment] })) : null] }), _jsxs("div", { className: styles.cardBody, children: [step === 0 ? (_jsxs(_Fragment, { children: [_jsx("h2", { className: styles.sectionTitle, children: copy.personal }), _jsx("p", { className: styles.hint, children: tx("validation.fields-marked-with-an-asterisk-are-required") }), _jsxs("div", { className: styles.formGrid, children: [field("name", copy.studentName, undefined, { required: true, full: true, placeholder: "Jean Mbarga" }), field("dob", tx("admission.date-of-birth"), undefined, {
                                                        type: "date",
                                                        required: true,
                                                    }), field("gender", copy.gender, [
                                                        { value: "M", label: tx("admission.male") },
                                                        { value: "F", label: tx("admission.female") },
                                                        { value: "OTHER", label: tx("admission.other") },
                                                    ], { required: true }), field("phone", tx("admission.student-phone"), undefined, {
                                                        placeholder: "+237 6XX XXX XXX",
                                                    }), field("email", tx("admission.student-email"), undefined, {
                                                        type: "email",
                                                        placeholder: "student@example.com",
                                                    }), field("birth_place", tx("admission.place-of-birth"), undefined, {
                                                        placeholder: "Douala",
                                                    }), field("institution_type", tx("admission.institution-type"), [
                                                        { value: "SECONDARY", label: tx("auth.secondary") },
                                                        { value: "HIGH_SCHOOL", label: tx("common.high-school") },
                                                        { value: "TECHNICAL", label: tx("common.technical") },
                                                        { value: "COLLEGE", label: tx("common.college") },
                                                        { value: "UNIVERSITY", label: tx("common.university") },
                                                    ]), field("student_category", tx("common.student-category"), [
                                                        { value: "NEW", label: tx("common.new-student") },
                                                        { value: "TRANSFER", label: tx("common.transfer") },
                                                        { value: "CONTINUING", label: tx("common.continuing") },
                                                        { value: "RETURNING", label: tx("common.returning") },
                                                    ]), field("previous_school", tx("common.previous-school"), undefined, {
                                                        placeholder: "École polyvalente de Douala",
                                                    }), field("address", tx("common.address"), undefined, { full: true, textarea: true })] })] })) : null, step === 1 ? (_jsxs(_Fragment, { children: [_jsx("h2", { className: styles.sectionTitle, children: copy.academic }), _jsxs("div", { className: styles.formGrid, children: [field("academic_year", tx("common.academic-year"), undefined, {
                                                        required: true,
                                                        readOnly: true,
                                                        placeholder: "2026-2027",
                                                    }), activeBranches.length ? field("branch_id", tx("common.branch-main-campus-if-empty"), activeBranches.map((item) => ({ value: String(item.id), label: `${item.code} \u00B7 ${item.name}` }))) : null, needsUnit ? field("academic_unit_id", tx("common.school-or-faculty"), activeUnits.map((item) => ({ value: String(item.id), label: `${item.code} \u00B7 ${item.name}` })), { required: true }) : null, numberPreview ? (_jsxs("p", { className: `${styles.hint} ${styles.full}`, children: [tx("common.admission-number"), ": ", _jsx("strong", { children: numberPreview })] })) : null, field("class_id", copy.class, classes.map((item) => ({ value: String(item.id), label: `${item.name}${item.level ? ` · ${item.level}` : ""}` })), { required: true }), field("stream_id", copy.stream, streams.map((item) => ({ value: String(item.id), label: `${item.name} · ${item.capacity}` })), { required: true }), field("track", tx("common.track"), [
                                                        { value: "GENERAL", label: tx("common.general") },
                                                        { value: "ARTS", label: tx("common.arts") },
                                                        { value: "SCIENCES", label: tx("common.sciences") },
                                                    ]), field("series", tx("common.series"), [
                                                        { value: "A1", label: "A1" },
                                                        { value: "A2", label: "A2" },
                                                        { value: "A3", label: "A3" },
                                                        { value: "A4", label: "A4" },
                                                        { value: "C", label: "C" },
                                                        { value: "D", label: "D" },
                                                        { value: "S1", label: "S1" },
                                                        { value: "S2", label: "S2" },
                                                        { value: "S3", label: "S3" },
                                                    ]), field("parent_id", tx("common.existing-parent-id-optional"), undefined, {
                                                        placeholder: "42",
                                                    }), field("relationship", tx("common.parent-relationship"), [
                                                        { value: "FATHER", label: tx("common.father") },
                                                        { value: "MOTHER", label: tx("common.mother") },
                                                        { value: "GUARDIAN", label: tx("common.guardian") },
                                                        { value: "OTHER", label: tx("admission.other") },
                                                    ])] })] })) : null, step === 2 ? (_jsxs(_Fragment, { children: [_jsx("h2", { className: styles.sectionTitle, children: copy.guardian }), _jsxs("div", { className: styles.formGrid, children: [field("guardian_name", tx("common.guardian-full-name"), undefined, {
                                                        required: true,
                                                        full: true,
                                                        placeholder: "Marie Mbarga",
                                                    }), field("guardian_relationship", tx("common.relationship"), [
                                                        { value: "FATHER", label: tx("common.father") },
                                                        { value: "MOTHER", label: tx("common.mother") },
                                                        { value: "GUARDIAN", label: tx("common.guardian") },
                                                        { value: "OTHER", label: tx("admission.other") },
                                                    ]), field("guardian_phone", tx("common.phone"), undefined, { required: true }), field("guardian_email", "Email", undefined, { type: "email" }), field("guardian_address", tx("common.address"), undefined, { full: true, textarea: true }), field("emergency_name", tx("common.emergency-contact"), undefined, {}), field("emergency_relationship", tx("common.emergency-relationship"), [
                                                        { value: "FATHER", label: tx("common.father") },
                                                        { value: "MOTHER", label: tx("common.mother") },
                                                        { value: "GUARDIAN", label: tx("common.guardian") },
                                                        { value: "OTHER", label: tx("admission.other") },
                                                    ]), field("emergency_phone", tx("common.emergency-phone"), undefined, {}), field("emergency_email", "Email (urgence)", undefined, { type: "email" }), field("emergency_address", tx("common.emergency-address"), undefined, {
                                                        full: true,
                                                        textarea: true,
                                                    })] })] })) : null, step === 3 ? (_jsxs(_Fragment, { children: [_jsx("h2", { className: styles.sectionTitle, children: copy.documents }), _jsx("p", { className: styles.hint, children: tx("common.files-are-saved-to-the-server-after-the-student-is") }), _jsx("div", { className: styles.fileGrid, children: documentLabels.map((item) => (_jsxs("label", { className: styles.fileCard, children: [_jsx("span", { className: styles.fileName, children: lang === "FR" ? item.fr : item.en }), _jsx("input", { className: styles.fileInput, type: "file", accept: ".pdf,.jpg,.jpeg,.png", onChange: (event) => setFiles((current) => ({
                                                                ...current,
                                                                [item.key]: event.target.files?.[0] || null,
                                                            })) }), _jsx("span", { className: styles.fileMeta, children: files[item.key] ? files[item.key]?.name : tx("common.no-file-selected") })] }, item.key))) })] })) : null, step === 4 ? (_jsxs(_Fragment, { children: [_jsx("h2", { className: styles.sectionTitle, children: copy.review }), _jsxs("div", { className: styles.detailGrid, children: [_jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.studentName }), _jsx("div", { className: styles.detailValue, children: form.name || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: tx("admission.date-of-birth") }), _jsx("div", { className: styles.detailValue, children: form.dob || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.class }), _jsx("div", { className: styles.detailValue, children: classes.find((item) => String(item.id) === String(form.class_id))?.name || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.stream }), _jsx("div", { className: styles.detailValue, children: streams.find((item) => String(item.id) === String(form.stream_id))?.name || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.guardian }), _jsx("div", { className: styles.detailValue, children: form.guardian_name || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.documents }), _jsxs("div", { className: styles.detailValue, children: [Object.values(files).filter(Boolean).length, " ", tx("common.file-s")] })] })] })] })) : null, step === stepLabels.length && result ? (_jsxs(_Fragment, { children: [_jsx("h2", { className: styles.sectionTitle, children: copy.invoice }), _jsxs("div", { className: styles.receipt, children: [_jsxs("div", { className: styles.receiptRow, children: [_jsx("span", { children: copy.registrationNo }), _jsx("strong", { children: result.registration_number })] }), _jsxs("div", { className: styles.receiptRow, children: [_jsx("span", { children: copy.class }), _jsx("strong", { children: result.class_display })] }), _jsxs("div", { className: styles.receiptRow, children: [_jsx("span", { children: copy.status }), _jsx("span", { className: `${styles.badge} ${styles.badgeWarning}`, children: result.invoice_status })] }), _jsxs("div", { className: styles.receiptRow, children: [_jsx("span", { children: copy.tempPassword }), _jsx("strong", { children: result.temporary_password })] }), _jsxs("div", { className: `${styles.receiptRow} ${styles.receiptTotal}`, children: [_jsx("span", { children: tx("common.amount-due") }), _jsx("strong", { children: formatMoney(result.total_amount) })] })] }), _jsx("p", { className: styles.hint, children: copy.invoiceNote }), _jsx("button", { type: "button", className: styles.primaryBtn, onClick: () => {
                                                    window.location.href = "/fees/invoices";
                                                }, children: copy.openInvoices })] })) : null, step < stepLabels.length ? (_jsxs("div", { className: styles.inlineActions, children: [_jsx("button", { type: "button", className: styles.ghostBtn, onClick: () => setStep((current) => Math.max(0, current - 1)), disabled: step === 0, children: copy.back }), step < stepLabels.length - 1 ? (_jsx("button", { type: "button", className: styles.primaryBtn, onClick: goNext, children: copy.continue })) : (_jsx("button", { type: "button", className: styles.primaryBtn, onClick: submitApplication, disabled: submitting, children: submitting ? "…" : copy.submit }))] })) : null] })] }), _jsxs("div", { className: styles.sideStack, children: [_jsxs("div", { className: styles.card, children: [_jsx("div", { className: styles.cardHeader, children: _jsx("h2", { className: styles.cardTitle, children: copy.capacity }) }), _jsxs("div", { className: styles.cardBody, children: [form.class_id ? null : _jsx("p", { className: styles.hint, children: copy.selectClass }), form.class_id && capacities.length === 0 ? _jsx("p", { className: styles.hint, children: copy.noCapacity }) : null, capacities.map((item) => (_jsxs("div", { className: styles.capacityRow, children: [_jsx("span", { className: styles.capacityName, children: item.stream_name }), _jsxs("span", { className: styles.capacityValue, children: [item.enrolled, "/", item.capacity] }), _jsx("span", { className: `${styles.badge} ${item.status === "FULL" ? styles.badgeDanger : styles.badgeActive}`, children: item.available })] }, item.stream_id)))] })] }), _jsxs("div", { className: styles.card, children: [_jsx("div", { className: styles.cardHeader, children: _jsx("h2", { className: styles.cardTitle, children: tx("navigation.shortcuts") }) }), _jsx("div", { className: styles.cardBody, children: _jsx("button", { type: "button", className: styles.secondaryBtn, onClick: () => {
                                                setForm(createInitialForm(configuredYear.current));
                                                setFiles(emptyFiles);
                                                setResult(null);
                                                setStep(0);
                                                setSuccess(null);
                                            }, children: tx("common.new-application") }) })] })] })] })) : null, activeTab === "students" ? (_jsxs(_Fragment, { children: [_jsxs("div", { className: styles.stats, children: [_jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: copy.totalStudents }), _jsx("div", { className: `${styles.statValue} ${styles.statAccent}`, children: students.length })] }), _jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: copy.active }), _jsx("div", { className: styles.statValue, children: activeCount })] }), _jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: copy.inactive }), _jsx("div", { className: styles.statValue, children: students.length - activeCount })] }), _jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: copy.withGuardian }), _jsx("div", { className: styles.statValue, children: guardianCount })] })] }), _jsxs("div", { className: styles.card, children: [_jsxs("div", { className: styles.toolbar, children: [_jsx("input", { className: styles.searchInput, value: search, placeholder: copy.search, onChange: (event) => {
                                            setSearch(event.target.value);
                                            setPage(1);
                                        } }), _jsxs("select", { className: styles.select, value: statusFilter, onChange: (event) => {
                                            setStatusFilter(event.target.value);
                                            setPage(1);
                                        }, style: { width: 180 }, children: [_jsx("option", { value: "ALL", children: copy.allStatuses }), _jsx("option", { value: "ACTIVE", children: copy.active }), _jsx("option", { value: "INACTIVE", children: copy.inactive }), _jsx("option", { value: "TRANSFERRED", children: tx("common.transferred") }), _jsx("option", { value: "GRADUATED", children: tx("common.graduated") })] })] }), _jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { className: styles.th, children: copy.registrationNo }), _jsx("th", { className: styles.th, children: copy.studentName }), _jsx("th", { className: styles.th, children: copy.gender }), _jsx("th", { className: styles.th, children: copy.contact }), _jsx("th", { className: styles.th, children: copy.class }), _jsx("th", { className: styles.th, children: copy.year }), _jsx("th", { className: styles.th, children: copy.status }), _jsx("th", { className: styles.th, children: copy.actions })] }) }), _jsx("tbody", { children: pagedStudents.length === 0 ? (_jsx("tr", { children: _jsx("td", { className: styles.td, colSpan: 8, children: _jsx("div", { className: styles.emptyState, children: copy.noStudents }) }) })) : (pagedStudents.map((student) => (_jsxs("tr", { children: [_jsx("td", { className: styles.td, children: student.registration_number || "—" }), _jsx("td", { className: styles.td, children: _jsxs("div", { className: styles.nameCell, children: [_jsx("span", { className: styles.avatar, children: initials(student.name) }), _jsxs("div", { children: [_jsx("div", { children: student.name }), _jsx("div", { className: styles.muted, children: student.guardian_name || "—" })] })] }) }), _jsx("td", { className: styles.td, children: student.gender || "—" }), _jsx("td", { className: styles.td, children: student.phone || "—" }), _jsx("td", { className: styles.td, children: [student.class_name, student.stream_name].filter(Boolean).join(" ") || "—" }), _jsx("td", { className: styles.td, children: student.academic_year || "—" }), _jsx("td", { className: styles.td, children: _jsx("span", { className: `${styles.badge} ${student.status === "ACTIVE"
                                                                ? styles.badgeActive
                                                                : student.status === "INACTIVE"
                                                                    ? styles.badgeDanger
                                                                    : styles.badgeWarning}`, children: student.status }) }), _jsx("td", { className: styles.td, children: _jsxs("div", { className: styles.rowActions, children: [_jsx("button", { type: "button", className: styles.actionBtn, onClick: () => void openView(student), children: copy.view }), _jsx("button", { type: "button", className: styles.actionBtn, onClick: () => openEdit(student), children: copy.edit }), _jsx("button", { type: "button", className: styles.actionBtn, onClick: () => void toggleStatus(student), children: student.status === "ACTIVE" ? copy.suspend : copy.activate })] }) })] }, student.id)))) })] }) }), _jsxs("div", { className: styles.pagination, children: [_jsxs("span", { children: [filteredStudents.length === 0
                                                ? "0"
                                                : `${(currentPage - 1) * pageSize + 1}–${Math.min(currentPage * pageSize, filteredStudents.length)}`, " ", "/ ", filteredStudents.length] }), _jsxs("div", { className: styles.rowActions, children: [_jsx("button", { type: "button", className: styles.ghostBtn, disabled: currentPage <= 1, onClick: () => setPage((value) => Math.max(1, value - 1)), children: "\u2039" }), _jsx("button", { type: "button", className: styles.ghostBtn, disabled: currentPage >= totalPages, onClick: () => setPage((value) => Math.min(totalPages, value + 1)), children: "\u203A" })] })] })] })] })) : null, viewStudent ? (_jsx("div", { className: styles.modalOverlay, onMouseDown: () => setViewStudent(null), children: _jsxs("div", { className: styles.modal, onMouseDown: (event) => event.stopPropagation(), children: [_jsxs("div", { className: styles.modalHeader, children: [_jsx("h2", { className: styles.cardTitle, children: copy.details }), _jsx("button", { type: "button", className: styles.ghostBtn, onClick: () => setViewStudent(null), children: copy.close })] }), _jsxs("div", { className: styles.modalBody, children: [_jsxs("div", { className: styles.detailGrid, children: [_jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.registrationNo }), _jsx("div", { className: styles.detailValue, children: viewStudent.registration_number || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.studentName }), _jsx("div", { className: styles.detailValue, children: viewStudent.name })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.contact }), _jsx("div", { className: styles.detailValue, children: viewStudent.phone || viewStudent.email || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.guardian }), _jsx("div", { className: styles.detailValue, children: [viewStudent.guardian_name, viewStudent.guardian_phone].filter(Boolean).join(" · ") || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.class }), _jsx("div", { className: styles.detailValue, children: [viewStudent.class_name, viewStudent.stream_name, viewStudent.academic_year]
                                                        .filter(Boolean)
                                                        .join(" · ") || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: copy.status }), _jsx("div", { className: styles.detailValue, children: viewStudent.status })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: tx("common.address") }), _jsx("div", { className: styles.detailValue, children: viewStudent.address || "—" })] }), _jsxs("div", { className: styles.detailItem, children: [_jsx("div", { className: styles.detailLabel, children: tx("common.previous-school") }), _jsx("div", { className: styles.detailValue, children: viewStudent.previous_school || "—" })] })] }), _jsx("h3", { className: styles.sectionTitle, style: { marginTop: 20 }, children: copy.documentList }), viewDocuments.length === 0 ? (_jsx("p", { className: styles.hint, children: copy.noDocuments })) : (_jsx("div", { className: styles.fileGrid, children: viewDocuments.map((doc) => (_jsxs("div", { className: styles.fileCard, children: [_jsx("span", { className: styles.fileName, children: doc.file_name }), _jsx("span", { className: styles.fileMeta, children: doc.document_type })] }, doc.id))) }))] })] }) })) : null, editStudent ? (_jsx("div", { className: styles.modalOverlay, onMouseDown: () => setEditStudent(null), children: _jsxs("div", { className: styles.modal, onMouseDown: (event) => event.stopPropagation(), children: [_jsxs("div", { className: styles.modalHeader, children: [_jsx("h2", { className: styles.cardTitle, children: copy.edit }), _jsx("button", { type: "button", className: styles.ghostBtn, onClick: () => setEditStudent(null), children: copy.close })] }), _jsx("div", { className: styles.modalBody, children: _jsxs("div", { className: styles.formGrid, children: [_jsxs("label", { className: `${styles.field} ${styles.full}`, children: [_jsx("span", { className: styles.label, children: copy.studentName }), _jsx("input", { className: styles.input, value: editState.name, onChange: (event) => setEditState((current) => ({ ...current, name: event.target.value })) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { className: styles.label, children: copy.gender }), _jsxs("select", { className: styles.select, value: editState.gender, onChange: (event) => setEditState((current) => ({ ...current, gender: event.target.value })), children: [_jsx("option", { value: "", children: "\u2014" }), _jsx("option", { value: "M", children: tx("admission.male") }), _jsx("option", { value: "F", children: tx("admission.female") }), _jsx("option", { value: "OTHER", children: tx("admission.other") })] })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { className: styles.label, children: copy.status }), _jsxs("select", { className: styles.select, value: editState.status, onChange: (event) => setEditState((current) => ({ ...current, status: event.target.value })), children: [_jsx("option", { value: "ACTIVE", children: "ACTIVE" }), _jsx("option", { value: "INACTIVE", children: "INACTIVE" }), _jsx("option", { value: "TRANSFERRED", children: "TRANSFERRED" }), _jsx("option", { value: "GRADUATED", children: "GRADUATED" })] })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { className: styles.label, children: copy.contact }), _jsx("input", { className: styles.input, value: editState.phone, onChange: (event) => setEditState((current) => ({ ...current, phone: event.target.value })) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { className: styles.label, children: copy.guardian }), _jsx("input", { className: styles.input, value: editState.guardian_name, onChange: (event) => setEditState((current) => ({ ...current, guardian_name: event.target.value })) })] })] }) }), _jsxs("div", { className: styles.modalFooter, children: [_jsx("button", { type: "button", className: styles.ghostBtn, onClick: () => setEditStudent(null), children: copy.close }), _jsx("button", { type: "button", className: styles.primaryBtn, onClick: () => void saveEdit(), children: copy.save })] })] }) })) : null] }));
}
