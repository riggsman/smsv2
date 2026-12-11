import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo, useState } from "react";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { formatDate } from "./analytics";
import { Card, Empty, PageHead, Pill, Table } from "./ui";
export function AuditView() {
    const { data, filters } = useProprietor();
    const [search, setSearch] = useState("");
    const unavailable = data.warnings.includes("audit log");
    const rows = useMemo(() => {
        const query = search.trim().toLowerCase();
        return data.audit.filter((log) => {
            if (filters.year !== "all" && log.academic_year && log.academic_year !== filters.year)
                return false;
            if (!query)
                return true;
            return [log.action, log.entity, log.entity_id, log.user_id, log.ip]
                .filter((value) => value != null)
                .some((value) => String(value).toLowerCase().includes(query));
        });
    }, [data.audit, filters.year, search]);
    return (_jsxs("div", { className: styles.section, children: [_jsx(PageHead, { eyebrow: "Governance", title: "Audit log", subtitle: "Important administrative actions recorded for this school. This view does not change any record.", children: _jsx("input", { className: styles.search, value: search, onChange: (event) => setSearch(event.target.value), placeholder: "Search action, record or user" }) }), _jsx(Card, { children: unavailable ? _jsx(Empty, { children: "The audit log could not be loaded for this account." }) : rows.length === 0 ? _jsx(Empty, { children: "No audit events for this filter." }) : (_jsx(Table, { head: ["When", "Action", "Record", "Reference", "User", "Year"], children: rows.map((log) => (_jsxs("tr", { children: [_jsx("td", { children: formatDate(log.at) }), _jsx("td", { children: _jsx(Pill, { tone: log.action === "DELETE" ? "bad" : log.action === "CREATE" ? "good" : "info", children: log.action }) }), _jsx("td", { children: _jsx("b", { children: log.entity }) }), _jsx("td", { children: log.entity_id || "—" }), _jsx("td", { children: log.user_id ?? "—" }), _jsx("td", { children: log.academic_year || "—" })] }, log.id))) })) })] }));
}
