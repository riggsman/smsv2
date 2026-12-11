import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
export default function NotificationSend() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [recipients, setRecipients] = useState([
        { type: "parent", phone: "", email: "" },
    ]);
    const [sendResult, setSendResult] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    const form = useForm({
        resolver: zodResolver(z.object({
            event_type: z.string().min(1, "Event type required"),
            mode: z.enum(["ordered_fallback", "broadcast"]),
            priority: z.enum(["low", "normal", "high"]),
            variables: z.string().optional(),
        })),
        defaultValues: {
            event_type: "",
            mode: "ordered_fallback",
            priority: "normal",
            variables: "",
        },
    });
    useEffect(() => {
        // Nothing to fetch on load
    }, []);
    const addRecipient = () => {
        setRecipients([...recipients, { type: "parent", phone: "", email: "" }]);
    };
    const removeRecipient = (index) => {
        setRecipients(recipients.filter((_, i) => i !== index));
    };
    const handleSubmit = async (values) => {
        setLoading(true);
        try {
            const variables = values.variables ? JSON.parse(values.variables) : undefined;
            const response = await api.post("/notifications/send", {
                event_type: values.event_type,
                recipients: recipients.map((r) => ({
                    type: r.type,
                    id: r.id,
                    phone: r.phone,
                    email: r.email,
                })),
                variables,
                mode: values.mode,
                priority: values.priority,
            });
            setSendResult(response);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to send notification");
        }
        finally {
            setLoading(false);
        }
    };
    const t = {
        title: tx("common.send-notification"),
        subtitle: tx("common.send-a-notification-via-the-multi-channel-engine"),
        eventType: tx("notifications.event-type"),
        mode: tx("common.mode"),
        orderedFallback: tx("common.ordered-fallback"),
        broadcast: tx("common.broadcast"),
        priority: tx("common.priority"),
        variables: tx("notifications.variables-json"),
        recipients: tx("common.recipients"),
        addRecipient: tx("notifications.add-recipient"),
        type: tx("common.type"),
        phone: tx("common.phone"),
        email: tx("common.email"),
        send: tx("common.send"),
        noData: tx("common.no-data"),
    };
    const eventOptions = [
        { value: "absence_recorded", label: "Absence Recorded" },
        { value: "payment_confirmed", label: "Payment Confirmed" },
        { value: "results_published", label: "Results Published" },
        { value: "promotion_decision", label: "Promotion Decision" },
        { value: "timetable_changed", label: "Timetable Changed" },
        { value: "registration_approved", label: "Registration Approved" },
    ];
    const recipientTypeOptions = [
        { value: "parent", label: "Parent" },
        { value: "student", label: "Student" },
        { value: "teacher", label: "Teacher" },
        { value: "bursar", label: "Bursar" },
        { value: "principal", label: "Principal" },
    ];
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: t.title }), _jsx("p", { className: "text-gray-600", children: t.subtitle })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.title }) }), _jsx(CardContent, { className: "space-y-6", children: _jsxs("form", { onSubmit: form.handleSubmit(handleSubmit), className: "space-y-6", children: [_jsxs("div", { children: [_jsx(Label, { children: t.eventType }), _jsx(Select, { options: eventOptions, onChange: (o) => form.setValue("event_type", o?.value || ""), placeholder: "Select event", isClearable: false }), form.formState.errors.event_type && (_jsx("p", { className: "text-sm text-red-600", children: form.formState.errors.event_type.message }))] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.mode }), _jsx(Select, { options: [
                                                        { value: "ordered_fallback", label: t.orderedFallback },
                                                        { value: "broadcast", label: t.broadcast },
                                                    ], onChange: (o) => form.setValue("mode", (o?.value || "ordered_fallback")), placeholder: "Select mode", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.priority }), _jsx(Select, { options: [
                                                        { value: "low", label: "Low" },
                                                        { value: "normal", label: "Normal" },
                                                        { value: "high", label: "High" },
                                                    ], onChange: (o) => form.setValue("priority", o?.value || "normal"), placeholder: "Select priority", isClearable: false })] })] }), _jsxs("div", { children: [_jsx(Label, { children: t.variables }), _jsx("textarea", { ...form.register("variables"), className: "w-full border rounded p-2 font-mono text-sm", rows: 3, placeholder: 'studentName, amount, receiptNumber (JSON)' }), _jsx("p", { className: "text-xs text-gray-500 mt-1", children: "Optional JSON variables for template rendering: studentName, amount, receiptNumber, etc." })] }), _jsxs("div", { children: [_jsx(Label, { children: t.recipients }), _jsxs("div", { className: "space-y-3", children: [recipients.map((r, i) => (_jsxs("div", { className: "flex gap-3 p-3 border rounded", children: [_jsxs("div", { className: "flex-1", children: [_jsxs(Label, { className: "text-sm", children: ["Recipient ", i + 1] }), _jsx(Select, { options: recipientTypeOptions, onChange: (o) => setRecipients(recipients.map((r, idx) => idx === i ? { ...r, type: o?.value || "parent" } : r)), value: r.type, placeholder: "Select type", isClearable: false })] }), _jsxs("div", { className: "flex-1", children: [_jsx(Label, { className: "text-sm", children: "Phone" }), _jsx(Input, { type: "tel", value: r.phone || "", onChange: (e) => setRecipients(recipients.map((r, idx) => idx === i ? { ...r, phone: e.target.value } : r)), placeholder: "237670123456" })] }), _jsxs("div", { className: "flex-1", children: [_jsx(Label, { className: "text-sm", children: "Email" }), _jsx(Input, { type: "email", value: r.email || "", onChange: (e) => setRecipients(recipients.map((r, idx) => idx === i ? { ...r, email: e.target.value } : r)), placeholder: "parent@example.com" })] }), _jsx("button", { type: "button", onClick: () => removeRecipient(i), className: "mt-8 text-red-600 hover:text-red-800", children: "Remove" })] }, i))), _jsx(Button, { type: "button", onClick: addRecipient, variant: "outline", size: "sm", children: t.addRecipient })] })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: loading, children: loading ? (tx("common.sending")) : t.send })] }) })] }), sendResult && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Send Result" }) }), _jsxs(CardContent, { children: [_jsxs("div", { className: "grid grid-cols-4 gap-4", children: [_jsxs("div", { className: "p-3 bg-blue-50 rounded-lg", children: [_jsx("div", { className: "text-blue-600 font-bold", children: sendResult.total_recipients }), _jsx("div", { className: "text-xs text-blue-700", children: "Recipients" })] }), _jsxs("div", { className: "p-3 bg-green-50 rounded-lg", children: [_jsx("div", { className: "text-green-600 font-bold", children: sendResult.sent_count }), _jsx("div", { className: "text-xs text-green-700", children: "Sent" })] }), _jsxs("div", { className: "p-3 bg-red-50 rounded-lg", children: [_jsx("div", { className: "text-red-600 font-bold", children: sendResult.failed_count }), _jsx("div", { className: "text-xs text-red-700", children: "Failed" })] }), _jsxs("div", { className: "p-3 bg-gray-50 rounded-lg", children: [_jsx(Badge, { variant: sendResult.status === "sent"
                                                    ? "default"
                                                    : sendResult.status === "failed"
                                                        ? "destructive"
                                                        : "secondary", children: sendResult.status }), _jsx("div", { className: "text-xs text-gray-700 mt-1", children: sendResult.mode_used })] })] }), _jsxs("table", { className: "w-full text-sm mt-4", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Recipient" }), _jsx("th", { className: "text-left pb-2", children: "Channel" }), _jsx("th", { className: "text-left pb-2", children: "Status" })] }) }), _jsx("tbody", { children: sendResult.results.map((r, i) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: r.recipient }), _jsx("td", { className: "py-2", children: r.channel }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: r.status === "sent" ? "default" : "destructive", children: r.status }) })] }, i))) })] })] })] }))] }));
}
