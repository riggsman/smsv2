import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { getCurrentLanguage, tx } from "@/lib/i18n/translate";
import { Fragment, useEffect, useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, ApiError } from "@/lib/api/client";
import styles from "../../marks.module.css";
const TREND = {
    IMPROVED: { key: "academic.improved", cls: styles.green },
    DECLINED: { key: "academic.declined", cls: styles.error },
    STABLE: { key: "academic.stable", cls: styles.orange },
    NO_COMPARISON: { key: "academic.no-previous-period", cls: styles.legendText },
};
const fmt = (value, digits = 2) => value === null || value === undefined ? "—" : value.toFixed(digits);
const signed = (value) => value === null || value === undefined ? "" : `${value > 0 ? "+" : ""}${value.toFixed(2)}`;
const keyOf = (academicYear, term) => `${academicYear}|${term}`;
const initials = (name) => name.split(" ").map((part) => part[0]).slice(0, 2).join("").toUpperCase();
// Grade, mention and remark come from the school's grading scale on the server.
const localized = (row, field) => (getCurrentLanguage() === "EN" ? row?.[`${field}_en`] ?? row?.[`${field}_fr`] : row?.[`${field}_fr`] ?? row?.[`${field}_en`]) ?? null;
export default function StudentPerformancePage() {
    const [selected, setSelected] = useState(null);
    const [openCourse, setOpenCourse] = useState(null);
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const load = async (key) => {
        setLoading(true);
        setError(null);
        setNotFound(false);
        try {
            const query = key ? `?academic_year=${encodeURIComponent(key.split("|")[0])}&term=${key.split("|")[1]}` : "";
            const result = await api.get(`/academics/me/performance${query}`);
            setData(result);
            setSelected(keyOf(result.student.academic_year, result.student.term));
        }
        catch (caught) {
            setData(null);
            if (caught instanceof ApiError && caught.status === 404)
                setNotFound(true);
            else
                setError(caught instanceof Error ? caught.message : tx("alerts.could-not-load-your-performance"));
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        void load(null);
    }, []);
    const options = useMemo(() => (data?.history ?? []).slice().reverse().map((item) => ({
        key: keyOf(item.academic_year, item.term),
        label: `${item.academic_year} · ${data?.summary.mode === "UNIVERSITY" ? tx("common.semester") : tx("common.term")} ${item.term}`,
    })), [data]);
    const chartData = useMemo(() => (data?.history ?? []).map((item) => ({
        label: `${item.academic_year.slice(2, 4)}/${item.academic_year.slice(7, 9)} ${data?.summary.mode === "UNIVERSITY" ? "S" : "T"}${item.term}`,
        value: data?.summary.mode === "UNIVERSITY" ? item.gpa : item.average_20,
    })), [data]);
    if (loading && !data) {
        return _jsx("div", { className: styles.studentPage, children: _jsx("div", { className: styles.info, children: tx("academic.loading-your-performance") }) });
    }
    if (notFound) {
        return (_jsxs("div", { className: styles.studentPage, children: [_jsx("h1", { className: styles.title, children: tx("academic.my-academic-performance") }), _jsx("div", { className: styles.info, children: tx("academic.no-published-results-yet-your-marks-appear-here-once-your") })] }));
    }
    if (error || !data) {
        return (_jsxs("div", { className: styles.studentPage, children: [_jsx("div", { className: styles.error, children: error }), _jsx("button", { className: styles.btn, onClick: () => load(selected), children: tx("common.retry") })] }));
    }
    const { student, summary, courses } = data;
    const isUniversity = summary.mode === "UNIVERSITY";
    const currentTrend = isUniversity ? summary.gpa_trend : summary.average_trend;
    const periodLabel = `${student.academic_year} · ${isUniversity ? tx("common.semester") : tx("common.term")} ${student.term}`;
    const scoreLabel = isUniversity ? tx("academic.grade-point-average") : tx("academic.overall-average");
    const scoreText = isUniversity ? fmt(summary.gpa) : fmt(summary.overall_average_20);
    const scoreMax = isUniversity ? `/ ${fmt(summary.gpa_scale)}` : "/ 20";
    const statusText = summary.graded_courses > 0 ? tx("academic.recorded") : tx("status.incomplete");
    return (_jsxs("div", { className: styles.studentPage, children: [_jsxs("div", { className: styles.studentHeading, children: [_jsxs("div", { children: [_jsx("div", { className: styles.eyebrow, children: tx("navigation.student-portal") }), _jsx("h1", { className: styles.title, children: tx("academic.my-academic-performance") }), _jsx("p", { className: styles.subtitle, children: tx("academic.view-your-registered-assessment-marks-and-current-result-summary") })] }), _jsxs("div", { className: styles.actions, children: [_jsx("label", { htmlFor: "period", className: styles.statLabel, children: tx("academic.period") }), _jsx("select", { id: "period", className: styles.control, style: { width: 220 }, value: selected ?? "", onChange: (event) => load(event.target.value), children: options.map((option) => _jsx("option", { value: option.key, children: option.label }, option.key)) }), _jsx("button", { className: styles.btn, onClick: () => window.print(), children: tx("common.print-record") })] })] }), _jsxs("section", { className: styles.studentCard, children: [_jsxs("div", { className: styles.studentBanner, children: [_jsxs("div", { children: [_jsx("div", { className: styles.bannerEyebrow, children: tx("academic.academic-performance-record") }), _jsx("h2", { className: styles.bannerTitle, children: student.name }), _jsx("p", { className: styles.bannerText, children: periodLabel })] }), _jsx("div", { className: styles.bannerAvatar, children: initials(student.name) })] }), _jsxs("div", { className: styles.studentMeta, children: [_jsxs("div", { className: styles.metaItem, children: [_jsx("small", { children: tx("academic.student-name") }), _jsx("b", { children: student.name })] }), _jsxs("div", { className: styles.metaItem, children: [_jsx("small", { children: tx("common.student-id") }), _jsxs("b", { children: ["ID ", student.id] })] }), _jsxs("div", { className: styles.metaItem, children: [_jsx("small", { children: tx("academic.class-level") }), _jsxs("b", { children: [student.class_name ?? "—", student.level ? ` · ${student.level}` : ""] })] }), _jsxs("div", { className: styles.metaItem, children: [_jsx("small", { children: tx("academic.courses-graded") }), _jsxs("b", { children: [summary.graded_courses, "/", summary.registered_courses] })] })] }), _jsxs("div", { className: styles.resultSummary, children: [_jsxs("div", { className: styles.resultBox, children: [_jsx("small", { children: scoreLabel }), _jsxs("strong", { children: [scoreText, " ", _jsx("span", { className: styles.outof, children: scoreMax })] })] }), _jsxs("div", { className: styles.resultBox, children: [_jsx("small", { children: tx("academic.grade") }), _jsx("strong", { children: isUniversity ? fmt(summary.gpa) : summary.overall_grade ?? "—" }), !isUniversity && localized(summary, "overall_mention") && _jsx("div", { className: styles.studentId, children: localized(summary, "overall_mention") })] }), _jsxs("div", { className: styles.resultBox, children: [_jsx("small", { children: tx("academic.result-status") }), _jsx("strong", { style: { fontSize: 15 }, children: statusText })] })] }), !isUniversity && localized(summary, "overall_remark") && _jsx("p", { className: styles.subtitle, style: { margin: "0 24px 12px" }, children: localized(summary, "overall_remark") }), _jsxs("div", { className: styles.resultTable, children: [_jsx("h3", { children: tx("academic.registered-courses") }), courses.length === 0 ? (_jsx("p", { className: styles.subtitle, children: tx("academic.no-registered-courses-for-this-period") })) : (_jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: tx("common.course") }), _jsx("th", { children: tx("academic.assessments") }), _jsxs("th", { children: [tx("common.total"), " %"] }), _jsx("th", { children: "/20" }), _jsx("th", { children: tx("academic.grade") }), _jsx("th", { children: tx("academic.previous-20") }), _jsx("th", { children: tx("academic.progress") })] }) }), _jsx("tbody", { children: courses.map((course) => (_jsxs(Fragment, { children: [_jsxs("tr", { className: styles.courseRow, onClick: () => setOpenCourse(openCourse === course.subject_id ? null : course.subject_id), children: [_jsxs("td", { children: [_jsx("div", { className: styles.studentName, children: course.name }), _jsxs("div", { className: styles.studentId, children: [course.code ?? "", isUniversity ? ` · ${course.credits} cr.` : ""] }), _jsx("div", { className: styles.courseToggle, children: openCourse === course.subject_id ? tx("academic.hide-breakdown") : tx("academic.show-breakdown") })] }), _jsx("td", { children: course.components.length === 0 ? "—" : `${course.components.length} ${tx("academic.components")}` }), _jsx("td", { children: fmt(course.total_percent) }), _jsx("td", { children: fmt(course.average_20) }), _jsxs("td", { children: [course.grade ?? "—", localized(course, "mention") && _jsx("div", { className: styles.studentId, children: localized(course, "mention") })] }), _jsx("td", { children: fmt(course.previous_average_20) }), _jsxs("td", { className: TREND[course.trend].cls, children: [tx(TREND[course.trend].key), course.change_20 !== null ? ` (${signed(course.change_20)})` : ""] })] }), openCourse === course.subject_id && (_jsx("tr", { children: _jsx("td", { colSpan: 7, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: tx("academic.assessment") }), _jsx("th", { children: tx("academic.score") }), _jsx("th", { children: tx("academic.maximum") }), _jsx("th", { children: "%" })] }) }), _jsxs("tbody", { children: [course.components.map((component, index) => (_jsxs("tr", { children: [_jsx("td", { children: component.label }), _jsx("td", { children: component.mark }), _jsx("td", { children: component.max_mark }), _jsx("td", { children: component.max_mark ? fmt((component.mark / component.max_mark) * 100, 1) : "—" })] }, `${component.label}-${index}`))), _jsxs("tr", { className: styles.total, children: [_jsx("td", { children: tx("common.total") }), _jsx("td", { children: course.components.reduce((sum, item) => sum + item.mark, 0) }), _jsx("td", { children: course.components.reduce((sum, item) => sum + item.max_mark, 0) }), _jsx("td", { children: fmt(course.total_percent, 1) })] })] })] }) }) }))] }, course.subject_id))) })] }))] }), _jsx("div", { className: styles.studentFoot, children: tx("academic.this-is-a-student-facing-record-contact-your-teacher-or") })] }), _jsxs("div", { className: styles.chartCard, children: [_jsx("h3", { className: styles.chartTitle, children: isUniversity ? tx("academic.gpa-history") : tx("academic.average-history") }), _jsx("div", { style: { height: 240 }, children: chartData.some((point) => point.value !== null) ? (_jsx(ResponsiveContainer, { width: "100%", height: "100%", children: _jsxs(LineChart, { data: chartData, children: [_jsx(CartesianGrid, { strokeDasharray: "3 3" }), _jsx(XAxis, { dataKey: "label" }), _jsx(YAxis, { domain: isUniversity ? [0, summary.gpa_scale ?? 4] : [0, 20] }), _jsx(Tooltip, {}), _jsx(Line, { type: "monotone", dataKey: "value", stroke: "#2563eb", strokeWidth: 2, connectNulls: true })] }) })) : (_jsx("p", { className: styles.subtitle, children: tx("academic.no-published-results-to-chart-yet") })) })] }), _jsx("p", { className: styles.studentFoot, style: { background: "transparent", border: 0 }, children: tx("academic.only-published-marks-are-shown-averages-are-calculated-from-your") })] }));
}
