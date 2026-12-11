import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
export default function NotificationTemplates() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [templates, setTemplates] = useState([]);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    const [filterEvent, setFilterEvent] = useState("");
    const [filterChannel, setFilterChannel] = useState("");
    const form = useForm({
        resolver: zodResolver(z.object({
            event_type: z.string().min(1, "Event type required"),
            channel: z.enum(["whatsapp", "sms", "email", "inapp"]),
            language: z.enum(["FR", "EN"]),
            template_text: z.string().min(1, "Template text required"),
            is_active: z.boolean().default(true),
        })),
        defaultValues: {
            event_type: "",
            channel: "sms",
            language: "FR",
            template_text: "",
            is_active: true,
        },
    });
    useEffect(() => {
        fetchTemplates();
    }, []);
    const fetchTemplates = async () => {
        try {
            const params = new URLSearchParams();
            if (filterEvent)
                params.append("event_type", filterEvent);
            if (filterChannel)
                params.append("channel", filterChannel);
            const res = await api.get(`/notifications/templates?${params.toString()}`);
            setTemplates(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load templates");
        }
    };
    const handleSubmit = async (values) => {
        setLoading(true);
        try {
            await api.post("/notifications/templates", {
                event_type: values.event_type,
                channel: values.channel,
                language: values.language,
                template_text: values.template_text,
                is_active: values.is_active,
            });
            form.reset();
            await fetchTemplates();
        }
        catch (e) {
            setError(e.message || "Failed to create template");
        }
        finally {
            setLoading(false);
        }
    };
    const t = {
        title: tx("common.notification-templates"),
        subtitle: tx("common.create-message-templates-per-event-channel-and-language"),
        eventType: tx("notifications.event-type"),
        channel: tx("common.channel"),
        language: tx("common.language"),
        templateText: tx("notifications.template-text"),
        isActive: tx("common.active"),
        create: tx("common.create"),
        events: {
            absence_recorded: tx("common.absence-recorded"),
            payment_confirmed: tx("common.payment-confirmed"),
            results_published: tx("common.results-published"),
            promotion_decision: tx("common.promotion-decision"),
            timetable_changed: tx("common.timetable-changed"),
            registration_approved: tx("common.registration-approved"),
        },
        channels: {
            whatsapp: "WhatsApp",
            sms: "SMS",
            email: "Email",
            inapp: "In-App",
        },
        noData: tx("common.no-templates"),
        edit: tx("common.edit"),
        delete: tx("common.delete"),
    };
    const eventOptions = [
        { value: "absence_recorded", label: t.events.absence_recorded },
        { value: "payment_confirmed", label: t.events.payment_confirmed },
        { value: "results_published", label: t.events.results_published },
        { value: "promotion_decision", label: t.events.promotion_decision },
        { value: "timetable_changed", label: t.events.timetable_changed },
        { value: "registration_approved", label: t.events.registration_approved },
    ];
    const channelOptions = [
        { value: "whatsapp", label: t.channels.whatsapp },
        { value: "sms", label: t.channels.sms },
        { value: "email", label: t.channels.email },
        { value: "inapp", label: t.channels.inapp },
    ];
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: t.title }), _jsx("p", { className: "text-gray-600", children: t.subtitle })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.create }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: form.handleSubmit(handleSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.eventType }), _jsx(Select, { options: eventOptions, onChange: (o) => form.setValue("event_type", o?.value || ""), placeholder: "Select event", isClearable: false }), form.formState.errors.event_type && (_jsx("p", { className: "text-sm text-red-600", children: form.formState.errors.event_type.message }))] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.channel }), _jsx(Select, { options: channelOptions, onChange: (o) => form.setValue("channel", o?.value || "sms"), placeholder: "Select channel", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.language }), _jsx(Select, { options: [
                                                                { value: "FR", label: "Français" },
                                                                { value: "EN", label: "English" },
                                                            ], onChange: (o) => form.setValue("language", o?.value || "FR"), placeholder: "Select language", isClearable: false })] })] }), _jsxs("div", { children: [_jsx(Label, { children: t.templateText }), _jsx("textarea", { ...form.register("template_text"), className: "w-full border rounded p-2", rows: 4, placeholder: "Hello {studentName}, your {event_type} is ready." }), form.formState.errors.template_text && (_jsx("p", { className: "text-sm text-red-600", children: form.formState.errors.template_text.message }))] }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", ...form.register("is_active"), defaultChecked: true }), _jsx(Label, { htmlFor: "is_active", children: t.isActive })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: form.formState.isSubmitting, children: t.create })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Existing Templates" }) }), _jsxs(CardContent, { className: "overflow-x-auto", children: [_jsxs("div", { className: "flex gap-2 mb-4", children: [_jsx(Select, { options: eventOptions, onChange: (o) => setFilterEvent(o?.value || ""), placeholder: "Filter by event", isClearable: true }), _jsx(Select, { options: channelOptions, onChange: (o) => setFilterChannel(o?.value || ""), placeholder: "Filter by channel", isClearable: true }), _jsx(Button, { onClick: fetchTemplates, variant: "outline", size: "sm", children: "Refresh" })] }), _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: "Event" }), _jsx("th", { className: "text-left pb-2", children: "Channel" }), _jsx("th", { className: "text-left pb-2", children: "Language" }), _jsx("th", { className: "text-left pb-2", children: "Template" }), _jsx("th", { className: "text-left pb-2", children: "Active" }), _jsx("th", { className: "text-left pb-2", children: "Actions" })] }) }), _jsx("tbody", { children: templates.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 6, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (templates.map((tmpl) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: tmpl.event_type }), _jsx("td", { className: "py-2", children: tmpl.channel }), _jsx("td", { className: "py-2", children: tmpl.language }), _jsx("td", { className: "py-2 truncate max-w-[200px]", children: tmpl.template_text }), _jsx("td", { className: "py-2", children: _jsx(Badge, { variant: tmpl.is_active ? "default" : "secondary", children: tmpl.is_active ? "Active" : "Inactive" }) }), _jsxs("td", { className: "py-2", children: [_jsx(Button, { variant: "ghost", size: "sm", children: t.edit }), _jsx(Button, { variant: "destructive", size: "sm", children: t.delete })] })] }, tmpl.id)))) })] })] })] })] })] }));
}
