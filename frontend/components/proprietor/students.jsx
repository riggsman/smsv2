import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api/client";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { buildPopulation, formatCount, formatDate, formatPercent, isEnrolled, toneForStatus, visibleStudents, } from "./analytics";
import { Card, DetailGrid, Empty, Kpi, KpiGrid, PageHead, Pill, Section, Table } from "./ui";
function labelStatus(student) {
    if (student.application_status && ["SUBMITTED", "PENDING", "AWAITING", "AWAITING_APPROVAL", "REVIEW"].includes(student.application_status.toUpperCase())) {
        return student.application_status;
    }
    return student.status;
}
export function StudentsView() {
    const params = useSearchParams();
    const { data, filters, years } = useProprietor();
    const population = useMemo(() => buildPopulation(data, filters, years), [data, filters, years]);
    const [className, setClassName] = useState(params.get("class") || "all");
    const [gender, setGender] = useState(params.get("gender") || "all");
    const [status, setStatus] = useState(params.get("status") || "all");
    const [search, setSearch] = useState("");
    const [selected, setSelected] = useState(null);
    const [exporting, setExporting] = useState(false);
    const [exportError, setExportError] = useState(null);
    const exportStudents = async () => {
        const query = new URLSearchParams();
        if (filters.year && filters.year !== "all")
            query.set("academic_year", filters.year);
        if (className && className !== "all")
            query.set("class_name", className);
        if (gender && gender !== "all")
            query.set("gender", gender);
        if (status && status !== "all")
            query.set("status", status);
        if (search.trim())
            query.set("search", search.trim());
        const suffix = query.toString() ? `?${query.toString()}` : "";
        const filename = filters.year && filters.year !== "all" ? `students-${filters.year}.csv` : "students.csv";
        setExporting(true);
        setExportError(null);
        try {
            await api.download(`/admission/students/export${suffix}`, filename);
        }
        catch (error) {
            setExportError(error.message || "Unable to export students");
        }
        finally {
            setExporting(false);
        }
    };
    useEffect(() => {
        setClassName(params.get("class") || "all");
        setGender(params.get("gender") || "all");
        setStatus(params.get("status") || "all");
    }, [params]);
    const classes = useMemo(() => [...new Set(data.students.map((student) => student.class_name || "Unassigned"))].sort(), [data.students]);
    const rows = useMemo(() => visibleStudents(data, filters.year, { className, gender, status, search }), [data, filters.year, className, gender, status, search]);
    return (_jsxs("div", { className: styles.section, children: [_jsx(PageHead, { eyebrow: "Population management", title: "Student overview", subtitle: "Enrolment, gender and student records for the selected academic year. Withdrawn students are not counted as enrolled.", children: _jsxs("div", { className: styles.actions, children: [_jsx("button", { type: "button", className: styles.btn, onClick: exportStudents, disabled: exporting, children: exporting ? "Exporting…" : "Export students" }), exportError ? _jsx("p", { className: styles.note, children: exportError }) : null] }) }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Enrolled", value: formatCount(population.enrolled), note: `Across ${formatCount(population.classCount)} classes` }), _jsx(Kpi, { label: "Male", value: formatCount(population.male), note: formatPercent(population.enrolled ? (population.male / population.enrolled) * 100 : null, 1) + " of enrolment" }), _jsx(Kpi, { label: "Female", value: formatCount(population.female), note: formatPercent(population.enrolled ? (population.female / population.enrolled) * 100 : null, 1) + " of enrolment" }), _jsx(Kpi, { label: "New admissions", value: formatCount(population.newcomers), note: `${formatCount(population.returning)} returning · ${formatCount(population.pending)} pending` })] }), _jsx(Section, { title: "Students outside the enrolled total", subtitle: "Pending applications, transfers, graduates and inactive records for the selected year.", children: _jsx("div", { className: styles.stats, children: [
                        ["Pending approval", population.pending],
                        ["Inactive", population.inactive],
                        ["Transferred", population.transferred],
                        ["Graduated", population.graduated],
                        ["Suspended", population.suspended],
                    ].map(([label, value]) => (_jsxs("div", { className: styles.stat, children: [_jsx("div", { className: styles.statLabel, children: label }), _jsx("div", { className: styles.statValue, children: formatCount(Number(value)) })] }, String(label)))) }) }), _jsx(Section, { title: "Student directory", subtitle: "Search and filters apply to the selected academic year.", children: _jsxs(Card, { children: [_jsxs("div", { className: `${styles.toolbar} ${styles.noPrint}`, children: [_jsx("input", { className: styles.search, value: search, onChange: (event) => setSearch(event.target.value), placeholder: "Search name, registration number or phone" }), _jsxs("select", { className: styles.select, value: className, onChange: (event) => setClassName(event.target.value), children: [_jsx("option", { value: "all", children: "All classes" }), classes.map((name) => _jsx("option", { value: name, children: name }, name))] }), _jsxs("select", { className: styles.select, value: gender, onChange: (event) => setGender(event.target.value), children: [_jsx("option", { value: "all", children: "All genders" }), _jsx("option", { value: "male", children: "Male" }), _jsx("option", { value: "female", children: "Female" })] }), _jsxs("select", { className: styles.select, value: status, onChange: (event) => setStatus(event.target.value), children: [_jsx("option", { value: "all", children: "All statuses" }), _jsx("option", { value: "enrolled", children: "Enrolled" }), _jsx("option", { value: "pending", children: "Pending" }), _jsx("option", { value: "graduated", children: "Graduated" }), _jsx("option", { value: "transferred", children: "Transferred" }), _jsx("option", { value: "inactive", children: "Inactive" }), _jsx("option", { value: "rejected", children: "Rejected" })] })] }), rows.length === 0 ? _jsx(Empty, { children: "No students match this filter." }) : (_jsx(Table, { head: ["Student", "Registration", "Gender", "Class", "Stream", "Status", ""], children: rows.map((student) => (_jsxs("tr", { className: styles.clickRow, onClick: () => setSelected(student), children: [_jsx("td", { children: _jsx("b", { children: student.name }) }), _jsx("td", { children: student.registration_number || "—" }), _jsx("td", { children: student.gender || "—" }), _jsx("td", { children: student.class_name || "Unassigned" }), _jsx("td", { children: student.stream_name || "—" }), _jsx("td", { children: _jsx(Pill, { tone: toneForStatus(labelStatus(student)), children: labelStatus(student) }) }), _jsx("td", { children: isEnrolled(student) ? "Enrolled" : "Not enrolled" })] }, student.id))) })), selected ? (_jsxs("div", { className: styles.detail, children: [_jsx("h3", { children: selected.name }), _jsx(DetailGrid, { rows: [
                                        { label: "Registration number", value: selected.registration_number || "—" },
                                        { label: "Gender", value: selected.gender || "Not recorded" },
                                        { label: "Date of birth", value: formatDate(selected.dob) },
                                        { label: "Phone", value: selected.phone || "Not recorded" },
                                        { label: "Email", value: selected.email || "Not recorded" },
                                        { label: "Address", value: selected.address || "Not recorded" },
                                        { label: "Class", value: selected.class_name || "Unassigned" },
                                        { label: "Stream", value: selected.stream_name || "—" },
                                        { label: "Academic year", value: selected.academic_year || "—" },
                                        { label: "Student status", value: selected.status },
                                        { label: "Application", value: selected.application_status || "—" },
                                        { label: "Guardian", value: [selected.guardian_name, selected.guardian_phone].filter(Boolean).join(" · ") || "Not recorded" },
                                    ] })] })) : null] }) })] }));
}
