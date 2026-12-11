import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
export default function NotificationSettings() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [settings, setSettings] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    // Form state
    const [mode, setMode] = useState("ordered_fallback");
    const [activatedChannels, setActivatedChannels] = useState(["sms", "inapp"]);
    const [whatsappEnabled, setWhatsappEnabled] = useState(false);
    const [smsEnabled, setSmsEnabled] = useState(true);
    const [emailEnabled, setEmailEnabled] = useState(false);
    const [inappEnabled, setInappEnabled] = useState(true);
    const [quietHoursStart, setQuietHoursStart] = useState("");
    const [quietHoursEnd, setQuietHoursEnd] = useState("");
    const [smtpHost, setSmtpHost] = useState("");
    const [smtpPort, setSmtpPort] = useState("587");
    const [smtpUsername, setSmtpUsername] = useState("");
    const [smtpPassword, setSmtpPassword] = useState("");
    const [smtpUseTls, setSmtpUseTls] = useState(true);
    const [smtpFromEmail, setSmtpFromEmail] = useState("");
    const [smtpFromName, setSmtpFromName] = useState("CBS School Management");
    useEffect(() => {
        fetchSettings();
    }, []);
    const fetchSettings = async () => {
        try {
            const res = await api.get("/notifications/settings");
            setSettings(res);
            setMode(res.mode);
            setActivatedChannels(res.activated_channels || []);
            setWhatsappEnabled(res.whatsapp_enabled);
            setSmsEnabled(res.sms_enabled);
            setEmailEnabled(res.email_enabled);
            setInappEnabled(res.inapp_enabled);
            setQuietHoursStart(res.quiet_hours_start || "");
            setQuietHoursEnd(res.quiet_hours_end || "");
            setSmtpHost(res.smtp_host || "");
            setSmtpPort(String(res.smtp_port || 587));
            setSmtpUsername(res.smtp_username || "");
            setSmtpPassword(res.smtp_password || "");
            setSmtpUseTls(res.smtp_use_tls ?? true);
            setSmtpFromEmail(res.smtp_from_email || "");
            setSmtpFromName(res.smtp_from_name || "CBS School Management");
        }
        catch (e) {
            setError(e.message || "Failed to load notification settings");
        }
    };
    const handleSubmit = async () => {
        setLoading(true);
        try {
            const channelOrder = ["whatsapp", "sms", "email", "inapp"].filter((c) => (c === "whatsapp" && whatsappEnabled) ||
                (c === "sms" && smsEnabled) ||
                (c === "email" && emailEnabled) ||
                (c === "inapp" && inappEnabled));
            await api.post("/notifications/settings", {
                mode,
                channel_order: channelOrder,
                activated_channels: activatedChannels,
                whatsapp_enabled: whatsappEnabled,
                sms_enabled: smsEnabled,
                email_enabled: emailEnabled,
                inapp_enabled: inappEnabled,
                quiet_hours_start: quietHoursStart || undefined,
                quiet_hours_end: quietHoursEnd || undefined,
                smtp_host: smtpHost || undefined,
                smtp_port: parseInt(smtpPort) || 587,
                smtp_username: smtpUsername || undefined,
                smtp_password: smtpPassword || undefined,
                smtp_use_tls: smtpUseTls,
                smtp_from_email: smtpFromEmail || undefined,
                smtp_from_name: smtpFromName || "CBS School Management",
            });
            await fetchSettings();
            setError(null);
        }
        catch (e) {
            setError(e.message || "Failed to save notification settings");
        }
        finally {
            setLoading(false);
        }
    };
    const t = {
        title: tx("common.notification-settings"),
        subtitle: tx("common.configure-channels-and-sending-order-for-notifications-per-school"),
        mode: tx("common.mode"),
        orderedFallback: tx("common.ordered-fallback"),
        broadcast: tx("common.broadcast"),
        channels: tx("notifications.activated-channels"),
        save: tx("common.save"),
        whatsapp: "WhatsApp",
        sms: "SMS",
        email: "Email",
        inapp: "In-App",
        quietHours: tx("notifications.quiet-hours"),
        from: tx("common.from"),
        to: tx("common.to"),
        noData: tx("common.no-data"),
        actions: tx("common.actions"),
        edit: tx("common.edit"),
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: t.title }), _jsx("p", { className: "text-gray-600", children: t.subtitle })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.title }) }), _jsxs(CardContent, { className: "space-y-6", children: [_jsxs("div", { children: [_jsx(Label, { children: t.mode }), _jsx(Select, { options: [
                                            { value: "ordered_fallback", label: t.orderedFallback },
                                            { value: "broadcast", label: t.broadcast },
                                        ], value: mode, onChange: (o) => setMode((o?.value || "ordered_fallback")), placeholder: t.mode, isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.channels }), _jsxs("div", { className: "flex gap-4 items-center", children: [_jsxs("label", { className: "flex items-center gap-2 cursor-pointer", children: [_jsx("input", { type: "checkbox", checked: whatsappEnabled, onChange: (e) => setWhatsappEnabled(e.target.checked) }), "WhatsApp"] }), _jsxs("label", { className: "flex items-center gap-2 cursor-pointer", children: [_jsx("input", { type: "checkbox", checked: smsEnabled, onChange: (e) => setSmsEnabled(e.target.checked) }), "SMS"] }), _jsxs("label", { className: "flex items-center gap-2 cursor-pointer", children: [_jsx("input", { type: "checkbox", checked: emailEnabled, onChange: (e) => setEmailEnabled(e.target.checked) }), "Email"] }), _jsxs("label", { className: "flex items-center gap-2 cursor-pointer", children: [_jsx("input", { type: "checkbox", checked: inappEnabled, onChange: (e) => setInappEnabled(e.target.checked) }), "In-App"] })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsxs(Label, { children: [t.quietHours, " ", t.from] }), _jsx(Input, { type: "time", value: quietHoursStart, onChange: (e) => setQuietHoursStart(e.target.value) })] }), _jsxs("div", { children: [_jsxs(Label, { children: [t.quietHours, " ", t.to] }), _jsx(Input, { type: "time", value: quietHoursEnd, onChange: (e) => setQuietHoursEnd(e.target.value) })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: "SMTP Host" }), _jsx(Input, { type: "text", value: smtpHost, placeholder: "smtp.example.com", onChange: (e) => setSmtpHost(e.target.value) })] }), _jsxs("div", { children: [_jsx(Label, { children: "SMTP Port" }), _jsx(Input, { type: "number", value: smtpPort, onChange: (e) => setSmtpPort(e.target.value) })] }), _jsxs("div", { children: [_jsx(Label, { children: "SMTP Username" }), _jsx(Input, { type: "text", value: smtpUsername, placeholder: "user@example.com", onChange: (e) => setSmtpUsername(e.target.value) })] }), _jsxs("div", { children: [_jsx(Label, { children: "SMTP Password" }), _jsx(Input, { type: "password", value: smtpPassword, placeholder: settings?.smtp_password_configured ? "Configured; leave blank to keep" : "••••••••", onChange: (e) => setSmtpPassword(e.target.value) })] }), _jsxs("div", { children: [_jsx(Label, { children: "SMTP From Email" }), _jsx(Input, { type: "email", value: smtpFromEmail, placeholder: "noreply@school.cm", onChange: (e) => setSmtpFromEmail(e.target.value) })] }), _jsxs("div", { children: [_jsx(Label, { children: "SMTP From Name" }), _jsx(Input, { type: "text", value: smtpFromName, placeholder: "CBS School Management", onChange: (e) => setSmtpFromName(e.target.value) })] })] }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", checked: smtpUseTls, onChange: (e) => setSmtpUseTls(e.target.checked) }), _jsx(Label, { className: "text-sm", children: "Use TLS" })] }), _jsx(Button, { type: "button", onClick: handleSubmit, className: "w-full", disabled: loading, children: loading ? (tx("common.saving")) : t.save })] })] }), settings && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Current Settings" }) }), _jsx(CardContent, { children: _jsxs("div", { className: "grid grid-cols-2 gap-4 text-sm", children: [_jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "Mode" }), _jsx("div", { className: "font-medium", children: settings.mode })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "Activated Channels" }), _jsx("div", { className: "font-medium", children: settings.activated_channels?.join(", ") || "sms, inapp" })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "WhatsApp" }), _jsx("div", { className: "font-medium", children: settings.whatsapp_enabled ? "Enabled" : "Disabled" })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "SMS" }), _jsx("div", { className: "font-medium", children: settings.sms_enabled ? "Enabled" : "Disabled" })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "Email" }), _jsx("div", { className: "font-medium", children: settings.email_enabled ? "Enabled" : "Disabled" })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "SMTP Host" }), _jsx("div", { className: "font-medium text-sm", children: settings.smtp_host || "Not configured" })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "SMTP Port" }), _jsx("div", { className: "font-medium text-sm", children: settings.smtp_port || 587 })] }), _jsxs("div", { children: [_jsx("div", { className: "text-gray-500 text-xs uppercase", children: "SMTP Status" }), _jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsx(Badge, { variant: settings.smtp_status === "configured"
                                                        ? "default"
                                                        : settings.smtp_status === "incomplete"
                                                            ? "destructive"
                                                            : "secondary", children: settings.smtp_status }), _jsx(Badge, { variant: settings.smtp_configured ? "default" : "secondary", children: settings.smtp_configured ? "Host configured" : "Host missing" }), _jsx(Badge, { variant: settings.smtp_password_configured ? "default" : "secondary", children: settings.smtp_password_configured ? "Password configured" : "Password missing" })] })] })] }) })] }))] }));
}
