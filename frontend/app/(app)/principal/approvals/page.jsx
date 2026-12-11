import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useCallback, useEffect, useState } from "react";
import { isUniversityInstitution, periodName, periodNumbers } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { api, ApiError } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
const errorText = (e, fallback) => e instanceof ApiError || e instanceof Error ? e.message : fallback;
export default function MarkApprovalsPage() {
    const { user } = useAuthStore();
    const university = isUniversityInstitution(user?.institutionTypeCode);
    const canApprove = ["PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"].includes(user?.role || "");
    const [rows, setRows] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [academicYear, setAcademicYear] = useState("");
    const [term, setTerm] = useState(0);
    const [classId, setClassId] = useState(0);
    const [streamId, setStreamId] = useState(0);
    const [subjectId, setSubjectId] = useState(0);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const params = new URLSearchParams();
            if (academicYear.trim())
                params.set("academic_year", academicYear.trim());
            if (term)
                params.set("term", `${term}`);
            if (classId)
                params.set("class_id", `${classId}`);
            if (streamId)
                params.set("stream_id", `${streamId}`);
            if (subjectId)
                params.set("subject_id", `${subjectId}`);
            const [pending, c, s, u] = await Promise.all([
                api.get(`/academics/grades/pending?${params.toString()}`),
                api.get("/academic/classes"),
                api.get("/academic/streams"),
                api.get("/academic/subjects"),
            ]);
            setRows(pending || []);
            setClasses(c || []);
            setStreams(s || []);
            setSubjects(u || []);
        }
        catch (e) {
            setError(errorText(e, tx("academic.could-not-load-pending-marks")));
        }
        finally {
            setLoading(false);
        }
    }, [academicYear, term, classId, streamId, subjectId]);
    useEffect(() => {
        readInstitutionAcademicYear().then((year) => {
            if (year)
                setAcademicYear(year);
        });
    }, []);
    useEffect(() => {
        if (canApprove)
            load();
        else
            setLoading(false);
    }, [canApprove, load]);
    const decide = async (row, action) => {
        let reason;
        if (action === "reject") {
            reason = window.prompt(tx("alerts.reason-for-rejection")) || undefined;
            if (!reason)
                return;
        }
        setBusy(true);
        setError(null);
        setNotice(null);
        try {
            await api.post(`/academics/grades/${row.id}/${action}`, reason ? { reason } : {});
            setNotice(action === "approve"
                ? tx("academic.mark-approved-and-published-when-complete")
                : tx("academic.mark-returned-to-the-teacher"));
            await load();
        }
        catch (e) {
            setError(errorText(e, tx("academic.could-not-update-the-mark")));
        }
        finally {
            setBusy(false);
        }
    };
    if (!canApprove && !loading) {
        return (_jsxs("div", { className: "space-y-4 p-6", children: [_jsx("h1", { className: "text-2xl font-semibold", children: tx("academic.mark-approvals") }), _jsx(Alert, { children: _jsx(AlertDescription, { children: tx("academic.mark-approval-is-available-to-principals-and-school-administrators") }) })] }));
    }
    return (_jsxs("div", { className: "space-y-6 p-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold", children: tx("academic.mark-approvals") }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: tx("academic.review-submitted-marks-before-they-are-published-to-students") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), notice && _jsx(Alert, { children: _jsx(AlertDescription, { children: notice }) }), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { className: "text-base", children: tx("common.filters") }), _jsxs("div", { className: "flex flex-wrap gap-3 pt-2", children: [_jsx(Input, { value: academicYear, readOnly: true, placeholder: tx("academic.academic-year"), className: "w-40 bg-gray-50" }), _jsxs("select", { className: "h-10 rounded-md border border-input bg-background px-3 text-sm", value: term, onChange: (e) => setTerm(Number(e.target.value)), children: [_jsx("option", { value: 0, children: university ? `${tx("common.all")} ${tx("common.semesters")}` : tx("common.all-terms") }), periodNumbers(university).map((value) => (_jsx("option", { value: value, children: university ? periodName(true, value) : tx(`academic.term-${value}`) }, value)))] }), _jsxs("select", { className: "h-10 rounded-md border border-input bg-background px-3 text-sm", value: classId, onChange: (e) => setClassId(Number(e.target.value)), children: [_jsx("option", { value: 0, children: tx("common.all-classes") }), classes.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] }), _jsxs("select", { className: "h-10 rounded-md border border-input bg-background px-3 text-sm", value: streamId, onChange: (e) => setStreamId(Number(e.target.value)), children: [_jsx("option", { value: 0, children: tx("common.all-streams-2") }), streams.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] }), _jsxs("select", { className: "h-10 rounded-md border border-input bg-background px-3 text-sm", value: subjectId, onChange: (e) => setSubjectId(Number(e.target.value)), children: [_jsx("option", { value: 0, children: tx("common.all-subjects") }), subjects.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] }), _jsx(Button, { onClick: load, disabled: loading || busy, children: tx("common.refresh") })] })] }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full min-w-[900px] text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2 text-left", children: tx("common.student") }), _jsx("th", { className: "px-3 py-2 text-left", children: tx("common.course") }), _jsx("th", { className: "px-3 py-2 text-left", children: tx("attendance.period") }), _jsx("th", { className: "px-3 py-2 text-left", children: tx("academic.assessment") }), _jsx("th", { className: "px-3 py-2 text-right", children: tx("academic.mark") }), _jsx("th", { className: "px-3 py-2 text-left", children: tx("common.status") }), _jsx("th", { className: "px-3 py-2 text-left", children: tx("subscription.action") })] }) }), _jsxs("tbody", { children: [rows.length === 0 && (_jsx("tr", { children: _jsx("td", { colSpan: 7, className: "px-3 py-6 text-center text-gray-500", children: tx("academic.no-marks-are-waiting-for-approval") }) })), rows.map((row) => (_jsxs("tr", { className: "border-b last:border-0", children: [_jsx("td", { className: "px-3 py-2", children: row.student_name }), _jsx("td", { className: "px-3 py-2", children: row.subject_name }), _jsxs("td", { className: "px-3 py-2", children: [row.academic_year, " \u00B7 T", row.term] }), _jsxs("td", { className: "px-3 py-2", children: [row.assessment_type, row.assessment_sequence ? ` ${row.assessment_sequence}` : ""] }), _jsxs("td", { className: "px-3 py-2 text-right font-medium", children: [row.mark, " / ", row.max_mark] }), _jsxs("td", { className: "px-3 py-2", children: [_jsx(Badge, { variant: row.approval_status === "REJECTED" ? "destructive" : "outline", children: row.approval_status }), row.rejection_reason && _jsx("div", { className: "mt-1 text-xs text-red-600", children: row.rejection_reason })] }), _jsx("td", { className: "px-3 py-2", children: _jsxs("div", { className: "flex gap-2", children: [_jsx(Button, { size: "sm", onClick: () => decide(row, "approve"), disabled: busy || row.approval_status === "APPROVED", children: tx("common.approve") }), _jsx(Button, { size: "sm", variant: "outline", onClick: () => decide(row, "reject"), disabled: busy || row.approval_status === "REJECTED", children: tx("common.reject") })] }) })] }, row.id)))] })] }) })] })] }));
}
