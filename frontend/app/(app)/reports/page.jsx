import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { promotionRunSchema, } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
export default function Reports() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("kpis");
    // State
    const [kpis, setKpis] = useState([]);
    const [auditLogs, setAuditLogs] = useState([]);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    // Forms
    const exportForm = useForm({
        resolver: zodResolver(promotionRunSchema),
        defaultValues: { year_from: "", year_to: "" },
    });
    useEffect(() => {
        fetchKpis();
        fetchAuditLogs();
    }, []);
    const fetchKpis = async () => {
        try {
            const res = await api.get("/reports/dashboard/kpis");
            setKpis(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load KPIs");
        }
    };
    const fetchAuditLogs = async () => {
        try {
            const res = await api.get("/audit/logs");
            setAuditLogs((res || []).map((a) => ({
                id: a.id,
                school_id: a.school_id,
                user_id: a.user_id,
                action: a.action,
                entity: a.entity,
                entity_id: a.entity_id,
                ip: a.ip,
                at: a.at,
            })));
        }
        catch (e) {
            setError(e.message || "Failed to load audit logs");
        }
    };
    const handleExportSubmit = async (values, type) => {
        setLoading(true);
        try {
            const res = await api.post(`/reports/${type}`, { ...values, format: "CSV" });
            const downloadUrl = res.download_url || "";
            await api.download(String(downloadUrl).replace(/^\/api\/v1/, ""), `${type}.csv`);
        }
        catch (e) {
            setError(e.message || `Failed to export ${type} report`);
        }
        finally {
            setLoading(false);
        }
    };
    const t = {
        kpis: tx("common.kpis"),
        exports: tx("reports.reports-export"),
        audit: tx("common.audit-log-2"),
        notifications: tx("common.notification-settings"),
        add: tx("common.generate"),
        download: tx("common.download"),
        academicYear: tx("common.academic-year-2"),
        from: tx("common.from-2"),
        to: tx("common.to-2"),
        format: tx("common.format"),
        csv: "CSV",
        pdf: "PDF",
        action: tx("subscription.action"),
        entity: tx("common.entity"),
        user: tx("common.user"),
        date: tx("common.date"),
        ip: tx("reports.ip-address"),
        noData: tx("common.no-data"),
        feesReport: tx("common.fee-report"),
        attendanceReport: tx("common.attendance-report"),
        gradeReport: tx("common.grade-report"),
        promotionReport: tx("common.promotion-list"),
        notificationSettings: tx("common.notification-settings"),
        mode: tx("common.mode"),
        orderedFallback: tx("common.ordered-fallback"),
        broadcast: tx("common.broadcast"),
        channels: tx("common.channels"),
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.reports-dashboards") }), _jsx("p", { className: "text-gray-600", children: tx("common.role-based-kpis-csv-pdf-exports-audit-log-notification-settings") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsx("div", { className: "flex gap-2", children: ["kpis", "exports", "audit", "notifications"].map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "kpis" && (_jsx("div", { className: "grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4", children: kpis.length === 0 ? (_jsx("div", { className: "col-span-full text-center py-8 text-gray-500", children: t.noData })) : (kpis.map((kpi) => (_jsx(Card, { children: _jsx(CardContent, { className: "p-4 flex flex-col justify-between", children: _jsxs("div", { children: [_jsx("div", { className: "text-sm text-gray-500", children: kpi.label }), _jsx("div", { className: "text-2xl font-bold", children: kpi.value })] }) }) }, kpi.label)))) })), activeTab === "exports" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.exports }) }), _jsx(CardContent, { children: _jsx("form", { className: "space-y-6", children: [t.feesReport, t.attendanceReport, t.gradeReport, t.promotionReport].map((reportType, idx) => (_jsxs("div", { className: "p-4 border rounded-lg", children: [_jsxs("div", { className: "flex justify-between items-start mb-3", children: [_jsxs("div", { children: [_jsx("div", { className: "font-medium", children: reportType }), _jsx("div", { className: "text-xs text-gray-500", children: "Export CSV" })] }), _jsx(Badge, { variant: "outline", children: t.format })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.from }), _jsx(Input, { type: "date" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.to }), _jsx(Input, { type: "date" })] })] }), _jsx("div", { className: "mt-3 flex gap-2", children: _jsx(Button, { onClick: () => handleExportSubmit({ from_date: "", to_date: "", format: "CSV" }, reportType.toLowerCase().includes("frais") || reportType.toLowerCase().includes("fee") ? "fees" : reportType.toLowerCase().includes("présence") || reportType.toLowerCase().includes("attendance") ? "attendance" : reportType.toLowerCase().includes("notes") || reportType.toLowerCase().includes("grade") ? "grades" : "promotion"), variant: "outline", size: "sm", disabled: loading, children: t.csv }) })] }, idx))) }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.add, " ", t.notificationSettings] }) }), _jsx(CardContent, { children: _jsxs("form", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.mode }), _jsx(SelectPlaceholder, { options: [
                                                        { value: "ordered_fallback", label: t.orderedFallback },
                                                        { value: "broadcast", label: t.broadcast },
                                                    ] })] }), _jsxs("div", { children: [_jsx(Label, { children: t.channels }), _jsxs("div", { className: "flex gap-3", children: [_jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", defaultChecked: true }), " SMS"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox" }), " WhatsApp"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox" }), " Email"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", defaultChecked: true }), " In-App"] })] })] }), _jsx(Button, { variant: "outline", className: "w-full", children: t.add })] }) })] })] })), activeTab === "audit" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.audit }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.action }), _jsx("th", { className: "text-left pb-2", children: t.entity }), _jsx("th", { className: "text-left pb-2", children: t.user }), _jsx("th", { className: "text-left pb-2", children: t.ip }), _jsx("th", { className: "text-left pb-2", children: t.date })] }) }), _jsx("tbody", { children: auditLogs.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 5, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (auditLogs.map((a) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: a.action }), _jsx("td", { className: "py-2", children: a.entity }), _jsxs("td", { className: "py-2", children: ["#", a.user_id] }), _jsx("td", { className: "py-2", children: a.ip || "-" }), _jsx("td", { className: "py-2", children: a.at })] }, a.id)))) })] }) })] }) })), activeTab === "notifications" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.notificationSettings }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600 mb-4", children: tx("common.configure-channels-and-sending-order-for-notifications-per-school") }), _jsxs("form", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.mode }), _jsx(SelectPlaceholder, { options: [
                                                        { value: "ordered_fallback", label: t.orderedFallback },
                                                        { value: "broadcast", label: t.broadcast },
                                                    ] })] }), _jsxs("div", { children: [_jsx(Label, { children: t.channels }), _jsxs("div", { className: "flex gap-3", children: [_jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", defaultChecked: true }), " SMS"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox" }), " WhatsApp"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox" }), " Email"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", defaultChecked: true }), " In-App"] })] })] }), _jsx(Button, { variant: "outline", className: "w-full", children: t.add })] })] })] }) }))] }));
}
function SelectPlaceholder({ options }) {
    return (_jsx("select", { className: "w-full border rounded p-2", defaultValue: options[0]?.value, children: options.map((o) => (_jsx("option", { value: o.value, children: o.label }, o.value))) }));
}
