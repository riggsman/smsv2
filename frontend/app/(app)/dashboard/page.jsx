import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { isFamilyRole, isPortalRole, portalHome } from "@/lib/access/role-portals";
import styles from "../admin.module.css";
const pill = (value) => /ACTIVE|HEALTHY|COMPLETED|PAID|APPROVED/i.test(value)
    ? styles.pillGreen
    : /PENDING|EXPIRING|PROCESSING|REVIEW/i.test(value)
        ? styles.pillAmber
        : /EXPIRED|SUSPENDED|FAILED|CANCELLED|DISABLED/i.test(value)
            ? styles.pillRed
            : styles.pillBlue;
function Stat({ label, value, note, icon }) {
    return (_jsxs("div", { className: styles.stat, children: [_jsxs("div", { className: styles.statTop, children: [_jsx("span", { children: label }), _jsx("span", { className: styles.statIcon, children: icon })] }), _jsx("strong", { children: value }), _jsx("span", { className: styles.trend, children: note })] }));
}
function Panel({ title, action, children }) {
    return (_jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: title }), action && _jsxs(Link, { href: action.href, className: `${styles.btn} ${styles.btnSmall}`, children: [action.label, " \u2192"] })] }), children] }));
}
function QuickLinks({ links }) {
    return (_jsx("div", { children: links.map((link) => (_jsxs("div", { className: styles.activity, style: { justifyContent: "space-between" }, children: [_jsx("b", { children: link.label }), _jsx(Link, { href: link.href, className: `${styles.btn} ${styles.btnSmall}`, children: "Open \u2192" })] }, link.href))) }));
}
export default function Dashboard() {
    const router = useRouter();
    const { user } = useAuthStore();
    const isPlatform = user?.userType === "PLATFORM";
    const isProprietor = user?.role === "PROPRIETOR";
    const isPortal = isPortalRole(user?.role) || isFamilyRole(user?.role);
    const en = user?.language === "EN";
    const [schools, setSchools] = useState([]);
    const [subscriptions, setSubscriptions] = useState([]);
    const [tenant, setTenant] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    useEffect(() => {
        if (isProprietor || isPortal)
            router.replace(portalHome(user?.role));
    }, [isProprietor, isPortal, router, user?.role]);
    useEffect(() => {
        if (isProprietor || isPortal)
            return;
        let active = true;
        setLoading(true);
        setError(null);
        const all = async () => {
            try {
                if (isPlatform) {
                    const [schoolRows, subscriptionRows] = await Promise.all([
                        api.get("/schools").catch(() => []),
                        api.get("/platform/subscriptions").catch(() => []),
                    ]);
                    if (active) {
                        setSchools(Array.isArray(schoolRows) ? schoolRows : []);
                        setSubscriptions(Array.isArray(subscriptionRows) ? subscriptionRows : []);
                    }
                    return;
                }
                const [kpis, students, teachers, invoices, assessments, logs] = await Promise.all([
                    api.get("/reports/dashboard/kpis").catch(() => []),
                    api.get("/admission/students?limit=1000").catch(() => []),
                    api.get("/teachers?limit=1000").catch(() => []),
                    api.get("/fees/invoices?limit=1000").catch(() => []),
                    api.get("/academics/assessments?limit=1000").catch(() => []),
                    api.get("/audit/logs?limit=5").catch(() => []),
                ]);
                if (!active)
                    return;
                const names = [tx("common.students"), tx("common.teachers"), tx("common.invoices"), tx("academic.assessments")];
                const counts = [students?.length ?? 0, teachers?.length ?? 0, invoices?.length ?? 0, assessments?.length ?? 0];
                setTenant({
                    names,
                    counts,
                    kpis: Array.isArray(kpis) ? kpis : [],
                    activity: (logs || []).map((log) => `${log.action} · ${log.entity}${log.at ? ` · ${new Date(log.at).toLocaleDateString()}` : ""}`),
                });
            }
            catch (caught) {
                if (active)
                    setError(caught instanceof Error ? caught.message : "Request failed");
            }
            finally {
                if (active)
                    setLoading(false);
            }
        };
        void all();
        return () => { active = false; };
    }, [isPlatform, isProprietor, isPortal, en]);
    const platformStats = useMemo(() => {
        const activeSchools = schools.filter((school) => school.status === "ACTIVE").length;
        const horizon = Date.now() + 7 * 24 * 60 * 60 * 1000;
        const attention = subscriptions.filter((item) => item.status === "ACTIVE" && new Date(item.expires_at).getTime() <= horizon).length;
        return { activeSchools, attention };
    }, [schools, subscriptions]);
    if (isProprietor || isPortal)
        return _jsx("div", { className: styles.page, children: _jsx("div", { className: styles.empty, children: tx("auth.opening-your-dashboard") }) });
    if (error)
        return _jsx("div", { className: styles.page, children: _jsx("div", { className: styles.error, children: error }) });
    if (isPlatform) {
        return (_jsxs("div", { className: styles.page, children: [_jsxs("div", { className: styles.crumb, children: ["EduSphere / ", tx("navigation.platform-administration"), " / Dashboard"] }), _jsxs("div", { className: styles.head, children: [_jsxs("div", { children: [_jsx("div", { className: `${styles.tag} ${styles.tagPlatform}`, children: "PLATFORM ADMIN VIEW \u00B7 GLOBAL" }), _jsx("h1", { children: tx("navigation.platform-dashboard") }), _jsx("p", { children: loading ? tx("auth.opening-your-dashboard") : tx("common.global-overview-of-tenants-subscriptions-configuration-and-system-operations") })] }), _jsxs("div", { className: styles.actions, children: [_jsxs(Link, { href: "/platform/schools", className: `${styles.btn} ${styles.btnPrimary}`, children: ["\uFF0B ", tx("navigation.add-institution")] }), _jsx(Link, { href: "/platform/subscriptions", className: styles.btn, children: tx("navigation.manage-subscriptions") })] })] }), _jsxs("div", { className: styles.stats, children: [_jsx(Stat, { label: tx("common.institutions"), value: schools.length, note: tx("common.managed-tenants"), icon: "\u2302" }), _jsx(Stat, { label: tx("common.active-tenants"), value: platformStats.activeSchools, note: tx("common.operational"), icon: "\u25C9" }), _jsx(Stat, { label: tx("common.subscriptions"), value: subscriptions.length, note: tx("common.tenant-records"), icon: "\u25A3" }), _jsx(Stat, { label: tx("common.needs-attention"), value: platformStats.attention, note: tx("common.expiring-within-7-days"), icon: "\u26A0" })] }), _jsxs("div", { className: styles.contentGrid, children: [_jsx("div", { children: _jsx(Panel, { title: tx("common.tenant-subscriptions"), action: { label: tx("common.view-all"), href: "/platform/subscriptions" }, children: subscriptions.length === 0 ? _jsx("div", { className: styles.empty, children: tx("common.no-subscriptions-found") }) : (_jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: tx("common.institution") }), _jsx("th", { children: tx("subscription.plan") }), _jsx("th", { children: tx("common.access") }), _jsx("th", { children: tx("common.expires") })] }) }), _jsx("tbody", { children: subscriptions.slice(0, 6).map((item) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: item.school_name ?? `#${item.school_id}` }) }), _jsx("td", { children: item.plan_name ?? "—" }), _jsx("td", { children: _jsx("span", { className: `${styles.pill} ${pill(item.access_state)}`, children: item.access_state }) }), _jsx("td", { children: new Date(item.expires_at).toLocaleDateString() })] }, item.id))) })] }) })) }) }), _jsx("div", { children: _jsx(Panel, { title: tx("navigation.governance-shortcuts"), children: _jsx(QuickLinks, { links: [
                                        { label: tx("common.manage-institutions"), href: "/platform/schools" },
                                        { label: tx("common.module-catalogue"), href: "/platform/modules" },
                                        { label: tx("common.permission-policies"), href: "/platform/permissions" },
                                        { label: tx("common.subscription-plans"), href: "/platform/subscriptions" },
                                    ] }) }) })] })] }));
    }
    return (_jsxs("div", { className: styles.page, children: [_jsxs("div", { className: styles.crumb, children: ["EduSphere / ", tx("navigation.tenant-workspace"), " / Dashboard"] }), _jsxs("div", { className: styles.head, children: [_jsxs("div", { children: [_jsxs("div", { className: `${styles.tag} ${styles.tagTenant}`, children: ["TENANT VIEW \u00B7 ", user?.institutionName || "INSTITUTION"] }), _jsx("h1", { children: tx("common.tenant-dashboard") }), _jsx("p", { children: loading ? tx("auth.opening-your-dashboard") : tx("common.a-live-operational-overview-of-your-institution-based-on-server") })] }), _jsxs("div", { className: styles.actions, children: [_jsxs(Link, { href: "/admission", className: `${styles.btn} ${styles.btnPrimary}`, children: ["\uFF0B ", tx("common.add-student")] }), _jsx(Link, { href: "/fees/invoices", className: styles.btn, children: tx("common.finance") })] })] }), _jsx("div", { className: styles.stats, children: (tenant?.kpis.length ? tenant.kpis.slice(0, 4) : tenant?.names.map((label, index) => ({ label, value: tenant.counts[index] })) ?? []).map((kpi, index) => (_jsx(Stat, { label: kpi.label, value: kpi.value, note: tx("common.live-record-count"), icon: ["♙", "♟", "▣", "＄"][index] ?? "▦" }, `${kpi.label}-${index}`))) }), _jsxs("div", { className: styles.contentGrid, children: [_jsxs("div", { children: [_jsx(Panel, { title: tx("common.operational-snapshot"), action: { label: tx("common.open-records"), href: "/reports" }, children: _jsx("div", { className: styles.chart, children: (tenant?.counts ?? []).map((value, index) => {
                                        const max = Math.max(1, ...(tenant?.counts ?? [1]));
                                        return (_jsxs("div", { className: styles.barWrap, children: [_jsx("div", { className: styles.bar, style: { height: `${Math.max(4, (value / max) * 100)}%` } }), _jsx("span", { className: styles.barLabel, children: tenant?.names[index] })] }, tenant?.names[index] ?? index));
                                    }) }) }), _jsx(Panel, { title: tx("common.recent-activity"), action: { label: tx("common.audit-log"), href: "/audit" }, children: (tenant?.activity.length ?? 0) === 0
                                    ? _jsx("div", { className: styles.empty, children: tx("common.no-audit-events-recorded") })
                                    : tenant?.activity.map((entry, index) => (_jsxs("div", { className: styles.activity, children: [_jsx("span", { className: styles.dot }), _jsx("div", { children: _jsx("b", { children: entry }) })] }, `${entry}-${index}`))) })] }), _jsx("div", { children: _jsx(Panel, { title: tx("common.tasks-requiring-attention"), children: _jsx(QuickLinks, { links: [
                                    { label: tx("common.approve-marks"), href: "/principal/approvals" },
                                    { label: tx("common.lock-closed-terms"), href: "/academics/term-locks" },
                                    { label: tx("common.configure-fee-structures"), href: "/fees/structures" },
                                    { label: tx("common.review-audit-trail"), href: "/audit" },
                                ] }) }) })] })] }));
}
