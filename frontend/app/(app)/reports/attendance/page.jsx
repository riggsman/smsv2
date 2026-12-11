import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import Select from "@/components/ui/react-select";
export default function AttendanceReports() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("analysis");
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    // Analysis state
    const [analysis, setAnalysis] = useState(null);
    // Class council state
    const [council, setCouncil] = useState(null);
    // Individual state
    const [individual, setIndividual] = useState(null);
    // Comparative state
    const [comparative, setComparative] = useState(null);
    // Teacher state
    const [teacher, setTeacher] = useState(null);
    // Filters
    const [classId, setClassId] = useState(null);
    const [streamId, setStreamId] = useState(null);
    const [academicYear, setAcademicYear] = useState("");
    const [studentId, setStudentId] = useState(null);
    const [teacherId, setTeacherId] = useState(null);
    // Options
    const [classes, setClasses] = useState([]);
    const [streams, setStreamOptions] = useState([]);
    const [students, setStudentOptions] = useState([]);
    const [teachers, setTeacherOptions] = useState([]);
    useEffect(() => {
        fetchOptions();
        readInstitutionAcademicYear().then((year) => {
            if (year)
                setAcademicYear(year);
        });
    }, []);
    const fetchOptions = async () => {
        try {
            const [cRes, sRes, stRes, tRes] = await Promise.all([
                api.get("/academic/classes"),
                api.get("/academic/streams"),
                api.get("/admission/students"),
                api.get("/teachers"),
            ]);
            setClasses((cRes || []).map((c) => ({ value: c.id, label: `${c.name} (${c.level})` })));
            setStreamOptions((sRes || []).map((s) => ({ value: s.id, label: s.name })));
            setStudentOptions((stRes || []).map((s) => ({ value: s.id, label: s.name })));
            setTeacherOptions((tRes || []).map((t) => ({ value: t.id, label: t.user?.name || `Teacher #${t.id}` })));
        }
        catch (e) {
            setError(e.message || "Failed to load options");
        }
    };
    const fetchAnalysis = async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (classId)
                params.append("class_id", classId.toString());
            if (streamId)
                params.append("stream_id", streamId.toString());
            if (academicYear)
                params.append("academic_year", academicYear);
            const res = await api.get(`/reports/attendance/analysis?${params.toString()}`);
            setAnalysis(res);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to load attendance analysis");
        }
        finally {
            setLoading(false);
        }
    };
    const fetchCouncil = async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            params.append("class_id", classId.toString());
            if (streamId)
                params.append("stream_id", streamId.toString());
            if (academicYear)
                params.append("academic_year", academicYear);
            const res = await api.get(`/reports/attendance/class-council?${params.toString()}`);
            setCouncil(res);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to load class council report");
        }
        finally {
            setLoading(false);
        }
    };
    const fetchIndividual = async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            params.append("student_id", studentId.toString());
            if (academicYear)
                params.append("academic_year", academicYear);
            const res = await api.get(`/reports/attendance/individual?${params.toString()}`);
            setIndividual(res);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to load individual report");
        }
        finally {
            setLoading(false);
        }
    };
    const fetchComparative = async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (academicYear)
                params.append("academic_year", academicYear);
            const res = await api.get(`/reports/attendance/comparative?${params.toString()}`);
            setComparative(res);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to load comparative report");
        }
        finally {
            setLoading(false);
        }
    };
    const fetchTeacher = async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (teacherId)
                params.append("teacher_id", teacherId.toString());
            if (academicYear)
                params.append("academic_year", academicYear);
            const res = await api.get(`/reports/attendance/teacher?${params.toString()}`);
            setTeacher(res);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to load teacher report");
        }
        finally {
            setLoading(false);
        }
    };
    const t = {
        title: tx("common.attendance-analysis"),
        subtitle: tx("common.attendance-reports-analysis-class-council-individual-comparative-teachers"),
        analysis: tx("attendance.global-analysis"),
        classCouncil: tx("attendance.class-council"),
        individual: tx("common.individual"),
        comparative: tx("common.comparative"),
        teacher: tx("common.teachers"),
        class: tx("common.class"),
        stream: tx("common.stream"),
        academicYear: tx("common.academic-year-2"),
        student: tx("common.student"),
        teacherLabel: tx("common.teacher"),
        total: tx("common.total"),
        present: tx("attendance.present"),
        absent: tx("attendance.absent"),
        late: tx("attendance.late"),
        excused: tx("common.excused"),
        rate: tx("common.attendance-rate"),
        needsAttention: tx("common.needs-attention-2"),
        noData: tx("common.no-data"),
        generate: tx("common.generate"),
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: t.title }), _jsx("p", { className: "text-gray-600", children: t.subtitle })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsx("div", { className: "flex gap-2", children: ["analysis", "class-council", "individual", "comparative", "teacher"].map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "analysis" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.analysis }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.class }), _jsx(Select, { options: classes, onChange: (o) => setClassId(o?.value), placeholder: "Select class (optional)", isClearable: true })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.stream }), _jsx(Select, { options: streams, onChange: (o) => setStreamId(o?.value), placeholder: "Select stream (optional)", isClearable: true })] }), _jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { defaultValue: academicYear, onChange: (e) => setAcademicYear(e.target.value) })] })] }), _jsx(Button, { type: "button", onClick: fetchAnalysis, className: "w-full", disabled: loading, children: loading ? tx("common.loading") : t.generate })] }), analysis && (_jsxs("div", { className: "mt-6 grid grid-cols-2 gap-4", children: [_jsxs("div", { className: "p-3 bg-blue-50 rounded-lg", children: [_jsx("div", { className: "text-blue-600 font-bold", children: analysis.total_records }), _jsx("div", { className: "text-xs text-blue-700", children: "Total Records" })] }), _jsxs("div", { className: "p-3 bg-green-50 rounded-lg", children: [_jsx("div", { className: "text-green-600 font-bold", children: analysis.present }), _jsx("div", { className: "text-xs text-green-700", children: t.present })] }), _jsxs("div", { className: "p-3 bg-red-50 rounded-lg", children: [_jsx("div", { className: "text-red-600 font-bold", children: analysis.absent }), _jsx("div", { className: "text-xs text-red-700", children: t.absent })] }), _jsxs("div", { className: "p-3 bg-yellow-50 rounded-lg", children: [_jsx("div", { className: "text-yellow-600 font-bold", children: analysis.late }), _jsx("div", { className: "text-xs text-yellow-700", children: t.late })] }), _jsxs("div", { className: "p-3 bg-purple-50 rounded-lg", children: [_jsxs("div", { className: "text-purple-600 font-bold", children: [analysis.attendance_rate, "%"] }), _jsx("div", { className: "text-xs text-purple-700", children: t.rate })] })] }))] })] }) })), activeTab === "class-council" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.classCouncil }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.class }), _jsx(Select, { options: classes, onChange: (o) => setClassId(o?.value), placeholder: "Select class", isClearable: false })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.stream }), _jsx(Select, { options: streams, onChange: (o) => setStreamId(o?.value), placeholder: "Select stream (optional)", isClearable: true })] }), _jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { defaultValue: academicYear, onChange: (e) => setAcademicYear(e.target.value) })] })] }), _jsx(Button, { type: "button", onClick: fetchCouncil, className: "w-full", disabled: loading || !classId, children: loading ? tx("common.loading") : t.generate })] }), council && (_jsx("div", { className: "mt-6 overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Student" }), _jsx("th", { className: "text-left pb-2", children: "Present" }), _jsx("th", { className: "text-left pb-2", children: "Absent" }), _jsx("th", { className: "text-left pb-2", children: "Late" }), _jsx("th", { className: "text-left pb-2", children: "Excused" }), _jsx("th", { className: "text-left pb-2", children: "Total" }), _jsx("th", { className: "text-left pb-2", children: "Rate" }), _jsx("th", { className: "text-left pb-2", children: "Status" })] }) }), _jsx("tbody", { children: council.students.map((s, i) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: s.student_name }), _jsx("td", { className: "py-2", children: s.present }), _jsx("td", { className: "py-2", children: s.absent }), _jsx("td", { className: "py-2", children: s.late }), _jsx("td", { className: "py-2", children: s.excused }), _jsx("td", { className: "py-2", children: s.total }), _jsxs("td", { className: "py-2", children: [s.attendance_rate, "%"] }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: s.needs_attention ? "destructive" : "default", children: s.needs_attention ? t.needsAttention : "OK" }) })] }, i))) })] }) }))] })] }) })), activeTab === "individual" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.individual }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.student }), _jsx(Select, { options: students, onChange: (o) => setStudentId(o?.value), placeholder: "Select student", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { defaultValue: academicYear, onChange: (e) => setAcademicYear(e.target.value) })] }), _jsx(Button, { type: "button", onClick: fetchIndividual, className: "w-full", disabled: loading || !studentId, children: loading ? tx("common.loading") : t.generate })] }), individual && (_jsxs(_Fragment, { children: [_jsxs("div", { className: "mt-6 grid grid-cols-2 gap-4", children: [_jsxs("div", { className: "p-3 bg-blue-50 rounded-lg", children: [_jsx("div", { className: "text-blue-600 font-bold", children: individual.total }), _jsx("div", { className: "text-xs text-blue-700", children: "Total Records" })] }), _jsxs("div", { className: "p-3 bg-green-50 rounded-lg", children: [_jsx("div", { className: "text-green-600 font-bold", children: individual.present }), _jsx("div", { className: "text-xs text-green-700", children: t.present })] }), _jsxs("div", { className: "p-3 bg-red-50 rounded-lg", children: [_jsx("div", { className: "text-red-600 font-bold", children: individual.absent }), _jsx("div", { className: "text-xs text-red-700", children: t.absent })] }), _jsxs("div", { className: "p-3 bg-purple-50 rounded-lg", children: [_jsxs("div", { className: "text-purple-600 font-bold", children: [individual.attendance_rate, "%"] }), _jsx("div", { className: "text-xs text-purple-700", children: t.rate })] })] }), _jsxs("div", { className: "mt-6", children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Monthly Trend" }) }), _jsx(CardContent, { children: _jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Month" }), _jsx("th", { className: "text-left pb-2", children: "Present" }), _jsx("th", { className: "text-left pb-2", children: "Absent" }), _jsx("th", { className: "text-left pb-2", children: "Late" }), _jsx("th", { className: "text-left pb-2", children: "Excused" }), _jsx("th", { className: "text-left pb-2", children: "Total" })] }) }), _jsx("tbody", { children: individual.monthly_trend.map((m, i) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: m.month }), _jsx("td", { className: "py-2", children: m.present }), _jsx("td", { className: "py-2", children: m.absent }), _jsx("td", { className: "py-2", children: m.late }), _jsx("td", { className: "py-2", children: m.excused }), _jsx("td", { className: "py-2", children: m.total })] }, i))) })] }) }) })] })] }))] })] }) })), activeTab === "comparative" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.comparative }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { defaultValue: academicYear, onChange: (e) => setAcademicYear(e.target.value) })] }), _jsx(Button, { type: "button", onClick: fetchComparative, className: "w-full", disabled: loading, children: loading ? tx("common.loading") : t.generate })] }), comparative && (_jsx("div", { className: "mt-6 overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Stream" }), _jsx("th", { className: "text-left pb-2", children: "Present" }), _jsx("th", { className: "text-left pb-2", children: "Absent" }), _jsx("th", { className: "text-left pb-2", children: "Late" }), _jsx("th", { className: "text-left pb-2", children: "Excused" }), _jsx("th", { className: "text-left pb-2", children: "Total" }), _jsx("th", { className: "text-left pb-2", children: "Rate" })] }) }), _jsx("tbody", { children: comparative.streams.map((s, i) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: s.stream_name }), _jsx("td", { className: "py-2", children: s.present }), _jsx("td", { className: "py-2", children: s.absent }), _jsx("td", { className: "py-2", children: s.late }), _jsx("td", { className: "py-2", children: s.excused }), _jsx("td", { className: "py-2", children: s.total }), _jsxs("td", { className: "py-2", children: [s.attendance_rate, "%"] })] }, i))) })] }) }))] })] }) })), activeTab === "teacher" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.teacherLabel }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.teacherLabel }), _jsx(Select, { options: teachers, onChange: (o) => setTeacherId(o?.value), placeholder: "Select teacher (optional)", isClearable: true })] }), _jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { defaultValue: academicYear, onChange: (e) => setAcademicYear(e.target.value) })] }), _jsx(Button, { type: "button", onClick: fetchTeacher, className: "w-full", disabled: loading, children: loading ? tx("common.loading") : t.generate })] }), teacher && (_jsx("div", { className: "mt-6 overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Teacher" }), _jsx("th", { className: "text-left pb-2", children: "Present" }), _jsx("th", { className: "text-left pb-2", children: "Absent" }), _jsx("th", { className: "text-left pb-2", children: "Late" }), _jsx("th", { className: "text-left pb-2", children: "On Leave" }), _jsx("th", { className: "text-left pb-2", children: "Total Days" }), _jsx("th", { className: "text-left pb-2", children: "Rate" }), _jsx("th", { className: "text-left pb-2", children: "Taught Periods" }), _jsx("th", { className: "text-left pb-2", children: "Missed Periods" })] }) }), _jsx("tbody", { children: teacher.teachers.map((t, i) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: t.teacher_name }), _jsx("td", { className: "py-2", children: t.present }), _jsx("td", { className: "py-2", children: t.absent }), _jsx("td", { className: "py-2", children: t.late }), _jsx("td", { className: "py-2", children: t.on_leave }), _jsx("td", { className: "py-2", children: t.total_days }), _jsxs("td", { className: "py-2", children: [t.attendance_rate, "%"] }), _jsx("td", { className: "py-2", children: t.taught_periods }), _jsx("td", { className: "py-2", children: t.missed_periods })] }, i))) })] }) }))] })] }) }))] }));
}
