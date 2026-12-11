import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { isPortalRole, portalDefinition } from "@/lib/access/role-portals";
import styles from "@/components/proprietor/proprietor.module.css";
import { listYears } from "@/components/proprietor/analytics";
import { readInstitutionAcademicYear, yearsWithConfigured } from "@/lib/academic/current-year";
import { EMPTY_WORKSPACE, } from "@/components/proprietor/types";
const Context = createContext(null);
const EMPTY = { ...EMPTY_WORKSPACE, attendance: [], timetable: [] };
const NEEDS = {
    PRINCIPAL: ["students", "teachers", "memberships", "assignments", "invoices", "payments", "grades", "assessments", "classes", "streams", "subjects", "attendance", "timetable"],
    VICE_PRINCIPAL: ["students", "teachers", "memberships", "assignments", "grades", "assessments", "classes", "streams", "subjects", "attendance", "timetable"],
    BURSAR: ["students", "invoices", "payments", "classes"],
    TEACHER: ["students", "myAssignments", "grades", "assessments", "classes", "streams", "subjects", "attendance", "timetable"],
};
const PATHS = {
    students: "/admission/students?limit=1000",
    teachers: "/teachers?limit=1000",
    memberships: "/institution/memberships",
    assignments: "/teachers/assignments?limit=1000",
    myAssignments: "/teachers/my-assignments",
    invoices: "/fees/invoices?limit=1000",
    payments: "/fees/payments?limit=1000",
    grades: "/academics/grades?limit=1000",
    assessments: "/academics/assessments?limit=1000",
    classes: "/academic/classes?limit=1000",
    streams: "/academic/streams?limit=1000",
    subjects: "/academic/subjects?limit=1000",
    attendance: "/attendance/student?limit=1000",
    timetable: "/attendance/timetable/entries?limit=1000",
};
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
export function usePortal() {
    const value = useContext(Context);
    if (!value)
        throw new Error("Staff portal is unavailable");
    return value;
}
function FilterBar() {
    const { filters, setFilters, years } = usePortal();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const periodOptions = university
        ? [["1", "First semester"], ["2", "Second semester"]]
        : [["1", "First term"], ["2", "Second term"], ["3", "Third term"]];
    return (_jsxs("div", { className: `${styles.filters} ${styles.noPrint}`, children: [_jsxs("div", { className: styles.filterGroup, children: [_jsxs("label", { className: styles.field, children: [_jsx("span", { children: "Academic year" }), _jsxs("select", { className: styles.select, value: filters.year, onChange: (event) => setFilters({ ...filters, year: event.target.value }), children: [_jsx("option", { value: "all", children: "All years" }), years.map((year) => (_jsx("option", { value: year, children: year }, year)))] })] }), _jsxs("label", { className: styles.field, children: [_jsx("span", { children: university ? "Academic semester" : "Academic term" }), _jsxs("select", { className: styles.select, value: filters.term, onChange: (event) => setFilters({ ...filters, term: event.target.value }), children: [_jsx("option", { value: "all", children: university ? "All semesters" : "All terms" }), periodOptions.map(([value, label]) => (_jsx("option", { value: value, children: label }, value)))] })] })] }), _jsxs("div", { className: styles.filterSummary, children: [university ? "Semester" : "Term", " filter applies to academic results. Other totals follow the selected year."] })] }));
}
export function PortalProvider({ children }) {
    const user = useAuthStore((state) => state.user);
    const role = isPortalRole(user?.role) ? user.role : null;
    const [hydrated, setHydrated] = useState(false);
    const [loading, setLoading] = useState(true);
    const [data, setData] = useState(EMPTY);
    const [filters, setFilters] = useState({ year: "all", term: "all" });
    const [configuredYear, setConfiguredYear] = useState("");
    useEffect(() => {
        setHydrated(useAuthStore.persist.hasHydrated());
        return useAuthStore.persist.onFinishHydration(() => setHydrated(true));
    }, []);
    useEffect(() => {
        if (!hydrated || !role)
            return;
        let active = true;
        const warnings = [];
        const truncated = [];
        const wanted = new Set(NEEDS[role]);
        const run = async () => {
            const pull = (key, label) => wanted.has(key) ? loadList(PATHS[key], label, warnings, truncated) : Promise.resolve([]);
            const [students, teachers, memberships, assignments, myAssignments, invoices, payments, grades, assessments, classes, streams, subjects, attendance, timetable] = await Promise.all([
                pull("students", "students"),
                pull("teachers", "staff"),
                pull("memberships", "staff directory"),
                pull("assignments", "teaching assignments"),
                pull("myAssignments", "assigned classes"),
                pull("invoices", "invoices"),
                pull("payments", "payments"),
                pull("grades", "results"),
                pull("assessments", "assessments"),
                pull("classes", "classes"),
                pull("streams", "streams"),
                pull("subjects", "subjects"),
                pull("attendance", "attendance"),
                pull("timetable", "timetable"),
            ]);
            if (!active)
                return;
            const next = {
                ...EMPTY_WORKSPACE,
                students,
                teachers,
                memberships,
                assignments: role === "TEACHER" ? myAssignments : assignments,
                invoices,
                payments,
                grades,
                assessments,
                classes,
                streams,
                subjects,
                attendance,
                timetable,
                warnings,
                truncated,
            };
            const configured = await readInstitutionAcademicYear();
            setConfiguredYear(configured);
            setData(next);
            setFilters({ year: configured || listYears(next)[0] || "all", term: "all" });
            setLoading(false);
        };
        void run();
        return () => {
            active = false;
        };
    }, [hydrated, role]);
    const years = useMemo(() => yearsWithConfigured(listYears(data), configuredYear), [data, configuredYear]);
    const value = useMemo(() => (role ? { role, data, filters, setFilters, years, userName: user?.name || portalDefinition(role).short } : null), [role, data, filters, years, user?.name]);
    if (!hydrated) {
        return _jsx("div", { className: styles.empty, children: "Loading your portal\u2026" });
    }
    if (!role || !value) {
        return (_jsxs("div", { className: `${styles.card} ${styles.restricted}`, children: [_jsx("h1", { className: styles.title, children: "Access restricted" }), _jsx("p", { className: styles.sub, children: "This portal is reserved for the principal, vice principal, bursar and teaching staff." })] }));
    }
    const copy = portalDefinition(role);
    return (_jsx(Context.Provider, { value: value, children: _jsxs("div", { className: styles.workspace, children: [_jsx("p", { className: styles.banner, children: copy.banner }), loading ? _jsx("p", { className: styles.note, children: "Refreshing figures\u2026" }) : null, data.warnings.length > 0 ? _jsxs("p", { className: styles.note, children: ["Some records could not be loaded: ", data.warnings.join(", "), "."] }) : null, data.truncated.length > 0 ? _jsxs("p", { className: styles.note, children: ["Showing the first 1,000 ", data.truncated.join(", "), " records."] }) : null, _jsx(FilterBar, {}), children] }) }));
}
