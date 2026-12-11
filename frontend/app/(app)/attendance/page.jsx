import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { attendanceSchema, } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
export default function Attendance() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("student-attendance");
    // State
    const [studentAttendance, setStudentAttendance] = useState([]);
    const [teacherAttendance, setTeacherAttendance] = useState([]);
    const [timetableEntries, setTimetableEntries] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [students, setStudents] = useState([]);
    const [teachers, setTeachers] = useState([]);
    const [classrooms, setClassrooms] = useState([]);
    const [error, setError] = useState(null);
    // Forms
    const studentAttendanceForm = useForm({
        resolver: zodResolver(attendanceSchema),
        defaultValues: {
            academicYear: "",
            studentId: 0,
            classId: 0,
            streamId: 0,
            subjectId: 0,
            teacherId: 0,
            date: "",
            status: "PRESENT",
            reason: "",
        },
    });
    useEffect(() => {
        readInstitutionAcademicYear().then((year) => {
            if (year)
                studentAttendanceForm.setValue("academicYear", year);
        });
        fetchStudentAttendance();
        fetchTeacherAttendance();
        fetchTimetableEntries();
        fetchClasses();
        fetchStreams();
        fetchSubjects();
        fetchStudents();
        fetchTeachers();
        fetchClassrooms();
    }, []);
    const fetchStudentAttendance = async () => {
        try {
            const res = await api.get("/attendance/student");
            setStudentAttendance(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load student attendance");
        }
    };
    const fetchTeacherAttendance = async () => {
        try {
            const res = await api.get("/attendance/teacher");
            setTeacherAttendance(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load teacher attendance");
        }
    };
    const fetchTimetableEntries = async () => {
        try {
            const res = await api.get("/attendance/timetable/entries");
            setTimetableEntries(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load timetable");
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
    const fetchSubjects = async () => {
        try {
            const res = await api.get("/academic/subjects");
            setSubjects((res || []).map((s) => ({ id: s.id, name: s.name })));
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
    const fetchTeachers = async () => {
        try {
            const res = await api.get("/teachers");
            setTeachers((res || []).map((t) => ({ id: t.id, name: t.user?.name || `Teacher #${t.id}` })));
        }
        catch (e) { }
    };
    const fetchClassrooms = async () => {
        try {
            const res = await api.get("/academic/classrooms");
            setClassrooms((res || []).map((c) => ({ id: c.id, name: c.name })));
        }
        catch (e) { }
    };
    const handleStudentAttendanceSubmit = async (values) => {
        try {
            await api.post("/attendance/student", values);
            studentAttendanceForm.reset();
            await fetchStudentAttendance();
        }
        catch (e) {
            setError(e.message || "Failed to mark attendance");
        }
    };
    const t = {
        studentAttendance: tx("common.student-attendance"),
        teacherAttendance: tx("common.teacher-attendance"),
        timetable: tx("common.timetable"),
        add: tx("common.add"),
        mark: tx("common.mark-attendance"),
        student: tx("common.student"),
        teacher: tx("common.teacher"),
        subject: tx("common.subject"),
        class: tx("common.class"),
        stream: tx("common.stream"),
        date: tx("common.date"),
        status: tx("common.status"),
        present: tx("attendance.present"),
        absent: tx("attendance.absent"),
        late: tx("common.late"),
        excused: tx("common.excused"),
        reason: tx("common.reason-2"),
        day: tx("common.day"),
        period: tx("attendance.period"),
        classroom: tx("common.classroom"),
        actions: tx("common.actions"),
        noData: tx("common.no-data"),
        generate: tx("common.generate-timetable"),
        publish: tx("common.publish"),
        settings: tx("common.settings-2"),
        edit: tx("common.edit"),
    };
    const studentOptions = students.map((s) => ({ value: s.id, label: s.name }));
    const classOptions = classes.map((c) => ({ value: c.id, label: `${c.name} (${c.level})` }));
    const streamOptions = streams.map((s) => ({ value: s.id, label: s.name }));
    const subjectOptions = subjects.map((s) => ({ value: s.id, label: s.name }));
    const teacherOptions = teachers.map((t) => ({ value: t.id, label: t.name }));
    const classroomOptions = classrooms.map((c) => ({ value: c.id, label: c.name }));
    const dayLabels = ["", "Lun", "Mar", "Mer", "Jeu", "Ven"];
    const dayLabelsEn = ["", "Mon", "Tue", "Wed", "Thu", "Fri"];
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.attendance-timetable") }), _jsx("p", { className: "text-gray-600", children: tx("common.manage-student-teacher-attendance-and-timetable") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsx("div", { className: "flex gap-2", children: ["student-attendance", "teacher-attendance", "timetable"].map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "student-attendance" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.studentAttendance }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.student }), _jsx("th", { className: "text-left pb-2", children: t.subject }), _jsx("th", { className: "text-left pb-2", children: t.date }), _jsx("th", { className: "text-left pb-2", children: t.status }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: studentAttendance.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 5, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (studentAttendance.map((a) => (_jsxs("tr", { className: "border-b", children: [_jsxs("td", { className: "py-2", children: ["#", a.student_id] }), _jsxs("td", { className: "py-2", children: ["#", a.subject_id] }), _jsx("td", { className: "py-2", children: a.date }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: a.status === "ABSENT" ? "destructive" : "default", children: a.status === "PRESENT" ? t.present : a.status === "ABSENT" ? t.absent : a.status === "LATE" ? t.late : t.excused }) }), _jsx("td", { className: "py-2", children: _jsx(Button, { variant: "ghost", size: "sm", children: t.edit }) })] }, a.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.mark }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: studentAttendanceForm.handleSubmit(handleStudentAttendanceSubmit), className: "space-y-4", children: [_jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.student }), _jsx(Select, { options: studentOptions, onChange: (o) => studentAttendanceForm.setValue("studentId", Number(o?.value ?? 0)), placeholder: "Select student", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.class }), _jsx(Select, { options: classOptions, onChange: (o) => studentAttendanceForm.setValue("classId", Number(o?.value ?? 0)), placeholder: "Select class", isClearable: false })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.stream }), _jsx(Select, { options: streamOptions, onChange: (o) => studentAttendanceForm.setValue("streamId", Number(o?.value ?? 0)), placeholder: "Select stream", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.subject }), _jsx(Select, { options: subjectOptions, onChange: (o) => studentAttendanceForm.setValue("subjectId", Number(o?.value ?? 0)), placeholder: "Select subject", isClearable: false })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.teacher }), _jsx(Select, { options: teacherOptions, onChange: (o) => studentAttendanceForm.setValue("teacherId", Number(o?.value ?? 0)), placeholder: "Select teacher", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.date }), _jsx(Input, { type: "date", ...studentAttendanceForm.register("date") })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.status }), _jsx(Select, { options: [
                                                                { value: "PRESENT", label: t.present },
                                                                { value: "ABSENT", label: t.absent },
                                                                { value: "LATE", label: t.late },
                                                                { value: "EXCUSED", label: t.excused },
                                                            ], onChange: (o) => studentAttendanceForm.setValue("status", o?.value ?? "PRESENT"), placeholder: "Select status", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.reason }), _jsx(Input, { ...studentAttendanceForm.register("reason") })] })] }), _jsx(Button, { type: "submit", className: "w-full", children: t.mark })] }) })] })] })), activeTab === "teacher-attendance" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.teacherAttendance }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.teacher }), _jsx("th", { className: "text-left pb-2", children: t.date }), _jsx("th", { className: "text-left pb-2", children: t.status }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: teacherAttendance.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 4, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (teacherAttendance.map((ta) => (_jsxs("tr", { className: "border-b", children: [_jsxs("td", { className: "py-2", children: ["#", ta.teacher_id] }), _jsx("td", { className: "py-2", children: ta.date }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: "default", children: ta.status }) }), _jsx("td", { className: "py-2", children: _jsx(Button, { variant: "ghost", size: "sm", children: t.edit }) })] }, ta.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.mark }) }), _jsx(CardContent, { children: _jsxs("form", { className: "space-y-4", children: [_jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.teacher }), _jsx(Select, { options: teacherOptions, placeholder: "Select teacher", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.date }), _jsx(Input, { type: "date" })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.status }), _jsx(Select, { options: [
                                                                { value: "PRESENT", label: t.present },
                                                                { value: "ABSENT", label: t.absent },
                                                                { value: "LATE", label: t.late },
                                                                { value: "ON_LEAVE", label: "On Leave" },
                                                            ], placeholder: "Select status", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.reason }), _jsx(Input, { placeholder: "Reason" })] })] }), _jsx(Button, { variant: "outline", className: "w-full", children: t.mark })] }) })] })] })), activeTab === "timetable" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.timetable }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.class }), _jsx("th", { className: "text-left pb-2", children: t.stream }), _jsx("th", { className: "text-left pb-2", children: t.subject }), _jsx("th", { className: "text-left pb-2", children: t.teacher }), _jsx("th", { className: "text-left pb-2", children: t.classroom }), _jsx("th", { className: "text-left pb-2", children: t.day }), _jsx("th", { className: "text-left pb-2", children: t.period })] }) }), _jsx("tbody", { children: timetableEntries.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 7, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (timetableEntries.map((e) => (_jsxs("tr", { className: "border-b", children: [_jsxs("td", { className: "py-2", children: ["#", e.class_id] }), _jsxs("td", { className: "py-2", children: ["#", e.stream_id] }), _jsxs("td", { className: "py-2", children: ["#", e.subject_id] }), _jsxs("td", { className: "py-2", children: ["#", e.teacher_id] }), _jsxs("td", { className: "py-2", children: ["#", e.classroom_id] }), _jsx("td", { className: "py-2", children: lang === "FR" ? dayLabels[e.day] : dayLabelsEn[e.day] }), _jsx("td", { className: "py-2", children: e.period })] }, e.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.settings }) }), _jsx(CardContent, { children: _jsxs("form", { className: "space-y-4", children: [_jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: "Academic Year" }), _jsx(Input, { placeholder: "2026-2027" })] }), _jsxs("div", { children: [_jsx(Label, { children: "Periods per Day" }), _jsx(Input, { type: "number", defaultValue: 7 })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: "Start Time" }), _jsx(Input, { type: "time", defaultValue: "08:00" })] }), _jsxs("div", { children: [_jsx(Label, { children: "End Time" }), _jsx(Input, { type: "time", defaultValue: "15:30" })] })] }), _jsx(Button, { variant: "outline", className: "w-full", children: t.generate }), _jsx(Button, { className: "w-full mt-2", children: t.publish })] }) })] })] }))] }));
}
