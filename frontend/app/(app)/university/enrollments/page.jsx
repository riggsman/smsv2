import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { isUniversityInstitution } from "@/lib/academic/period";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const RULE_LABELS = {
    WINDOW: "Registration closed",
    CAPACITY: "Course full",
    PREREQUISITE: "Prerequisite",
    CREDIT_LIMIT: "Credit limit",
};

export default function UniversityEnrollments() {
    const user = useAuthStore((state) => state.user);
    const university = isUniversityInstitution(user?.institutionTypeCode);
    const [year, setYear] = useState("");
    const [yearReady, setYearReady] = useState(false);
    const [term, setTerm] = useState(1);
    const [courses, setCourses] = useState([]);
    const [error, setError] = useState(null);
    const [busyCode, setBusyCode] = useState(null);
    const [failedRules, setFailedRules] = useState(null);

    const load = async () => {
        if (!university)
            return;
        setError(null);
        try {
            const result = await api.get(`/university/course-catalog?academic_year=${encodeURIComponent(year.trim())}&term=${term}`);
            setCourses(result?.courses || []);
        }
        catch (caught) {
            setCourses([]);
            setError(caught.message || "Unable to load courses");
        }
    };

    useEffect(() => {
        readInstitutionAcademicYear().then((value) => {
            if (value)
                setYear(value);
            setYearReady(true);
        });
    }, []);

    useEffect(() => {
        if (yearReady)
            load();
    }, [year, term, university, yearReady]);

    const register = async (course) => {
        setBusyCode(course.code);
        setError(null);
        setFailedRules(null);
        try {
            await api.post("/university/course-enrollments", {
                course_id: course.code,
                academic_year: year.trim(),
                term,
                status: "ACTIVE",
            });
            await load();
        }
        catch (caught) {
            const rules = caught?.details?.failed_rules;
            if (Array.isArray(rules) && rules.length)
                setFailedRules({ course: course.code, rules });
            else
                setError(caught.message || "Unable to register");
        }
        finally {
            setBusyCode(null);
        }
    };

    const unregister = async (course) => {
        setBusyCode(course.code);
        setError(null);
        try {
            await api.delete(`/university/course-enrollments/${course.enrollment_id}`);
            await load();
        }
        catch (caught) {
            setError(caught.message || "Unable to unregister");
        }
        finally {
            setBusyCode(null);
        }
    };

    if (!university) {
        return (_jsx("div", { className: "space-y-2", children: _jsxs("div", { children: [
            _jsx("h1", { className: "text-2xl font-bold", children: "Course registration" }),
            _jsx("p", { className: "text-gray-600", children: "Course registration is for university students." }),
        ] }) }));
    }

    return (_jsxs("div", { className: "space-y-6", children: [
        _jsxs("div", { children: [
            _jsx("h1", { className: "text-2xl font-bold", children: "Course registration" }),
            _jsx("p", { className: "text-gray-600", children: "Register for the courses you are taking. Your timetable, notes and results use only these courses. Unregistering hides the course, and earlier marks stay on record without counting in your average." }),
        ] }),
        error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }),
        failedRules && _jsx(Alert, { variant: "destructive", children: _jsxs(AlertDescription, { children: [
            _jsx("p", { className: "font-medium", children: `You cannot register for ${failedRules.course} yet:` }),
            _jsx("ul", { className: "mt-1 list-disc pl-5", children: failedRules.rules.map((rule) => _jsxs("li", { children: [
                _jsx("span", { className: "font-mono text-xs", children: RULE_LABELS[rule.rule] || rule.rule }), " — ", rule.message,
            ] }, rule.rule)) }),
        ] }) }),
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Period" }) }),
            _jsxs(CardContent, { className: "grid gap-4 md:grid-cols-2", children: [
                _jsxs("div", { children: [_jsx(Label, { children: "Academic year" }), _jsx(Input, { value: year, readOnly: true })] }),
                _jsxs("div", { children: [
                    _jsx(Label, { children: "Semester" }),
                    _jsxs("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: term, onChange: (event) => setTerm(Number(event.target.value)), children: [
                        _jsx("option", { value: 1, children: "Semester 1" }),
                        _jsx("option", { value: 2, children: "Semester 2" }),
                    ] }),
                ] }),
            ] }),
        ] }),
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Courses" }) }),
            _jsx(CardContent, { children: courses.length === 0
                ? _jsx("p", { className: "text-sm text-gray-500", children: "No courses are available for this institution." })
                : _jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [
                    _jsx("thead", { children: _jsxs("tr", { className: "border-b text-left", children: ["Code", "Course", "Credits", "Status", ""].map((heading) => _jsx("th", { className: "pb-2", children: heading }, heading)) }) }),
                    _jsx("tbody", { children: courses.map((course) => _jsxs("tr", { className: "border-b", children: [
                        _jsx("td", { className: "py-2", children: course.code }),
                        _jsx("td", { className: "py-2", children: course.name }),
                        _jsx("td", { className: "py-2", children: course.credits }),
                        _jsx("td", { className: "py-2", children: course.registered ? "Registered" : "Not registered" }),
                        _jsx("td", { className: "py-2 text-right", children: course.registered
                            ? _jsx(Button, { type: "button", variant: "outline", disabled: busyCode === course.code, onClick: () => unregister(course), children: "Unregister" })
                            : _jsx(Button, { type: "button", disabled: busyCode === course.code, onClick: () => register(course), children: "Register" }) }),
                    ] }, course.subject_id)) }),
                ] }) }) }),
        ] }),
    ] }));
}
