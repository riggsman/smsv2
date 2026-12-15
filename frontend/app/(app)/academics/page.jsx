import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useCallback, useEffect, useMemo, useState } from "react";
import { classLevelForInstitution, isUniversityInstitution, periodName, periodNumbers } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { api, ApiError } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
const errorMessage = (e, fallback) => e instanceof ApiError || e instanceof Error ? e.message : fallback;
export default function AcademicsPage() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [tab, setTab] = useState("assessments");
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const [assessments, setAssessments] = useState([]);
    const [grades, setGrades] = useState([]);
    const [remarkRules, setRemarkRules] = useState([]);
    const [reportCards, setReportCards] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [students, setStudents] = useState([]);
    const [assessmentForm, setAssessmentForm] = useState({
        academic_year: "",
        class_id: 0,
        stream_id: 0,
        subject_id: 0,
        term: 1,
        sequence: "",
        type: "CA",
        date: "",
        max_mark: 20,
    });
    const [bulkForm, setBulkForm] = useState({
        academic_year: "",
        term: 1,
        class_id: 0,
        subject_id: 0,
    });
    const university = isUniversityInstitution(user?.institutionTypeCode)
        || classes.some((item) => (item.id === assessmentForm.class_id || item.id === bulkForm.class_id)
            && isUniversityInstitution(item.level));
    const [publishContext, setPublishContext] = useState(null);
    const [publishInitialized, setPublishInitialized] = useState(false);
    const [gradeForm, setGradeForm] = useState({ assessment_id: 0, student_id: 0, mark: "", max_mark: 20 });
    const [institutionLevel, setInstitutionLevel] = useState("");
    const [institutionLevelLabel, setInstitutionLevelLabel] = useState("");
    const isPlatform = user?.userType === "PLATFORM";
    const [ruleForm, setRuleForm] = useState({
        level: "SECONDARY",
        system: "/20",
        min_mark: 0,
        max_mark: 20,
        grade: "",
        grade_point: "",
        mention_fr: "",
        mention_en: "",
        remark_fr: "",
        remark_en: "",
    });
    const names = useMemo(() => {
        const map = new Map();
        classes.forEach((c) => map.set(`c${c.id}`, c.name));
        streams.forEach((s) => map.set(`s${s.id}`, s.name));
        subjects.forEach((s) => map.set(`u${s.id}`, s.name));
        students.forEach((s) => map.set(`p${s.id}`, s.name));
        return map;
    }, [classes, streams, subjects, students]);
    const label = useCallback((kind, id) => names.get(`${kind}${id}`) || `#${id}`, [names]);
    const loadAll = useCallback(async () => {
        setError(null);
        try {
            const [a, g, r, rc, c, s, u, st, publish] = await Promise.all([
                api.get("/academics/assessments"),
                isPlatform ? Promise.resolve([]) : api.get("/academics/grades"),
                api.get("/academics/remark-rules"),
                api.get("/academics/report-cards"),
                api.get("/academic/classes"),
                api.get("/academic/streams"),
                api.get("/academic/subjects"),
                api.get("/admission/students").catch(() => []),
                api.get("/academics/results/publish-context").catch(() => null),
            ]);
            setAssessments(a || []);
            setGrades(g || []);
            setRemarkRules(r || []);
            setReportCards(rc || []);
            setClasses(c || []);
            setStreams(s || []);
            setSubjects(u || []);
            setStudents(st || []);
            setPublishContext(publish);
        }
        catch (e) {
            setError(errorMessage(e, "Failed to load academics data"));
        }
    }, [isPlatform]);
    useEffect(() => {
        loadAll();
    }, [loadAll]);
    useEffect(() => {
        api.get("/institution/profile")
            .then((profile) => {
            const level = classLevelForInstitution(profile?.institution_type_code);
            setInstitutionLevel(level);
            setInstitutionLevelLabel(profile?.institution_type_name || level);
            setRuleForm((current) => ({ ...current, level }));
        })
            .catch(() => {
            setInstitutionLevel("");
            setInstitutionLevelLabel("");
        });
        readInstitutionAcademicYear().then((year) => {
            if (!year)
                return;
            setAssessmentForm((current) => ({ ...current, academic_year: current.academic_year || year }));
            setBulkForm((current) => ({ ...current, academic_year: current.academic_year || year }));
        });
    }, []);
    useEffect(() => {
        if (!publishContext || publishInitialized)
            return;
        setBulkForm((current) => ({
            ...current,
            academic_year: current.academic_year || publishContext.academic_year || "",
            term: publishContext.term ?? current.term,
        }));
        setPublishInitialized(true);
    }, [publishContext, publishInitialized]);
    const publishPeriodOptions = publishContext?.periods.length
        ? publishContext.periods.map((period) => ({
            value: period.value,
            label: `${period.label}${period.is_active ? ` · ${tx("common.active-2")}` : ""}`,
        }))
        : periodNumbers(university).map((value) => ({ value, label: periodName(university, value) }));
    const classOptions = classes.map((c) => ({ value: c.id, label: `${c.name} (${c.level})` }));
    const streamOptions = streams.map((s) => ({ value: s.id, label: s.name }));
    const subjectOptions = subjects.map((s) => ({ value: s.id, label: s.name }));
    const studentOptions = students.map((s) => ({ value: s.id, label: s.name }));
    const assessmentOptions = assessments.map((a) => ({
        value: a.id,
        label: `${label("u", a.subject_id)} · ${a.academic_year} · T${a.term} · ${a.type} · #${a.id}`,
    }));
    const run = async (action, success, fallback) => {
        setError(null);
        setNotice(null);
        try {
            await action();
            setNotice(success);
            await loadAll();
        }
        catch (e) {
            setError(errorMessage(e, fallback));
        }
    };
    const submitAssessment = (event) => {
        event.preventDefault();
        if (!assessmentForm.class_id || !assessmentForm.stream_id || !assessmentForm.subject_id) {
            setError("Choose a class, stream and subject.");
            return;
        }
        run(() => api.post("/academics/assessments", {
            academic_year: assessmentForm.academic_year,
            class_id: assessmentForm.class_id,
            stream_id: assessmentForm.stream_id,
            subject_id: assessmentForm.subject_id,
            term: assessmentForm.term,
            sequence: assessmentForm.sequence ? Number(assessmentForm.sequence) : undefined,
            type: assessmentForm.type,
            date: assessmentForm.date,
            max_mark: assessmentForm.max_mark,
        }), "Assessment created.", "Failed to create assessment");
    };
    const submitBulkPublish = (event) => {
        event.preventDefault();
        if (!bulkForm.class_id || !bulkForm.term) {
            setError(university ? "Choose a class and semester." : "Choose a class and term.");
            return;
        }
        run(() => api.post("/academics/assessments/publish-bulk", {
            academic_year: bulkForm.academic_year || undefined,
            term: bulkForm.term,
            class_id: bulkForm.class_id,
            subject_id: bulkForm.subject_id || undefined,
        }).then((res) => setNotice(`${res.published} assessment(s) published to students.`)), "", "Failed to publish results");
    };
    const submitGrade = (event) => {
        event.preventDefault();
        run(() => api.post("/academics/grades", {
            assessment_id: gradeForm.assessment_id,
            student_id: gradeForm.student_id,
            mark: Number(gradeForm.mark),
            max_mark: gradeForm.max_mark,
        }), "Grade saved.", "Failed to save grade");
    };
    const submitRule = (event) => {
        event.preventDefault();
        run(() => api.post("/academics/remark-rules", {
            level: institutionLevel,
            system: ruleForm.system,
            min_mark: ruleForm.min_mark,
            max_mark: ruleForm.max_mark,
            grade: ruleForm.grade,
            grade_point: ruleForm.system === "GPA" && ruleForm.grade_point !== "" ? Number(ruleForm.grade_point) : undefined,
            mention_fr: ruleForm.mention_fr || undefined,
            mention_en: ruleForm.mention_en || undefined,
            remark_fr: ruleForm.remark_fr || undefined,
            remark_en: ruleForm.remark_en || undefined,
        }), "Remark rule saved.", "Failed to save remark rule");
    };
    const publish = (id) => run(() => api.post(`/academics/assessments/${id}/publish`), "Assessment published.", "Failed to publish");
    const t = {
        assessments: tx("academic.assessments"),
        grades: tx("common.grades"),
        remarkRules: tx("common.remark-rules"),
        reportCards: tx("common.report-cards"),
        publish: tx("common.publish"),
        published: tx("common.published"),
        draft: tx("common.not-published"),
        noData: tx("common.no-data"),
    };
    const inputClass = "h-10 w-full rounded-md border border-input bg-background px-3 text-sm";
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("navigation.academics") }), _jsx("p", { className: "text-gray-600", children: tx("common.manage-assessments-grades-remarks-and-report-cards") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), notice && _jsx(Alert, { children: _jsx(AlertDescription, { children: notice }) }), _jsx("div", { className: "flex gap-2", children: ["assessments", "grades", "remark-rules", "report-cards"].filter((key) => key !== "grades" || !isPlatform).map((key) => (_jsx(Button, { onClick: () => setTab(key), variant: tab === key ? "default" : "outline", className: "text-sm", children: key === "assessments" ? t.assessments : key === "grades" ? t.grades : key === "remark-rules" ? t.remarkRules : t.reportCards }, key))) }), tab === "assessments" && (_jsxs("div", { className: "grid grid-cols-1 gap-6 lg:grid-cols-2", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.assessments }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "pb-2 text-left", children: tx("common.subject") }), _jsx("th", { className: "pb-2 text-left", children: tx("common.class") }), _jsx("th", { className: "pb-2 text-left", children: tx("common.year") }), _jsx("th", { className: "pb-2 text-left", children: "T" }), _jsx("th", { className: "pb-2 text-left", children: "Type" }), _jsx("th", { className: "pb-2 text-left", children: "Max" }), _jsx("th", { className: "pb-2 text-left", children: tx("common.status") })] }) }), _jsx("tbody", { children: assessments.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 7, className: "py-4 text-center text-gray-500", children: t.noData }) })) : (assessments.map((a) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: label("u", a.subject_id) }), _jsxs("td", { className: "py-2", children: [label("c", a.class_id), " \u00B7 ", label("s", a.stream_id)] }), _jsx("td", { className: "py-2", children: a.academic_year }), _jsx("td", { className: "py-2", children: a.term }), _jsxs("td", { className: "py-2", children: [a.type, a.sequence ? ` ${a.sequence}` : ""] }), _jsx("td", { className: "py-2", children: a.max_mark }), _jsx("td", { className: "py-2", children: a.published_at ? (_jsx(Badge, { variant: "secondary", children: t.published })) : (_jsx(Button, { variant: "outline", size: "sm", onClick: () => publish(a.id), children: t.publish })) })] }, a.id)))) })] }) })] }), _jsxs("div", { className: "space-y-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.new-assessment") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: submitAssessment, className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { className: "col-span-2", children: [_jsx(Label, { children: tx("common.academic-year") }), _jsx(Input, { placeholder: "2026-2027", value: assessmentForm.academic_year, onChange: (e) => setAssessmentForm({ ...assessmentForm, academic_year: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.class") }), _jsx(Select, { options: classOptions, placeholder: "Class", isClearable: false, onChange: (o) => setAssessmentForm({ ...assessmentForm, class_id: Number(o?.value ?? 0) }) })] }), _jsxs("div", { children: [_jsx(Label, { children: "Stream" }), _jsx(Select, { options: streamOptions, placeholder: "Stream", isClearable: false, onChange: (o) => setAssessmentForm({ ...assessmentForm, stream_id: Number(o?.value ?? 0) }) })] }), _jsxs("div", { className: "col-span-2", children: [_jsx(Label, { children: tx("common.subject") }), _jsx(Select, { options: subjectOptions, placeholder: "Subject", isClearable: false, onChange: (o) => setAssessmentForm({ ...assessmentForm, subject_id: Number(o?.value ?? 0) }) })] }), _jsxs("div", { children: [_jsx(Label, { children: university ? tx("common.semester") : tx("common.term") }), _jsx("select", { className: inputClass, value: assessmentForm.term, onChange: (e) => setAssessmentForm({ ...assessmentForm, term: Number(e.target.value) }), children: periodNumbers(university).map((value) => (_jsx("option", { value: value, children: periodName(university, value) }, value))) })] }), _jsxs("div", { children: [_jsx(Label, { children: "Type" }), _jsxs("select", { className: inputClass, value: assessmentForm.type, onChange: (e) => setAssessmentForm({ ...assessmentForm, type: e.target.value }), children: [_jsx("option", { value: "CA", children: "CA" }), _jsx("option", { value: "SEQUENCE", children: "Sequence" }), _jsx("option", { value: "EXAM", children: "Exam" })] })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.sequence-optional") }), _jsx(Input, { type: "number", min: 1, max: 6, value: assessmentForm.sequence, onChange: (e) => setAssessmentForm({ ...assessmentForm, sequence: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.date") }), _jsx(Input, { type: "date", value: assessmentForm.date, onChange: (e) => setAssessmentForm({ ...assessmentForm, date: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.max-mark") }), _jsx(Input, { type: "number", min: 1, value: assessmentForm.max_mark, onChange: (e) => setAssessmentForm({ ...assessmentForm, max_mark: Number(e.target.value) }) })] }), _jsx("div", { className: "col-span-2", children: _jsx(Button, { type: "submit", className: "w-full", children: tx("common.create") }) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.publish-results") }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "mb-3 text-sm text-gray-600", children: lang === "FR"
                                                    ? university
                                                        ? "Les élèves ne voient que les notes publiées. Publiez tous les résultats d'une classe pour le semestre choisi."
                                                        : "Les élèves ne voient que les notes publiées. Publiez tous les résultats d'une classe pour le trimestre choisi."
                                                    : university
                                                        ? "Students only see published marks. Publish all results for a class and semester at once."
                                                        : "Students only see published marks. Publish all results for a class and term at once." }), _jsxs("form", { onSubmit: submitBulkPublish, className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { className: "col-span-2", children: [_jsx(Label, { children: tx("common.academic-year") }), publishContext?.academic_year ? (_jsxs("div", { className: `${inputClass} flex items-center justify-between`, children: [_jsx("span", { children: publishContext.academic_year }), publishContext.is_active && (_jsx(Badge, { variant: "secondary", children: tx("common.active-3") }))] })) : (_jsx(Input, { placeholder: "2026-2027", value: bulkForm.academic_year, readOnly: true }))] }), _jsxs("div", { children: [_jsx(Label, { children: university ? tx("common.semester") : tx("common.term") }), _jsx("select", { className: inputClass, value: bulkForm.term, onChange: (e) => setBulkForm({ ...bulkForm, term: Number(e.target.value) }), children: publishPeriodOptions.map((period) => (_jsx("option", { value: period.value, children: period.label }, period.value))) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.class") }), _jsx(Select, { options: classOptions, placeholder: "Class", isClearable: false, onChange: (o) => setBulkForm({ ...bulkForm, class_id: Number(o?.value ?? 0) }) })] }), _jsxs("div", { className: "col-span-2", children: [_jsx(Label, { children: tx("common.subject-optional") }), _jsx(Select, { options: subjectOptions, placeholder: tx("common.all-subjects"), isClearable: true, onChange: (o) => setBulkForm({ ...bulkForm, subject_id: Number(o?.value ?? 0) }) })] }), _jsx("div", { className: "col-span-2", children: _jsx(Button, { type: "submit", variant: "outline", className: "w-full", children: t.publish }) })] })] })] })] })] })), tab === "grades" && !isPlatform && (_jsxs("div", { className: "grid grid-cols-1 gap-6 lg:grid-cols-2", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.grades }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "pb-2 text-left", children: tx("common.student") }), _jsx("th", { className: "pb-2 text-left", children: tx("common.subject") }), _jsx("th", { className: "pb-2 text-left", children: tx("academic.mark") })] }) }), _jsx("tbody", { children: grades.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 3, className: "py-4 text-center text-gray-500", children: t.noData }) })) : (grades.map((g) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: label("p", g.student_id) }), _jsxs("td", { className: "py-2", children: [_jsx("div", { children: label("u", g.subject_id) }), (g.assessment_type || g.assessment_sequence) && (_jsx("div", { className: "text-xs text-gray-500", children: [g.assessment_type, g.assessment_sequence ? ` ${g.assessment_sequence}` : ""].filter(Boolean).join("") }))] }), _jsxs("td", { className: "py-2", children: [g.mark, " / ", g.max_mark] })] }, g.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.enter-grade") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: submitGrade, className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: tx("academic.assessment") }), _jsx(Select, { options: assessmentOptions, placeholder: "Assessment", isClearable: false, onChange: (o) => {
                                                        const id = Number(o?.value ?? 0);
                                                        const selected = assessments.find((a) => a.id === id);
                                                        setGradeForm({ ...gradeForm, assessment_id: id, max_mark: selected?.max_mark ?? gradeForm.max_mark });
                                                    } })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.student") }), _jsx(Select, { options: studentOptions, placeholder: "Student", isClearable: false, onChange: (o) => setGradeForm({ ...gradeForm, student_id: Number(o?.value ?? 0) }) })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: tx("academic.mark") }), _jsx(Input, { type: "number", min: 0, step: "0.5", value: gradeForm.mark, onChange: (e) => setGradeForm({ ...gradeForm, mark: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.max-mark") }), _jsx(Input, { type: "number", min: 1, value: gradeForm.max_mark, onChange: (e) => setGradeForm({ ...gradeForm, max_mark: Number(e.target.value) }) })] })] }), _jsx(Button, { type: "submit", className: "w-full", children: tx("common.save") })] }) })] })] })), tab === "remark-rules" && (_jsxs("div", { className: "grid grid-cols-1 gap-6 lg:grid-cols-2", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.remarkRules }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "pb-2 text-left", children: "Level" }), _jsx("th", { className: "pb-2 text-left", children: "System" }), _jsx("th", { className: "pb-2 text-left", children: "Min" }), _jsx("th", { className: "pb-2 text-left", children: "Max" }), _jsx("th", { className: "pb-2 text-left", children: tx("academic.grade") }), _jsx("th", { className: "pb-2 text-left", children: "GPA" }), _jsx("th", { className: "pb-2 text-left", children: "Mention (EN / FR)" }), _jsx("th", { className: "pb-2 text-left", children: "Remark (EN / FR)" })] }) }), _jsx("tbody", { children: remarkRules.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 8, className: "py-4 text-center text-gray-500", children: t.noData }) })) : (remarkRules.map((r) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: r.level }), _jsx("td", { className: "py-2", children: r.system }), _jsx("td", { className: "py-2", children: r.min_mark }), _jsx("td", { className: "py-2", children: r.max_mark }), _jsx("td", { className: "py-2", children: r.grade }), _jsx("td", { className: "py-2", children: r.grade_point ?? "-" }), _jsxs("td", { className: "py-2", children: [_jsx("div", { children: r.mention_en || "-" }), _jsx("div", { className: "text-xs text-gray-500", children: r.mention_fr || "-" })] }), _jsxs("td", { className: "py-2 max-w-xs", children: [_jsx("div", { children: r.remark_en || "-" }), _jsx("div", { className: "text-xs text-gray-500", children: r.remark_fr || "-" })] })] }, r.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.add-rule") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: submitRule, className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "remark-level", children: "Level" }), _jsx(Input, { id: "remark-level", value: institutionLevelLabel, readOnly: true, "aria-readonly": true })] }), _jsxs("div", { children: [_jsx(Label, { children: "System" }), _jsxs("select", { className: inputClass, value: ruleForm.system, onChange: (e) => setRuleForm({ ...ruleForm, system: e.target.value }), children: [_jsx("option", { value: "/20", children: "/20" }), _jsx("option", { value: "/100", children: "/100" }), _jsx("option", { value: "GPA", children: "GPA (range on /100)" })] })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.min") }), _jsx(Input, { type: "number", value: ruleForm.min_mark, onChange: (e) => setRuleForm({ ...ruleForm, min_mark: Number(e.target.value) }) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.max") }), _jsx(Input, { type: "number", value: ruleForm.max_mark, onChange: (e) => setRuleForm({ ...ruleForm, max_mark: Number(e.target.value) }) })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.grade") }), _jsx(Input, { value: ruleForm.grade, placeholder: "A, B, Excellent...", onChange: (e) => setRuleForm({ ...ruleForm, grade: e.target.value }) })] }), ruleForm.system === "GPA" && (_jsxs("div", { children: [_jsx(Label, { children: "GPA points (0-4.5)" }), _jsx(Input, { type: "number", min: 0, max: 4.5, step: "0.1", value: ruleForm.grade_point, onChange: (e) => setRuleForm({ ...ruleForm, grade_point: e.target.value }) })] })), _jsxs("div", { children: [_jsx(Label, { children: "Mention FR" }), _jsx(Input, { value: ruleForm.mention_fr, onChange: (e) => setRuleForm({ ...ruleForm, mention_fr: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: "Mention EN" }), _jsx(Input, { value: ruleForm.mention_en, onChange: (e) => setRuleForm({ ...ruleForm, mention_en: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: "Remark FR" }), _jsx(Input, { value: ruleForm.remark_fr, onChange: (e) => setRuleForm({ ...ruleForm, remark_fr: e.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { children: "Remark EN" }), _jsx(Input, { value: ruleForm.remark_en, onChange: (e) => setRuleForm({ ...ruleForm, remark_en: e.target.value }) })] }), _jsx("div", { className: "col-span-2", children: _jsx(Button, { type: "submit", className: "w-full", disabled: !institutionLevel, children: tx("common.save-rule") }) })] }) })] })] })), tab === "report-cards" && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.reportCards }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "pb-2 text-left", children: tx("common.student") }), _jsx("th", { className: "pb-2 text-left", children: tx("common.year") }), _jsx("th", { className: "pb-2 text-left", children: tx("attendance.period") }), _jsx("th", { className: "pb-2 text-left", children: tx("common.average") }), _jsx("th", { className: "pb-2 text-left", children: "Rank" }), _jsx("th", { className: "pb-2 text-left", children: "Status" })] }) }), _jsx("tbody", { children: reportCards.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 6, className: "py-4 text-center text-gray-500", children: t.noData }) })) : (reportCards.map((r) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: label("p", r.student_id) }), _jsx("td", { className: "py-2", children: r.academic_year }), _jsx("td", { className: "py-2", children: periodName(university, r.term) }), _jsx("td", { className: "py-2", children: r.average?.toFixed(2) ?? "-" }), _jsx("td", { className: "py-2", children: r.rank ? (r.total_students ? `${r.rank} / ${r.total_students}` : r.rank) : "-" }), _jsx("td", { className: "py-2", children: r.status })] }, r.id)))) })] }) })] }))] }));
}
