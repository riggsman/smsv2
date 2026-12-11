import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { absenceJustifySchema, } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
export default function ParentPortal() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("children");
    // State
    const [children, setChildren] = useState([]);
    const [selectedChild, setSelectedChild] = useState(null);
    const [childDashboard, setChildDashboard] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    // Forms
    const justifyForm = useForm({
        resolver: zodResolver(absenceJustifySchema),
        defaultValues: { student_attendance_id: 0, reason: "", note_url: "" },
    });
    useEffect(() => {
        fetchChildren();
    }, []);
    const fetchChildren = async () => {
        try {
            const res = await api.get("/parent/children");
            setChildren(res || []);
            if (res && res.length > 0) {
                setSelectedChild(res[0]);
                fetchChildDashboard(res[0].id);
            }
        }
        catch (e) {
            setError(e.message || "Failed to load children");
        }
    };
    const fetchChildDashboard = async (childId) => {
        try {
            const res = await api.get(`/parent/children/${childId}/dashboard`);
            setChildDashboard(res);
        }
        catch (e) {
            setError(e.message || "Failed to load child dashboard");
        }
    };
    const handleJustifySubmit = async (values) => {
        try {
            await api.post("/parent/absence/justify", values);
            justifyForm.reset();
            if (childDashboard)
                await fetchChildDashboard(childDashboard.student_id);
        }
        catch (e) {
            setError(e.message || "Failed to justify absence");
        }
    };
    const t = {
        children: tx("common.my-children"),
        dashboard: tx("common.child-dashboard"),
        justify: tx("common.justify-absence"),
        messages: tx("navigation.messages"),
        receipts: tx("common.receipts"),
        switch: tx("common.switch-child"),
        view: tx("common.view"),
        justifyBtn: tx("common.justify"),
        pay: tx("common.pay"),
        download: tx("common.download"),
        message: tx("common.send-message"),
        name: tx("common.name"),
        relationship: tx("common.relationship"),
        verified: tx("common.verified"),
        student: tx("common.student"),
        class: tx("common.class"),
        attendance: tx("navigation.attendance"),
        fees: tx("common.fees"),
        promotion: tx("navigation.promotion"),
        reason: tx("common.reason"),
        note: tx("common.note-attachment"),
        noData: tx("common.no-data"),
        actions: tx("common.actions"),
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.parent-portal") }), _jsx("p", { className: "text-gray-600", children: tx("common.manage-all-your-children-grades-fees-attendance-report-cards-justifications") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsx("div", { className: "flex gap-2", children: ["children", "justify", "messages", "receipts"].map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "children" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.children }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.name }), _jsx("th", { className: "text-left pb-2", children: t.relationship }), _jsx("th", { className: "text-left pb-2", children: t.verified }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: children.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 4, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (children.map((c) => (_jsxs("tr", { className: "border-b cursor-pointer hover:bg-gray-50", onClick: () => {
                                                    setSelectedChild(c);
                                                    fetchChildDashboard(c.id);
                                                }, children: [_jsx("td", { className: "py-2", children: c.name }), _jsx("td", { className: "py-2", children: c.relationship }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: c.verified ? "default" : "secondary", children: c.verified ? t.verified : "Pending" }) }), _jsx("td", { className: "py-2", children: _jsx(Button, { variant: "ghost", size: "sm", onClick: (e) => {
                                                                e.stopPropagation();
                                                                setSelectedChild(c);
                                                                fetchChildDashboard(c.id);
                                                            }, children: t.view }) })] }, c.id)))) })] }) })] }), selectedChild && childDashboard && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [selectedChild.name, " - ", t.dashboard] }) }), _jsxs(CardContent, { className: "grid grid-cols-2 md:grid-cols-4 gap-4", children: [_jsxs("div", { className: "p-3 bg-blue-50 rounded-lg", children: [_jsx("div", { className: "text-blue-600 font-sm font-bold", children: childDashboard.class_display }), _jsx("div", { className: "text-xs text-blue-700", children: t.class })] }), _jsxs("div", { className: "p-3 bg-green-50 rounded-lg", children: [_jsxs("div", { className: "text-green-600 font-sm font-bold", children: [childDashboard.attendance_percent.toFixed(1), "%"] }), _jsx("div", { className: "text-xs text-green-700", children: t.attendance })] }), _jsxs("div", { className: "p-3 bg-yellow-50 rounded-lg", children: [_jsxs("div", { className: "text-yellow-600 font-sm font-bold", children: [childDashboard.fees_balance, " XAF"] }), _jsx("div", { className: "text-xs text-yellow-700", children: t.fees })] }), _jsxs("div", { className: "p-3 bg-purple-50 rounded-lg", children: [_jsx("div", { className: "text-purple-600 font-sm font-bold", children: childDashboard.promotion_decision || "-" }), _jsx("div", { className: "text-xs text-purple-700", children: t.promotion })] })] }), _jsxs("div", { className: "p-4 border-t flex gap-3", children: [_jsx(Button, { onClick: () => {
                                            setActiveTab("justify");
                                            justifyForm.setValue("student_attendance_id", 0);
                                        }, children: t.justifyBtn }), _jsx(Button, { variant: "outline", children: t.pay }), _jsx(Button, { variant: "outline", children: t.download })] })] }))] })), activeTab === "justify" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.justify }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600 mb-4", children: tx("common.upload-a-medical-note-for-an-absence-form-master-approves") }), _jsxs("form", { onSubmit: justifyForm.handleSubmit(handleJustifySubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.student }), _jsx(SelectPlaceholder, {})] }), _jsxs("div", { children: [_jsx(Label, { children: t.reason }), _jsx(Input, { ...justifyForm.register("reason"), placeholder: "Maladie, rendez-vous m\u00E9dical, etc." }), justifyForm.formState.errors.reason && (_jsx("p", { className: "text-sm text-red-600", children: justifyForm.formState.errors.reason.message }))] }), _jsxs("div", { children: [_jsx(Label, { children: t.note }), _jsx(Input, { type: "file", ...justifyForm.register("note_url") })] }), _jsx(Button, { type: "submit", className: "w-full", children: t.justifyBtn })] })] })] }) })), activeTab === "messages" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.messages }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600", children: tx("common.send-a-message-to-the-teacher-if-enabled-by-admin") }), _jsxs("form", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: "Enseignant / Teacher" }), _jsx(Input, { placeholder: "Nom de l'enseignant" })] }), _jsxs("div", { children: [_jsx(Label, { children: "Sujet / Subject" }), _jsx(Input, { placeholder: "Sujet du message" })] }), _jsxs("div", { children: [_jsx(Label, { children: "Message" }), _jsx("textarea", { className: "w-full border rounded p-2", rows: 4, placeholder: "Votre message..." })] }), _jsx(Button, { variant: "outline", className: "w-full", children: t.message })] })] })] }) })), activeTab === "receipts" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.receipts }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600", children: tx("common.download-payment-receipts-and-report-cards-for-your-children") }), _jsxs("div", { className: "space-y-3", children: [_jsxs("div", { className: "flex items-center justify-between p-3 border rounded", children: [_jsxs("div", { children: [_jsx("div", { className: "font-medium", children: "Re\u00E7u REC-2026-00482" }), _jsx("div", { className: "text-sm text-gray-500", children: "Paiement de 50,000 XAF - MoMo" })] }), _jsx(Button, { variant: "outline", size: "sm", children: t.download })] }), _jsxs("div", { className: "flex items-center justify-between p-3 border rounded", children: [_jsxs("div", { children: [_jsx("div", { className: "font-medium", children: "Bulletin Trimestre 1" }), _jsx("div", { className: "text-sm text-gray-500", children: "Jean Mbarga - Form 1B" })] }), _jsx(Button, { variant: "outline", size: "sm", children: t.download })] })] })] })] }) }))] }));
}
function SelectPlaceholder() {
    return (_jsxs("select", { className: "w-full border rounded p-2", defaultValue: "", children: [_jsx("option", { value: "", children: "S\u00E9lectionnez l'absence / Select absence" }), _jsx("option", { value: "1", children: "Absence Maths - 12/11/2026" }), _jsx("option", { value: "2", children: "Absence Fran\u00E7ais - 11/11/2026" })] }));
}
