import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { isFamilyRole, portalDefinition } from "@/lib/access/role-portals";
import styles from "@/components/proprietor/proprietor.module.css";
const Context = createContext(null);
export function useFamily() {
    const value = useContext(Context);
    if (!value)
        throw new Error("Family portal is unavailable");
    return value;
}
export function FamilyProvider({ children }) {
    const user = useAuthStore((state) => state.user);
    const role = isFamilyRole(user?.role) ? user.role : null;
    const [hydrated, setHydrated] = useState(false);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [name, setName] = useState(user?.name || "");
    const [students, setStudents] = useState([]);
    const [selectedId, setSelectedId] = useState(null);
    const [performance, setPerformance] = useState(null);
    const [period, setPeriod] = useState(null);
    const [tick, setTick] = useState(0);
    useEffect(() => {
        setHydrated(useAuthStore.persist.hasHydrated());
        return useAuthStore.persist.onFinishHydration(() => setHydrated(true));
    }, []);
    useEffect(() => {
        if (!hydrated || !role)
            return;
        let active = true;
        const run = async () => {
            setLoading(true);
            setError(null);
            try {
                const home = await api.get("/family/home");
                if (!active)
                    return;
                setName(home.name);
                setStudents(home.students);
                setSelectedId((current) => (current != null && home.students.some((item) => item.id === current) ? current : home.students[0]?.id ?? null));
            }
            catch (caught) {
                if (!active)
                    return;
                setError(caught instanceof Error ? caught.message : "Could not load this portal");
                setStudents([]);
            }
            finally {
                if (active)
                    setLoading(false);
            }
        };
        void run();
        return () => {
            active = false;
        };
    }, [hydrated, role, tick]);
    const student = students.find((item) => item.id === selectedId) ?? students[0] ?? null;
    useEffect(() => {
        setPeriod(null);
    }, [student?.id]);
    useEffect(() => {
        if (!role || !student || student.limited) {
            setPerformance(null);
            return;
        }
        let active = true;
        const run = async () => {
            const query = period
                ? `?academic_year=${encodeURIComponent(period.split("|")[0])}&term=${period.split("|")[1]}`
                : "";
            const path = role === "STUDENT" ? `/academics/me/performance${query}` : `/academics/performance/${student.id}${query}`;
            try {
                const next = await api.get(path);
                if (active)
                    setPerformance(next);
            }
            catch (caught) {
                if (!active)
                    return;
                if (caught instanceof ApiError && caught.status === 404)
                    setPerformance(null);
                else
                    setPerformance(null);
            }
        };
        void run();
        return () => {
            active = false;
        };
    }, [role, student, period]);
    const value = useMemo(() => role
        ? {
            role,
            name,
            students,
            student,
            setSelectedId,
            performance,
            period,
            setPeriod,
            reload: () => setTick((current) => current + 1),
        }
        : null, [role, name, students, student, performance, period]);
    if (!hydrated || (role && loading && students.length === 0 && !error)) {
        return _jsx("div", { className: styles.empty, children: "Loading your portal\u2026" });
    }
    if (!role || !value) {
        return (_jsxs("div", { className: `${styles.card} ${styles.restricted}`, children: [_jsx("h1", { className: styles.title, children: "Access restricted" }), _jsx("p", { className: styles.sub, children: "This portal is reserved for students and parents." })] }));
    }
    const copy = portalDefinition(role);
    return (_jsx(Context.Provider, { value: value, children: _jsxs("div", { className: styles.workspace, children: [_jsx("p", { className: styles.banner, children: copy.banner }), error ? _jsx("p", { className: styles.note, children: error }) : null, children] }) }));
}
