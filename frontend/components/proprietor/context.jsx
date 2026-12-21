import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import styles from "./proprietor.module.css";
import { readInstitutionAcademicYears } from "@/lib/academic/current-year";
import { applyHealthThresholds } from "./analytics";
import { EMPTY_WORKSPACE, } from "./types";
const Context = createContext(null);
async function loadList(path, label, warnings, truncated) {
    try {
        const data = await api.get(path);
        const rows = Array.isArray(data) ? data : [];
        if (rows.length >= 1000)
            truncated.push(label);
        return rows;
    }
    catch {
        warnings.push(label);
        return [];
    }
}
export function useProprietor() {
    const value = useContext(Context);
    if (!value)
        throw new Error("Proprietor workspace is unavailable");
    return value;
}
function FilterBar() {
    const { filters, setFilters, years } = useProprietor();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const periodOptions = university
        ? [["1", "First semester"], ["2", "Second semester"]]
        : [["1", "First term"], ["2", "Second term"], ["3", "Third term"]];
    const yearLabel = filters.year && filters.year !== "all" ? filters.year : "—";
    const termLabel = filters.term === "all"
        ? (university ? "All semesters" : "All terms")
        : periodOptions.find(([value]) => value === filters.term)?.[1] || filters.term;
    return (_jsxs("div", { className: `${styles.filters} ${styles.noPrint}`, children: [_jsxs("div", { className: styles.filterGroup, children: [_jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Academic year" }), _jsxs("select", { className: styles.select, value: filters.year, onChange: (event) => setFilters({ ...filters, year: event.target.value }), children: years.length
    ? years.map((year) => (_jsx("option", { value: year, children: year }, year)))
    : _jsx("option", { value: "", children: "No academic year" }) })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: university ? "Academic semester" : "Academic term" }), _jsxs("select", { className: styles.select, value: filters.term, onChange: (event) => setFilters({ ...filters, term: event.target.value }), children: [_jsx("option", { value: "all", children: university ? "All semesters" : "All terms" }), periodOptions.map(([value, label]) => (_jsx("option", { value: value, children: label }, value)))] })] }), _jsxs("div", { className: styles.field, children: [_jsx("span", { children: "Scope" }), _jsx("div", { className: styles.scope, children: "Whole school" })] })] }), _jsxs("div", { className: styles.filterSummary, children: ["Selected: ", _jsx("b", { children: yearLabel }), " \u00B7 ", termLabel, " \u00B7 Whole school. ", university ? "Semester" : "Term", " applies to academic results."] })] }));
}
export function ProprietorProvider({ children }) {
    const user = useAuthStore((state) => state.user);
    const [hydrated, setHydrated] = useState(false);
    const [loading, setLoading] = useState(true);
    const [data, setData] = useState(EMPTY_WORKSPACE);
    const [filters, setFilters] = useState({ year: "", term: "all" });
    const [years, setYears] = useState([]);
    useEffect(() => {
        setHydrated(useAuthStore.persist.hasHydrated());
        return useAuthStore.persist.onFinishHydration(() => setHydrated(true));
    }, []);
    useEffect(() => {
        if (!hydrated || user?.role !== "PROPRIETOR")
            return;
        let active = true;
        const warnings = [];
        const truncated = [];
        const run = async () => {
            const [students, teachers, memberships, assignments, formMasters, invoices, payments, grades, assessments, classes, streams, subjects, streamAssignments, audit, applications] = await Promise.all([
                loadList("/admission/students?limit=1000", "students", warnings, truncated),
                loadList("/teachers?limit=1000", "staff", warnings, truncated),
                loadList("/institution/memberships", "staff directory", warnings, truncated),
                loadList("/teachers/assignments?limit=1000", "staff assignments", warnings, truncated),
                loadList("/teachers/form-masters?limit=1000", "form masters", warnings, truncated),
                loadList("/fees/invoices?limit=1000", "invoices", warnings, truncated),
                loadList("/fees/payments?limit=1000", "payments", warnings, truncated),
                loadList("/academics/grades?limit=1000", "results", warnings, truncated),
                loadList("/academics/assessments?limit=1000", "assessments", warnings, truncated),
                loadList("/academic/classes?limit=1000", "classes", warnings, truncated),
                loadList("/academic/streams?limit=1000", "streams", warnings, truncated),
                loadList("/academic/subjects?limit=1000", "subjects", warnings, truncated),
                loadList("/academic/stream-assignments?limit=1000", "class capacity", warnings, truncated),
                loadList("/audit/logs?limit=200", "audit log", warnings, truncated),
                loadList("/admission/applications", "admission applications", warnings, truncated),
            ]);
            let inventory = { items: [], purchases: [], expenses: [] };
            try {
                const loaded = await api.get("/inventory/summary");
                if (loaded && Array.isArray(loaded.items) && Array.isArray(loaded.purchases) && Array.isArray(loaded.expenses))
                    inventory = loaded;
                else
                    warnings.push("inventory");
            }
            catch {
                warnings.push("inventory");
            }
            let profile = null;
            try {
                profile = await api.get("/institution/profile");
            }
            catch {
                warnings.push("school profile");
            }
            if (!active)
                return;
            const next = {
                students,
                teachers,
                memberships,
                assignments,
                formMasters,
                invoices,
                payments,
                grades,
                assessments,
                classes,
                streams,
                subjects,
                streamAssignments,
                audit,
                applications,
                inventory,
                profile,
                warnings,
                truncated,
            };
            try {
                const stored = await api.get("/institution/health/thresholds");
                applyHealthThresholds(stored?.thresholds);
            }
            catch {
                warnings.push("health thresholds");
            }
            const catalog = await readInstitutionAcademicYears();
            setYears(catalog.years);
            setData(next);
            setFilters({ year: catalog.academic_year || catalog.years[0] || "", term: "all" });
            setLoading(false);
        };
        void run();
        return () => {
            active = false;
        };
    }, [hydrated, user?.role]);
    const value = useMemo(() => ({ data, filters, setFilters, years, userName: user?.name || "Proprietor" }), [data, filters, years, user?.name]);
    if (!hydrated) {
        return _jsx("div", { className: styles.empty, children: "Loading school intelligence\u2026" });
    }
    if (user?.role !== "PROPRIETOR") {
        return (_jsxs("div", { className: `${styles.card} ${styles.restricted}`, children: [_jsx("h1", { className: styles.title, children: "Access restricted" }), _jsx("p", { className: styles.sub, children: "This executive workspace is reserved for the school proprietor." })] }));
    }
    return (_jsx(Context.Provider, { value: value, children: _jsxs("div", { className: styles.workspace, children: [_jsx("p", { className: styles.banner, children: "Read-only proprietor access. Figures come from this school\u2019s records for the selected academic year. Outstanding fees are not treated as cash." }), loading ? _jsx("p", { className: styles.note, children: "Refreshing figures\u2026" }) : null, data.warnings.length > 0 ? (_jsxs("p", { className: styles.note, children: ["Some records could not be loaded: ", data.warnings.join(", "), "."] })) : null, data.truncated.length > 0 ? (_jsxs("p", { className: styles.note, children: ["Showing the first 1,000 ", data.truncated.join(", "), " records."] })) : null, _jsx(FilterBar, {}), children] }) }));
}
