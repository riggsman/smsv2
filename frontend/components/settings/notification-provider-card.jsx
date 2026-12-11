import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { tx } from "@/lib/i18n/translate";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
const empty = {
    mode: "ordered_fallback",
    channel_order: ["whatsapp", "sms", "email", "inapp"],
    activated_channels: ["sms", "inapp"],
    email_enabled: false,
    sms_enabled: true,
    whatsapp_enabled: false,
    inapp_enabled: true,
    smtp_host: "",
    smtp_port: 587,
    smtp_username: "",
    smtp_password: "",
    smtp_use_tls: true,
    smtp_from_email: "",
    smtp_from_name: "CBS School Management",
    sms_webhook_url: "",
    whatsapp_webhook_url: "",
    sms_webhook_configured: false,
    whatsapp_webhook_configured: false,
};
export function NotificationProviderCard() {
    const [form, setForm] = useState(empty);
    const [smsToken, setSmsToken] = useState("");
    const [whatsappToken, setWhatsappToken] = useState("");
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState(null);
    const [error, setError] = useState(null);
    useEffect(() => {
        api.get("/notifications/settings")
            .then((data) => setForm({ ...empty, ...data }))
            .catch((e) => setError(e instanceof ApiError ? e.message : tx("notifications.unable-to-load-notification-settings")))
            .finally(() => setLoading(false));
    }, []);
    const update = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));
    const toggleChannel = (channel, checked) => setForm((prev) => ({
        ...prev,
        activated_channels: checked
            ? [...new Set([...prev.activated_channels, channel])]
            : prev.activated_channels.filter((item) => item !== channel),
    }));
    const save = async () => {
        setSaving(true);
        setMessage(null);
        setError(null);
        try {
            const payload = {
                mode: form.mode,
                channel_order: form.channel_order,
                activated_channels: form.activated_channels,
                email_enabled: form.activated_channels.includes("email"),
                sms_enabled: form.activated_channels.includes("sms"),
                whatsapp_enabled: form.activated_channels.includes("whatsapp"),
                inapp_enabled: form.activated_channels.includes("inapp"),
                smtp_host: form.smtp_host || null,
                smtp_port: form.smtp_port || 587,
                smtp_username: form.smtp_username || null,
                smtp_use_tls: form.smtp_use_tls,
                smtp_from_email: form.smtp_from_email || null,
                smtp_from_name: form.smtp_from_name || null,
                sms_webhook_url: form.sms_webhook_url || null,
                whatsapp_webhook_url: form.whatsapp_webhook_url || null,
            };
            if (form.smtp_password && form.smtp_password !== "********")
                payload.smtp_password = form.smtp_password;
            if (smsToken)
                payload.sms_webhook_token = smsToken;
            if (whatsappToken)
                payload.whatsapp_webhook_token = whatsappToken;
            const data = await api.post("/notifications/settings", payload);
            setForm({ ...empty, ...data });
            setSmsToken("");
            setWhatsappToken("");
            setMessage(tx("notifications.notification-providers-saved"));
        }
        catch (e) {
            setError(e instanceof ApiError ? e.message : tx("notifications.unable-to-save-notification-settings"));
        }
        finally {
            setSaving(false);
        }
    };
    return (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("notifications.notification-providers") }) }), _jsxs(CardContent, { className: "space-y-4", children: [error && _jsx("p", { className: "text-sm text-red-600", children: error }), message && _jsx("p", { className: "text-sm text-green-700", children: message }), loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : (_jsxs(_Fragment, { children: [_jsx("div", { className: "flex flex-wrap gap-4", children: ["sms", "whatsapp", "email", "inapp"].map((channel) => (_jsxs("label", { className: "flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: form.activated_channels.includes(channel), onChange: (e) => toggleChannel(channel, e.target.checked) }), channel.toUpperCase()] }, channel))) }), _jsxs("div", { className: "grid gap-4 md:grid-cols-2", children: [_jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.smtp-host-2") }), _jsx(Input, { value: form.smtp_host || "", onChange: (e) => update("smtp_host", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.smtp-port-2") }), _jsx(Input, { type: "number", value: form.smtp_port ?? 587, onChange: (e) => update("smtp_port", Number(e.target.value)) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.smtp-username-2") }), _jsx(Input, { value: form.smtp_username || "", onChange: (e) => update("smtp_username", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.smtp-password-2") }), _jsx(Input, { type: "password", value: form.smtp_password || "", onChange: (e) => update("smtp_password", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.from-email") }), _jsx(Input, { value: form.smtp_from_email || "", onChange: (e) => update("smtp_from_email", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.from-name") }), _jsx(Input, { value: form.smtp_from_name || "", onChange: (e) => update("smtp_from_name", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.sms-webhook-url") }), _jsx(Input, { value: form.sms_webhook_url || "", onChange: (e) => update("sms_webhook_url", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.sms-webhook-token") }), _jsx(Input, { type: "password", value: smsToken, onChange: (e) => setSmsToken(e.target.value), placeholder: form.sms_webhook_configured ? "Configured" : "" })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.whatsapp-webhook-url") }), _jsx(Input, { value: form.whatsapp_webhook_url || "", onChange: (e) => update("whatsapp_webhook_url", e.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { children: tx("notifications.whatsapp-webhook-token") }), _jsx(Input, { type: "password", value: whatsappToken, onChange: (e) => setWhatsappToken(e.target.value), placeholder: form.whatsapp_webhook_configured ? "Configured" : "" })] })] }), _jsx(Button, { onClick: save, disabled: saving, children: saving ? tx("common.saving") : tx("common.save") })] }))] })] }));
}
