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
export default function PersonalTimetable() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [entries, setEntries] = useState([]);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    const [academicYear, setAcademicYear] = useState("");
    const [days, setDays] = useState({});
    const fetchTimetable = async (year) => {
        const selected = typeof year === "string" ? year : academicYear;
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (selected)
                params.append("academic_year", selected);
            const res = await api.get(`/university/timetable/personal?${params.toString()}`);
            setEntries(res || []);
            // Group by day
            const dayMap = {};
            (res || []).forEach((e) => {
                if (!dayMap[e.day])
                    dayMap[e.day] = [];
                dayMap[e.day].push(e);
            });
            setDays(dayMap);
            if (selected)
                setAcademicYear(selected);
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
        readInstitutionAcademicYear().then((value) => {
            fetchTimetable(value);
        });
    }, []);
    const t = {
        title: tx("attendance.my-timetable"),
        subtitle: tx("common.your-personalized-timetable-assigned-subjects-or-enrolled-courses"),
        academicYear: tx("common.academic-year-2"),
        day: tx("common.day"),
        period: tx("attendance.period"),
        subject: tx("common.subject"),
        teacher: tx("common.teacher"),
        classroom: tx("common.classroom"),
        course: tx("common.course"),
        noData: tx("attendance.no-timetable"),
        generate: tx("common.refresh"),
        mon: tx("common.monday"),
        tue: tx("common.tuesday"),
        wed: tx("common.wednesday"),
        thu: tx("common.thursday"),
        fri: tx("common.friday"),
    };
    const dayLabels = [null, t.mon, t.tue, t.wed, t.thu, t.fri];
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: t.title }), _jsx("p", { className: "text-gray-600", children: t.subtitle })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.title }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "flex gap-4 mb-6", children: [_jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { type: "text", value: academicYear, onChange: (e) => setAcademicYear(e.target.value), placeholder: "2026-2027" })] }), _jsx(Button, { type: "button", onClick: fetchTimetable, className: "w-full", disabled: loading, children: loading ? tx("common.loading") : t.generate })] }), _jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Period" }), [1, 2, 3, 4, 5].map((d) => (_jsx("th", { className: "text-center pb-2 w-1/5", children: dayLabels[d] }, d)))] }) }), _jsx("tbody", { children: [1, 2, 3, 4, 5, 6, 7, 8].map((period) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2 font-medium", children: period }), [1, 2, 3, 4, 5].map((d) => (_jsx("td", { className: "py-2 text-center h-24", children: days[d]?.find((e) => e.period === period) ? (_jsxs("div", { className: "bg-blue-50 border border-blue-200 rounded p-2 text-xs", children: [_jsx("div", { className: "font-medium", children: days[d].find((e) => e.period === period).subject_id }), _jsx("div", { className: "text-xs text-gray-600", children: days[d].find((e) => e.period === period).teacher_id }), _jsx("div", { className: "text-xs text-gray-500", children: days[d].find((e) => e.period === period).course_id || "" })] })) : (_jsx("div", { className: "h-16 border border-dashed border-gray-200 rounded flex items-center justify-center text-gray-400 text-xs", children: "-" })) }, d)))] }, period))) })] }) })] })] }), user?.role === "TEACHER" ? _jsx(TeacherSwaps, { academicYear: academicYear }) : null] }));
}
