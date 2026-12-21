import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useRef, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { classSchema, streamSchema, classroomSchema, subjectSchema } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
export default function AcademicStructure() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("classes");
    // State
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [listClassId, setListClassId] = useState("");
    const [listStreamId, setListStreamId] = useState("");
    const [classrooms, setClassrooms] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [curriculum, setCurriculum] = useState(null);
    const [importing, setImporting] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [uploadSummary, setUploadSummary] = useState(null);
    const [courseUploading, setCourseUploading] = useState(false);
    const [courseTemplateSummary, setCourseTemplateSummary] = useState(null);
    const [isUniversity, setIsUniversity] = useState(false);
    const [institutionLevel, setInstitutionLevel] = useState("");
    const [institutionLevelLabel, setInstitutionLevelLabel] = useState("");
    const [sections, setSections] = useState([]);
    const [classForms, setClassForms] = useState([]);
    // Campuses (school branches): shown only when the school has branches.
    const [branchInfo, setBranchInfo] = useState({ branches: [], restricted: false });
    const fileInputRef = useRef(null);
    const courseFileInputRef = useRef(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    // Forms
    const classForm = useForm({
        resolver: zodResolver(classSchema),
        defaultValues: { name: "", section: "", level: "PRIMARY", cycle: "" },
    });
    const streamForm = useForm({
        resolver: zodResolver(streamSchema),
        defaultValues: { name: "", capacity: 45 },
    });
    const classroomForm = useForm({
        resolver: zodResolver(classroomSchema),
        defaultValues: { name: "", capacity: 45, block: "" },
    });
    const subjectForm = useForm({
        resolver: zodResolver(subjectSchema),
        defaultValues: { name: "", code: "", cycle: "", credits: 1, coefficient: 1 },
    });
    useEffect(() => {
        fetchAll();
    }, []);
    useEffect(() => {
        api
            .get("/institution/profile")
            .then((profile) => {
            const code = (profile?.institution_type_code || "").trim().toUpperCase().replace(/[\s-]+/g, "_");
            const level = code === "PRIMARY"
                ? "PRIMARY"
                : code === "UNIVERSITY" || code === "HIGHER_EDUCATION"
                    ? "UNIVERSITY"
                    : code
                        ? "SECONDARY"
                        : "";
            setIsUniversity(level === "UNIVERSITY");
            setInstitutionLevel(level);
            setInstitutionLevelLabel(profile?.institution_type_name || level);
            classForm.setValue("level", level);
        })
            .catch(() => setIsUniversity(false));
    }, []);
    const applySectionOptions = (rows) => {
        const list = Array.isArray(rows) ? rows : [];
        setSections(list);
        const current = classForm.getValues("section");
        if (!list.some((item) => item.code === current)) {
            classForm.setValue("section", list[0]?.code || "");
        }
    };
    const fetchAll = async () => {
        setLoading(true);
        let loadError = null;
        const sectionsRequest = api
            .get("/academic/sections")
            .then((rows) => applySectionOptions(rows))
            .catch(() => setSections([]));
        api.get("/institution/branches").then((info) => setBranchInfo(info || { branches: [], restricted: false })).catch(() => undefined);
        const formsRequest = api
            .get("/academic/class-forms")
            .then((rows) => setClassForms(Array.isArray(rows) ? rows : []))
            .catch(() => setClassForms([]));
        try {
            const [cRes, sRes, crRes, suRes, cuRes] = await Promise.all([
                api.get("/academic/classes"),
                api.get("/academic/streams"),
                api.get("/academic/classrooms"),
                api.get("/academic/subjects"),
                api.get("/curriculum/gce/overview"),
            ]);
            setClasses(cRes || []);
            setStreams(sRes || []);
            setClassrooms(crRes || []);
            setSubjects(suRes || []);
            setCurriculum(cuRes || null);
        }
        catch (e) {
            loadError = e.message || "Failed to load academic structure";
        }
        await Promise.all([sectionsRequest, formsRequest]);
        setError(loadError);
        setLoading(false);
    };
    const handleClassSubmit = async (values) => {
        try {
            const { branch_id: branch, ...rest } = values;
            await api.post("/academic/classes", { ...rest, level: institutionLevel, ...(branch ? { branch_id: Number(branch) } : {}) });
            classForm.reset({ name: "", section: values.section, level: institutionLevel, cycle: values.cycle });
            await fetchAll();
        }
        catch (e) {
            setError(e.message || "Failed to create class");
        }
    };
    const handleStreamSubmit = async (values) => {
        try {
            await api.post("/academic/streams", values);
            streamForm.reset();
            await fetchAll();
        }
        catch (e) {
            setError(e.message || "Failed to create stream");
        }
    };
    const handleClassroomSubmit = async (values) => {
        try {
            await api.post("/academic/classrooms", values);
            classroomForm.reset();
            await fetchAll();
        }
        catch (e) {
            setError(e.message || "Failed to create classroom");
        }
    };
    const handleSubjectSubmit = async (values) => {
        try {
            await api.post("/academic/subjects", values);
            subjectForm.reset();
            await fetchAll();
        }
        catch (e) {
            setError(e.message || "Failed to create subject");
        }
    };
    const handleCurriculumImport = async () => {
        setImporting(true);
        try {
            const result = await api.post("/curriculum/gce/import", { activate_series: true });
            setCurriculum(result.overview);
            await fetchAll();
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to import GCE curriculum");
        }
        finally {
            setImporting(false);
        }
    };
    const handleTemplateDownload = async () => {
        try {
            await api.download("/curriculum/gce/template", "gce_course_import_template.xlsx");
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to download template");
        }
    };
    const handleTemplateUpload = async (event) => {
        const file = event.target.files?.[0];
        if (!file)
            return;
        setUploading(true);
        try {
            const form = new FormData();
            form.append("file", file);
            const result = await api.upload("/curriculum/gce/upload?import_to_school=true&activate_series=true", form);
            setUploadSummary(`Courses: ${result.courses_created} created / ${result.courses_updated} updated · ` +
                `Series: ${result.series_created} created / ${result.series_updated} updated · ` +
                `Relationships: ${result.relationships_created} created / ${result.relationships_updated} updated`);
            await fetchAll();
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to upload template");
        }
        finally {
            setUploading(false);
            event.target.value = "";
        }
    };
    const handleCourseTemplateDownload = async () => {
        try {
            await api.download("/curriculum/template", isUniversity ? "university_course_template.xlsx" : "gce_course_import_template.xlsx");
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to download course template");
        }
    };
    const handleCourseTemplateUpload = async (event) => {
        const file = event.target.files?.[0];
        if (!file)
            return;
        setCourseUploading(true);
        try {
            const form = new FormData();
            form.append("file", file);
            const result = await api.upload("/curriculum/upload", form);
            setCourseTemplateSummary(`Courses: ${result.courses_created} created / ${result.courses_updated} updated · ` +
                `Subjects: ${result.subjects_created} created / ${result.subjects_updated} updated · ` +
                `Offerings: ${result.offerings_created} created / ${result.offerings_updated} updated · ` +
                `Skipped: ${result.skipped_rows}`);
            await fetchAll();
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to upload course template");
        }
        finally {
            setCourseUploading(false);
            event.target.value = "";
        }
    };
    const t = {
        classes: tx("common.classes"),
        streams: tx("common.streams"),
        classrooms: tx("common.classrooms"),
        subjects: tx("common.subjects"),
        curriculum: tx("academic.gce-curriculum"),
        import: tx("academic.import-gce-curriculum"),
        download: tx("academic.download-excel-template"),
        upload: tx("common.upload-completed-template"),
        courseTemplate: tx("common.course-subject-template"),
        courseTemplateHint: isUniversity
            ? tx("common.download-the-standard-university-structure-fill-it-then-upload-it")
            : tx("common.download-the-gce-template-add-2nd-cycle-course-offerings-then"),
        add: tx("common.add"),
        edit: tx("common.edit"),
        delete: tx("common.delete"),
        name: tx("common.name"),
        capacity: tx("common.capacity"),
        section: tx("common.section"),
        level: tx("common.level"),
        cycle: tx("common.cycle"),
        code: tx("common.code"),
        block: tx("common.block"),
        actions: tx("common.actions"),
        course: tx("common.course"),
        series: tx("common.series"),
        requirements: tx("academic.course-requirements"),
        noData: tx("common.no-data"),
        importHint: tx("common.imports-o-level-and-a-level-courses-plus-the-series"),
    };
    const selectedCycle = classForm.watch("cycle");
    const cycles = [...new Set(classForms.map((item) => item.cycle))];
    const formsForCycle = classForms.filter((item) => item.cycle === selectedCycle);
    useEffect(() => {
        const current = classForm.getValues("name");
        if (current && !formsForCycle.some((item) => item.name === current)) {
            classForm.setValue("name", "");
        }
    }, [selectedCycle, classForms]);
    const selectClass = "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm";
    const downloadClassList = async () => {
        if (!listClassId || !listStreamId) {
            setError(tx("academic.select-class-and-stream"));
            return;
        }
        setError(null);
        try {
            const params = new URLSearchParams({ class_id: listClassId, stream_id: listStreamId });
            const className = classes.find((item) => String(item.id) === listClassId)?.name || "class";
            const streamName = streams.find((item) => String(item.id) === listStreamId)?.name || "stream";
            await api.download(`/class-lists?${params.toString()}`, `class-list-${className}-${streamName}.xlsx`);
        }
        catch (caught) {
            setError(caught.message || tx("academic.download-class-list"));
        }
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.academic-structure") }), _jsx("p", { className: "text-gray-600", children: tx("common.manage-classes-streams-classrooms-and-subjects-for-your-institution") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("academic.class-list") }) }), _jsxs(CardContent, { className: "flex flex-wrap items-end gap-3", children: [_jsxs("div", { className: "min-w-48 space-y-2", children: [_jsx(Label, { htmlFor: "class-list-class", children: tx("common.class") }), _jsxs("select", { id: "class-list-class", className: selectClass, value: listClassId, onChange: (event) => setListClassId(event.target.value), children: [_jsx("option", { value: "", children: tx("academic.select-form") }), classes.map((item) => _jsx("option", { value: String(item.id), children: item.name }, item.id))] })] }), _jsxs("div", { className: "min-w-40 space-y-2", children: [_jsx(Label, { htmlFor: "class-list-stream", children: tx("common.stream") }), _jsxs("select", { id: "class-list-stream", className: selectClass, value: listStreamId, onChange: (event) => setListStreamId(event.target.value), children: [_jsx("option", { value: "", children: tx("common.stream") }), streams.map((item) => _jsx("option", { value: String(item.id), children: item.name }, item.id))] })] }), _jsx(Button, { type: "button", onClick: downloadClassList, disabled: !listClassId || !listStreamId, children: tx("academic.download-class-list") })] })] }), _jsx("div", { className: "flex gap-2", children: (isUniversity
                    ? ["classes", "streams", "classrooms", "subjects"]
                    : ["classes", "streams", "classrooms", "subjects", "curriculum"]).map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "classes" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.classes }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.name }), _jsx("th", { className: "text-left pb-2", children: t.section }), _jsx("th", { className: "text-left pb-2", children: t.level }), _jsx("th", { className: "text-left pb-2", children: t.cycle }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: classes.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 5, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (classes.map((c) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: c.branch_id ? `${c.name} · ${branchInfo.branches.find((b) => b.id === c.branch_id)?.name || "branch"}` : c.name }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: "outline", children: sections.find((item) => item.code === c.section)?.name || c.section }) }), _jsx("td", { className: "py-2", children: c.level }), _jsx("td", { className: "py-2", children: c.cycle || "-" }), _jsxs("td", { className: "py-2", children: [_jsx(Button, { variant: "ghost", size: "sm", children: t.edit }), " ", _jsx(Button, { variant: "destructive", size: "sm", children: t.delete })] })] }, c.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.add, " ", t.classes] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: classForm.handleSubmit(handleClassSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "class-cycle", children: t.cycle }), _jsxs("select", { id: "class-cycle", className: selectClass, ...classForm.register("cycle"), children: [_jsx("option", { value: "", children: cycles.length === 0 ? tx("academic.no-class-forms") : tx("academic.select-cycle") }), cycles.map((cycle) => _jsx("option", { value: cycle, children: cycle }, cycle))] }), classForm.formState.errors.cycle && (_jsx("p", { className: "text-sm text-red-600", children: classForm.formState.errors.cycle.message }))] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "class-form", children: t.name }), _jsxs("select", { id: "class-form", className: selectClass, ...classForm.register("name"), disabled: !selectedCycle, children: [_jsx("option", { value: "", children: selectedCycle ? tx("academic.select-form") : tx("academic.select-cycle") }), formsForCycle.map((form) => _jsx("option", { value: form.name, children: form.name }, `${form.cycle}-${form.name}`))] }), classForm.formState.errors.name && (_jsx("p", { className: "text-sm text-red-600", children: classForm.formState.errors.name.message }))] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "class-section", children: t.section }), _jsxs("select", { id: "class-section", className: "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm", ...classForm.register("section"), children: sections.length === 0 ? [_jsx("option", { value: "", children: tx("academic.no-class-sections") })] : sections.map((section) => _jsx("option", { value: section.code, children: section.name }, section.code)) }), classForm.formState.errors.section && (_jsx("p", { className: "text-sm text-red-600", children: classForm.formState.errors.section.message }))] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "class-level", children: t.level }), _jsx(Input, { id: "class-level", value: institutionLevelLabel, readOnly: true, "aria-readonly": true })] })] }), branchInfo.branches.length > 0 && !branchInfo.restricted && _jsxs("div", { children: [_jsx(Label, { htmlFor: "class-branch", children: "Campus" }), _jsxs("select", { id: "class-branch", className: selectClass, ...classForm.register("branch_id"), children: [_jsx("option", { value: "", children: "Main campus" }), branchInfo.branches.map((b) => _jsx("option", { value: b.id, children: b.name }, b.id))] })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: !institutionLevel || sections.length === 0 || classForms.length === 0, children: t.add })] }) })] })] })), activeTab === "streams" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.streams }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.name }), _jsx("th", { className: "text-left pb-2", children: t.capacity }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: streams.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 3, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (streams.map((s) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: s.name }), _jsx("td", { className: "py-2", children: s.capacity }), _jsxs("td", { className: "py-2", children: [_jsx(Button, { variant: "ghost", size: "sm", children: t.edit }), " ", _jsx(Button, { variant: "destructive", size: "sm", children: t.delete })] })] }, s.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.add, " ", t.streams] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: streamForm.handleSubmit(handleStreamSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.name }), _jsx(Input, { ...streamForm.register("name"), placeholder: "A, B, C" }), streamForm.formState.errors.name && (_jsx("p", { className: "text-sm text-red-600", children: streamForm.formState.errors.name.message }))] }), _jsxs("div", { children: [_jsx(Label, { children: t.capacity }), _jsx(Input, { type: "number", ...streamForm.register("capacity") }), streamForm.formState.errors.capacity && (_jsx("p", { className: "text-sm text-red-600", children: streamForm.formState.errors.capacity.message }))] }), _jsx(Button, { type: "submit", className: "w-full", children: t.add })] }) })] })] })), activeTab === "classrooms" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.classrooms }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.name }), _jsx("th", { className: "text-left pb-2", children: t.capacity }), _jsx("th", { className: "text-left pb-2", children: t.block }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: classrooms.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 4, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (classrooms.map((c) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: c.name }), _jsx("td", { className: "py-2", children: c.capacity }), _jsx("td", { className: "py-2", children: c.block || "-" }), _jsxs("td", { className: "py-2", children: [_jsx(Button, { variant: "ghost", size: "sm", children: t.edit }), " ", _jsx(Button, { variant: "destructive", size: "sm", children: t.delete })] })] }, c.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.add, " ", t.classrooms] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: classroomForm.handleSubmit(handleClassroomSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.name }), _jsx(Input, { ...classroomForm.register("name"), placeholder: "Room 4" }), classroomForm.formState.errors.name && (_jsx("p", { className: "text-sm text-red-600", children: classroomForm.formState.errors.name.message }))] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.capacity }), _jsx(Input, { type: "number", ...classroomForm.register("capacity") })] }), _jsxs("div", { children: [_jsx(Label, { children: t.block }), _jsx(Input, { ...classroomForm.register("block") })] })] }), _jsx(Button, { type: "submit", className: "w-full", children: t.add })] }) })] })] })), activeTab === "subjects" && (_jsxs("div", { className: "space-y-6", children: [_jsx(Card, { children: _jsxs(CardHeader, { className: "flex flex-col gap-3 space-y-0 md:flex-row md:items-center md:justify-between", children: [_jsxs("div", { children: [_jsx(CardTitle, { children: t.courseTemplate }), _jsx("p", { className: "text-sm text-gray-600", children: t.courseTemplateHint }), courseTemplateSummary && _jsx("p", { className: "mt-2 text-sm text-green-700", children: courseTemplateSummary })] }), _jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsx(Button, { variant: "outline", onClick: handleCourseTemplateDownload, children: t.download }), _jsx("input", { ref: courseFileInputRef, type: "file", accept: ".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", className: "hidden", onChange: handleCourseTemplateUpload }), _jsx(Button, { variant: "outline", onClick: () => courseFileInputRef.current?.click(), disabled: courseUploading, children: courseUploading ? "..." : t.upload })] })] }) }), _jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.subjects }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.name }), _jsx("th", { className: "text-left pb-2", children: t.code }), _jsx("th", { className: "text-left pb-2", children: t.cycle }), _jsx("th", { className: "text-left pb-2", children: tx("academic.credits") }), _jsx("th", { className: "text-left pb-2", children: tx("common.coefficient") })] }) }), _jsx("tbody", { children: subjects.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 5, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (subjects.map((s) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: s.name }), _jsx("td", { className: "py-2", children: s.code || "-" }), _jsx("td", { className: "py-2", children: s.cycle || "-" }), _jsx("td", { className: "py-2", children: s.credits }), _jsx("td", { className: "py-2", children: s.coefficient ?? 1 })] }, s.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.add, " ", t.subjects] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: subjectForm.handleSubmit(handleSubjectSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.name }), _jsx(Input, { ...subjectForm.register("name"), placeholder: "Maths, English" }), subjectForm.formState.errors.name && (_jsx("p", { className: "text-sm text-red-600", children: subjectForm.formState.errors.name.message }))] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.code }), _jsx(Input, { ...subjectForm.register("code"), placeholder: "MTH" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.cycle }), _jsx(Input, { ...subjectForm.register("cycle"), placeholder: "PRIMARY, SECONDARY" })] })] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.credits-university-gpa") }), _jsx(Input, { type: "number", min: 0, max: 12, ...subjectForm.register("credits") }), subjectForm.formState.errors.credits && (_jsx("p", { className: "text-sm text-red-600", children: subjectForm.formState.errors.credits.message }))] }), _jsxs("div", { children: [_jsx(Label, { children: tx("common.coefficient-weight-in-the-average") }), _jsx(Input, { type: "number", min: 0.5, max: 20, step: 0.5, ...subjectForm.register("coefficient") }), subjectForm.formState.errors.coefficient && (_jsx("p", { className: "text-sm text-red-600", children: subjectForm.formState.errors.coefficient.message }))] }), _jsx(Button, { type: "submit", className: "w-full", children: t.add })] }) })] })] })] })), !isUniversity && activeTab === "curriculum" && (_jsx("div", { className: "space-y-6", children: _jsxs(Card, { children: [_jsxs(CardHeader, { className: "flex flex-col gap-3 space-y-0 md:flex-row md:items-center md:justify-between", children: [_jsxs("div", { children: [_jsx(CardTitle, { children: t.curriculum }), _jsx("p", { className: "text-sm text-gray-600", children: t.importHint }), uploadSummary && _jsx("p", { className: "mt-2 text-sm text-green-700", children: uploadSummary })] }), _jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsx(Button, { variant: "outline", onClick: handleTemplateDownload, children: t.download }), _jsx("input", { ref: fileInputRef, type: "file", accept: ".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", className: "hidden", onChange: handleTemplateUpload }), _jsx(Button, { variant: "outline", onClick: () => fileInputRef.current?.click(), disabled: uploading, children: uploading ? "..." : t.upload }), _jsx(Button, { onClick: handleCurriculumImport, disabled: importing, children: importing ? "..." : t.import })] })] }), _jsx(CardContent, { children: !curriculum ? (_jsx("p", { className: "py-4 text-center text-gray-500", children: t.noData })) : (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs("div", { className: "overflow-x-auto", children: [_jsxs("div", { className: "mb-2 flex items-center justify-between", children: [_jsx("h2", { className: "font-semibold", children: t.course }), _jsx(Badge, { variant: "outline", children: curriculum.courses.length })] }), _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.code }), _jsx("th", { className: "text-left pb-2", children: t.course }), _jsx("th", { className: "text-left pb-2", children: t.level }), _jsx("th", { className: "text-left pb-2", children: t.code })] }) }), _jsx("tbody", { children: curriculum.courses.map((course) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: course.board_code }), _jsx("td", { className: "py-2", children: course.name }), _jsx("td", { className: "py-2", children: course.exam_level }), _jsx("td", { className: "py-2", children: course.subject_code || "-" })] }, course.course_id))) })] })] }), _jsxs("div", { className: "space-y-3", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsx("h2", { className: "font-semibold", children: t.series }), _jsx(Badge, { variant: "outline", children: curriculum.series.length })] }), curriculum.series.map((series) => (_jsxs("div", { className: "rounded-lg border p-3", children: [_jsxs("div", { className: "mb-2 flex items-center gap-2", children: [_jsx(Badge, { children: series.code }), _jsx("span", { className: "text-sm font-medium", children: series.label }), !series.active && _jsx(Badge, { variant: "secondary", children: "INACTIVE" })] }), _jsxs("p", { className: "mb-2 text-xs text-gray-500", children: [series.track, " \u00B7 ", series.exam_level, series.legacy ? ` · ${series.source}` : ""] }), _jsx("div", { className: "flex flex-wrap gap-1", children: series.courses.map((course) => (_jsxs(Badge, { variant: "outline", className: "text-xs", children: [course.board_code, " ", course.name, course.choice_group ? ` (${course.requirement_type})` : ""] }, `${series.code}-${course.board_code}`))) })] }, series.series_id)))] })] })) })] }) }))] }));
}
