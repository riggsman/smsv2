import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { TeacherSwaps } from "@/components/timetable/swaps";
import { TimetableBoard } from "@/components/timetable/views";

const VIEWERS = new Set(["SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL"]);

export default function PersonalTimetable() {
    const { user } = useAuthStore();
    const canPickTeacher = VIEWERS.has(user?.role);
    const [entries, setEntries] = useState([]);
    const [teachers, setTeachers] = useState([]);
    const [teacherId, setTeacherId] = useState("");
    const [layout, setLayout] = useState("calendar");
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    const [academicYear, setAcademicYear] = useState("");
    const [yearReady, setYearReady] = useState(false);

    const fetchTimetable = async (year) => {
        const selected = typeof year === "string" ? year : academicYear;
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (selected)
                params.set("academic_year", selected);
            if (canPickTeacher && teacherId)
                params.set("teacher_id", teacherId);
            const path = canPickTeacher ? "/timetable/slots" : "/university/timetable/personal";
            const res = await api.get(`${path}?${params.toString()}`);
            setEntries(res || []);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to load timetable");
        }
        finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (!canPickTeacher)
            return;
        api.get("/teachers?limit=1000").then((rows) => setTeachers(Array.isArray(rows) ? rows : [])).catch(() => setTeachers([]));
    }, [canPickTeacher]);

    useEffect(() => {
        readInstitutionAcademicYear().then((value) => {
            if (value)
                setAcademicYear(value);
            setYearReady(true);
        });
    }, []);

    useEffect(() => {
        if (yearReady)
            fetchTimetable(academicYear);
    }, [academicYear, teacherId, yearReady]);

    const selectedTeacher = teachers.find((teacher) => String(teacher.id) === String(teacherId));
    return (_jsxs("div", { className: "space-y-6", children: [
        _jsxs("div", { children: [
            _jsx("h1", { className: "text-2xl font-bold", children: tx("attendance.my-timetable") }),
            _jsx("p", { className: "text-gray-600", children: canPickTeacher
                ? "Open the week calendar or the table, and choose one teacher to see only that schedule."
                : tx("common.your-personalized-timetable-assigned-subjects-or-enrolled-courses") }),
        ] }),
        error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }),
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: selectedTeacher?.name || tx("attendance.my-timetable") }) }),
            _jsxs(CardContent, { children: [
                _jsxs("div", { className: "mb-6 flex flex-wrap items-end gap-4", children: [
                    _jsxs("div", { children: [
                        _jsx(Label, { children: tx("common.academic-year-2") }),
                        _jsx(Input, { type: "text", value: academicYear, readOnly: true, placeholder: "2026-2027" }),
                    ] }),
                    canPickTeacher ? _jsxs("div", { children: [
                        _jsx(Label, { children: "Teacher schedule" }),
                        _jsxs("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: teacherId, onChange: (event) => setTeacherId(event.target.value), children: [
                            _jsx("option", { value: "", children: "All teachers" }),
                            teachers.map((teacher) => _jsx("option", { value: teacher.id, children: teacher.name || `Teacher ${teacher.id}` }, teacher.id)),
                        ] }),
                    ] }) : null,
                    _jsx(Button, { type: "button", onClick: () => fetchTimetable(academicYear), disabled: loading, children: loading ? tx("common.loading") : tx("common.refresh") }),
                ] }),
                _jsx(TimetableBoard, { slots: entries, view: layout, onViewChange: setLayout, showTeacher: canPickTeacher && !teacherId }),
            ] }),
        ] }),
        user?.role === "TEACHER" ? _jsx(TeacherSwaps, { academicYear: academicYear }) : null,
    ] }));
}
