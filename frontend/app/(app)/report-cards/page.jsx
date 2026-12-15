import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { reportCardGenerateSchema, } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
const formatPeriodDate = (value) => value ? new Date(`${value}T00:00:00`).toLocaleDateString("fr-FR") : "-";
export default function ReportCards() {
    const { user } = useAuthStore();
    const university = isUniversityInstitution(user?.institutionTypeCode);
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("list");
    // State
    const [reportCards, setReportCards] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [students, setStudents] = useState([]);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    // Forms
    const generateForm = useForm({
        resolver: zodResolver(reportCardGenerateSchema),
        defaultValues: { academic_year: "", term: 1, class_id: undefined, stream_id: undefined },
    });
    useEffect(() => {
        readInstitutionAcademicYear().then((year) => {
            if (year)
                generateForm.setValue("academic_year", year);
        });
        fetchReportCards();
        fetchClasses();
        fetchStreams();
        fetchStudents();
    }, []);
    const fetchReportCards = async () => {
        try {
            const res = await api.get("/academics/report-cards");
            setReportCards(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load report cards");
        }
    };
    const fetchClasses = async () => {
        try {
            const res = await api.get("/academic/classes");
            setClasses((res || []).map((c) => ({ id: c.id, name: c.name, level: c.level })));
        }
        catch (e) { }
    };
    const fetchStreams = async () => {
        try {
            const res = await api.get("/academic/streams");
            setStreams((res || []).map((s) => ({ id: s.id, name: s.name })));
        }
        catch (e) { }
    };
    const fetchStudents = async () => {
        try {
            const res = await api.get("/admission/students");
            setStudents((res || []).map((s) => ({ id: s.id, name: s.name })));
        }
        catch (e) { }
    };
    const handleGenerateSubmit = async (values) => {
        setLoading(true);
        try {
            const res = await api.post("/academics/report-cards/generate", values);
            generateForm.reset();
            await fetchReportCards();
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to generate report cards");
        }
        finally {
            setLoading(false);
        }
    };
    const handlePublish = async (id) => {
        try {
            await api.post(`/academics/report-cards/${id}/publish`, { report_card_id: id });
            await fetchReportCards();
        }
        catch (e) {
            setError(e.message || "Failed to publish report card");
        }
    };
    const handleDownload = async (card) => {
        try {
            // Rendered on demand by the server; nothing is stored.
            const query = `academic_year=${encodeURIComponent(card.academic_year)}&term=${card.term}`;
            await api.download(`/documents/report-cards/${card.student_id}?${query}`, `report-card-${card.student_id}-${card.academic_year}-${card.term}.pdf`);
        }
        catch (e) {
            setError(e.message || "Failed to download report card");
        }
    };
    const t = {
        reportCards: tx("common.report-cards-2"),
        generate: tx("common.generate-report-cards"),
        list: tx("common.report-card-list"),
        download: tx("common.download"),
        add: tx("common.generate"),
        publish: tx("common.publish"),
        academicYear: tx("common.academic-year-2"),
        term: university ? tx("common.semester") : tx("common.term"),
        class: tx("common.class"),
        stream: tx("common.stream"),
        student: tx("common.student"),
        average: tx("common.average"),
        rank: tx("common.rank"),
        status: tx("common.status"),
        draft: tx("status.draft"),
        published: tx("common.published"),
        downloaded: tx("common.downloaded"),
        actions: tx("common.actions"),
        noData: tx("common.no-data"),
    };
    const classOptions = classes.map((c) => ({ value: c.id, label: `${c.name} (${c.level})` }));
    const streamOptions = streams.map((s) => ({ value: s.id, label: s.name }));
    const studentOptions = students.map((s) => ({ value: s.id, label: s.name }));
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.report-cards-2") }), _jsx("p", { className: "text-gray-600", children: tx("common.generate-publish-and-download-report-cards-fr-en-bilingual-qr") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsx("div", { className: "flex gap-2", children: ["generate", "list", "download"].map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "generate" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.generate }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600 mb-4", children: tx("common.generates-report-cards-for-all-students-in-a-class-stream") }), _jsxs("form", { onSubmit: generateForm.handleSubmit(handleGenerateSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { ...generateForm.register("academic_year"), placeholder: "2026-2027", readOnly: true }), generateForm.formState.errors.academic_year && (_jsx("p", { className: "text-sm text-red-600", children: generateForm.formState.errors.academic_year.message }))] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.term }), _jsx(Input, { type: "number", min: 1, max: university ? 2 : 3, ...generateForm.register("term"), defaultValue: 1 })] }), _jsxs("div", { children: [_jsx(Label, { children: t.class }), _jsx(Select, { options: classOptions, onChange: (o) => generateForm.setValue("class_id", Number(o?.value ?? 0)), placeholder: "Select class", isClearable: false })] })] }), _jsxs("div", { children: [_jsx(Label, { children: t.stream }), _jsx(Select, { options: streamOptions, onChange: (o) => generateForm.setValue("stream_id", Number(o?.value ?? 0)), placeholder: "Select stream", isClearable: false })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: loading, children: loading ? (tx("common.generating")) : t.add })] })] })] }) })), activeTab === "list" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.list }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.student }), _jsx("th", { className: "text-left pb-2", children: t.academicYear }), _jsx("th", { className: "text-left pb-2", children: t.term }), _jsx("th", { className: "text-left pb-2", children: tx("attendance.period") }), _jsx("th", { className: "text-left pb-2", children: t.average }), _jsx("th", { className: "text-left pb-2", children: t.rank }), _jsx("th", { className: "text-left pb-2", children: t.status }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: reportCards.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 8, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (reportCards.map((r) => (_jsxs("tr", { className: "border-b", children: [_jsxs("td", { className: "py-2", children: ["#", r.student_id] }), _jsx("td", { className: "py-2", children: r.academic_year }), _jsx("td", { className: "py-2", children: r.term }), _jsxs("td", { className: "py-2 text-xs text-gray-600", children: [_jsx("div", { children: university
                                                                ? lang === "FR" ? `Semestre ${r.term}` : `Semester ${r.term}`
                                                                : lang === "FR" ? `Trimestre ${r.term}` : `Term ${r.term}` }), _jsxs("div", { children: [formatPeriodDate(r.period_start_date), " - ", formatPeriodDate(r.period_end_date)] })] }), _jsx("td", { className: "py-2", children: r.average?.toFixed(2) || "-" }), _jsx("td", { className: "py-2", children: r.rank || "-" }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: r.status === "PUBLISHED" ? "default" : "secondary", children: r.status === "DRAFT" ? t.draft : r.status === "PUBLISHED" ? t.published : t.downloaded }) }), _jsxs("td", { className: "py-2", children: [r.status === "DRAFT" && (_jsx(Button, { variant: "outline", size: "sm", onClick: () => handlePublish(r.id), children: t.publish })), r.status !== "DRAFT" && (_jsx(Button, { variant: "ghost", size: "sm", onClick: () => handleDownload(r), children: t.download }))] })] }, r.id)))) })] }) })] }) })), activeTab === "download" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.download }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600", children: tx("common.select-a-student-to-download-their-published-report-card") }), _jsxs("form", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.student }), _jsx(Select, { options: studentOptions, placeholder: "Select student", isClearable: false })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { placeholder: "2026-2027" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.term }), _jsx(Input, { type: "number", placeholder: "1" })] })] }), _jsx(Button, { variant: "outline", className: "w-full", children: t.download })] })] })] }) }))] }));
}
