import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo, useState } from "react";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { buildStaff, formatCount, formatDate, formatRole, toneForStatus } from "./analytics";
import { Card, DetailGrid, Empty, ExportButton, Kpi, KpiGrid, PageHead, Pill, Section, Table } from "./ui";
export function StaffView() {
    const { data, filters } = useProprietor();
    const staff = useMemo(() => buildStaff(data, filters), [data, filters]);
    const [search, setSearch] = useState("");
    const [category, setCategory] = useState("all");
    const [status, setStatus] = useState("all");
    const [selected, setSelected] = useState(null);
    const rows = staff.rows.filter((row) => {
        if (category !== "all" && row.category !== category)
            return false;
        if (status !== "all" && row.status !== status)
            return false;
        const query = search.trim().toLowerCase();
        if (!query)
            return true;
        return [row.name, row.staffId, row.specialty, row.classes, row.subjects, row.role]
            .filter(Boolean)
            .some((value) => String(value).toLowerCase().includes(query));
    });
    return (_jsxs("div", { className: styles.section, children: [_jsx(PageHead, { eyebrow: "People and workforce", title: "Staff directory", subtitle: "Read-only employee records. Teaching assignments follow the selected academic year. Gender, photograph and home address are not stored.", children: _jsx(ExportButton, { label: "Export directory", path: "/exports/staff", filename: "staff.csv", query: { academic_year: filters.year, category, status, search } }) }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Total staff", value: formatCount(staff.total), note: "Students and parents are excluded" }), _jsx(Kpi, { label: "Teaching", value: formatCount(staff.teaching), note: "People with a teacher record" }), _jsx(Kpi, { label: "Administrative", value: formatCount(staff.administrative), note: "Leadership, bursar and proprietor" }), _jsx(Kpi, { label: "Active", value: formatCount(staff.active), note: `${formatCount(staff.inactive)} inactive · ${formatCount(staff.support)} support` })] }), _jsx(Section, { title: "Employee records", subtitle: "Select a person to see the details this school has recorded.", children: _jsxs(Card, { children: [_jsxs("div", { className: `${styles.toolbar} ${styles.noPrint}`, children: [_jsx("input", { className: styles.search, value: search, onChange: (event) => setSearch(event.target.value), placeholder: "Search name, staff ID or subject" }), _jsxs("select", { className: styles.select, value: category, onChange: (event) => setCategory(event.target.value), children: [_jsx("option", { value: "all", children: "All categories" }), _jsx("option", { value: "Teaching", children: "Teaching" }), _jsx("option", { value: "Administrative", children: "Administrative" }), _jsx("option", { value: "Support", children: "Support" })] }), _jsxs("select", { className: styles.select, value: status, onChange: (event) => setStatus(event.target.value), children: [_jsx("option", { value: "all", children: "All statuses" }), _jsx("option", { value: "ACTIVE", children: "Active" }), _jsx("option", { value: "INACTIVE", children: "Inactive" })] })] }), rows.length === 0 ? _jsx(Empty, { children: "No staff records match this filter." }) : (_jsx(Table, { head: ["Staff member", "Staff ID", "Category", "Role", "Specialty", "Status", ""], children: rows.map((row) => (_jsxs("tr", { className: styles.clickRow, onClick: () => setSelected(row), children: [_jsx("td", { children: _jsx("b", { children: row.name }) }), _jsx("td", { children: row.staffId }), _jsx("td", { children: row.category }), _jsx("td", { children: formatRole(row.role) }), _jsx("td", { children: row.specialty || "—" }), _jsx("td", { children: _jsx(Pill, { tone: toneForStatus(row.status), children: row.status }) }), _jsx("td", { className: styles.link, children: "View profile" })] }, row.key))) })), selected ? (_jsxs("div", { className: styles.detail, children: [_jsx("h3", { children: selected.name }), _jsx(DetailGrid, { rows: [
                                        { label: "Staff ID", value: selected.staffId },
                                        { label: "Gender", value: "Not recorded" },
                                        { label: "Phone", value: selected.phone || "Not recorded" },
                                        { label: "Email", value: selected.email || "Not recorded" },
                                        { label: "Address", value: "Not recorded" },
                                        { label: "Qualification", value: "Not recorded" },
                                        { label: "Specialisation", value: selected.specialty || "Not recorded" },
                                        { label: "Department", value: "Not recorded" },
                                        { label: "Position", value: formatRole(selected.role) },
                                        { label: "Category", value: selected.category },
                                        { label: "Employment status", value: selected.status },
                                        { label: "On record since", value: formatDate(selected.since) },
                                        { label: "Assigned classes", value: selected.classes },
                                        { label: "Assigned subjects", value: selected.subjects },
                                        { label: "Form master", value: selected.formMaster },
                                    ] })] })) : null] }) })] }));
}
