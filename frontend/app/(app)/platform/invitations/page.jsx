import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useCallback, useEffect, useState } from "react";
import { Check, Copy, Inbox, Loader2, MailPlus, RefreshCw, Send, UserPlus, XCircle, } from "lucide-react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { confirmDialog } from "@/lib/dialog";
const INSTITUTION_TYPES = [
    { value: "PRIMARY", label: "Primary" },
    { value: "SECONDARY", label: "Secondary" },
    { value: "TECHNICAL_VOCATIONAL", label: "Technical / Vocational" },
    { value: "HIGHER_EDUCATION", label: "Higher education" },
];
function statusVariant(status) {
    if (status === "ACCEPTED" || status === "ACTIVE")
        return "default";
    if (status === "REVOKED" || status === "REJECTED" || status === "EXPIRED") {
        return "destructive";
    }
    if (status === "INVITED")
        return "secondary";
    return "outline";
}
function deliveryLabel(delivery) {
    if (!delivery || delivery.length === 0)
        return "Not sent";
    const sent = delivery.filter((item) => item.status === "sent");
    if (sent.length > 0) {
        return `Sent via ${sent.map((item) => item.channel).join(", ")}`;
    }
    const skipped = delivery.find((item) => item.status === "skipped");
    if (skipped)
        return `${skipped.channel} skipped`;
    return "Delivery failed";
}
function formatDate(value) {
    if (!value)
        return "-";
    const date = new Date(value);
    if (Number.isNaN(date.getTime()))
        return "-";
    return date.toLocaleString();
}
export default function PlatformInvitationsPage() {
    const { user } = useAuthStore();
    const language = user?.language === "EN" ? "EN" : "FR";
    const [invitations, setInvitations] = useState([]);
    const [requests, setRequests] = useState([]);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(null);
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const [copiedId, setCopiedId] = useState(null);
    const [form, setForm] = useState({
        schoolName: "",
        adminName: "",
        email: "",
        whatsapp: "",
        institutionTypeCode: "SECONDARY",
        section: "FR",
        city: "",
    });
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [invitationData, requestData] = await Promise.all([
                api.get("/platform/invitations?limit=100"),
                api.get("/platform/invitations/requests?limit=100"),
            ]);
            setInvitations(invitationData.items || []);
            setRequests(requestData.items || []);
        }
        catch (e) {
            setError(e.message || "Failed to load invitations");
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => {
        load();
    }, [load]);
    const createInvitation = async (event) => {
        event.preventDefault();
        setBusy("create");
        setError(null);
        setNotice(null);
        try {
            const created = await api.post("/platform/invitations", {
                school_name: form.schoolName,
                admin_name: form.adminName,
                email: form.email,
                whatsapp: form.whatsapp,
                institution_type_code: form.institutionTypeCode,
                section: form.section,
                city: form.city || undefined,
            });
            setForm({
                schoolName: "",
                adminName: "",
                email: "",
                whatsapp: "",
                institutionTypeCode: "SECONDARY",
                section: "FR",
                city: "",
            });
            setNotice(`${created.school_name}: ${deliveryLabel(created.delivery)}. You can copy the invitation link below.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Failed to create invitation");
        }
        finally {
            setBusy(null);
        }
    };
    const resend = async (invitation) => {
        setBusy(`resend-${invitation.id}`);
        setError(null);
        setNotice(null);
        try {
            const updated = await api.post(`/platform/invitations/${invitation.id}/resend`);
            setNotice(`${updated.school_name}: ${deliveryLabel(updated.delivery)}.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Failed to resend invitation");
        }
        finally {
            setBusy(null);
        }
    };
    const revoke = async (invitation) => {
        if (!(await confirmDialog({
            title: language === "FR" ? "Révoquer l'invitation ?" : "Revoke the invitation?",
            message: language === "FR"
                ? `Révoquer l'invitation pour ${invitation.school_name} ? Le lien envoyé ne fonctionnera plus.`
                : `Revoke the invitation for ${invitation.school_name}? The link that was sent will stop working.`,
            tone: "danger",
            confirmLabel: language === "FR" ? "Révoquer" : "Revoke",
            cancelLabel: language === "FR" ? "Annuler" : "Cancel",
        }))) {
            return;
        }
        setBusy(`revoke-${invitation.id}`);
        setError(null);
        setNotice(null);
        try {
            await api.post(`/platform/invitations/${invitation.id}/revoke`);
            setNotice(`Invitation revoked for ${invitation.school_name}.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Failed to revoke invitation");
        }
        finally {
            setBusy(null);
        }
    };
    const inviteRequest = async (request) => {
        setBusy(`request-${request.id}`);
        setError(null);
        setNotice(null);
        try {
            const created = await api.post(`/platform/invitations/requests/${request.id}/invite`);
            setNotice(`${created.school_name}: ${deliveryLabel(created.delivery)}.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Failed to send invitation");
        }
        finally {
            setBusy(null);
        }
    };
    const rejectRequest = async (request) => {
        if (!(await confirmDialog({
            title: language === "FR" ? "Rejeter la demande ?" : "Reject the request?",
            message: language === "FR"
                ? `Rejeter la demande de ${request.school_name} ?`
                : `Reject the request from ${request.school_name}?`,
            tone: "danger",
            confirmLabel: language === "FR" ? "Rejeter" : "Reject",
            cancelLabel: language === "FR" ? "Annuler" : "Cancel",
        }))) {
            return;
        }
        setBusy(`reject-${request.id}`);
        setError(null);
        setNotice(null);
        try {
            await api.post(`/platform/invitations/requests/${request.id}/reject`, {
                reason: "Rejected by platform administrator",
            });
            setNotice(`Request rejected for ${request.school_name}.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Failed to reject request");
        }
        finally {
            setBusy(null);
        }
    };
    const copyLink = async (invitation) => {
        try {
            await navigator.clipboard.writeText(invitation.invitation_url);
            setCopiedId(invitation.id);
            window.setTimeout(() => setCopiedId(null), 2000);
        }
        catch {
            setError("Could not copy the invitation link");
        }
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex flex-wrap items-start justify-between gap-3", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: tx("common.invitations") }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: tx("platform.invite-schools-and-manage-public-registration-requests") })] }), _jsxs(Button, { variant: "outline", onClick: load, disabled: loading, children: [_jsx(RefreshCw, { className: `mr-2 h-4 w-4 ${loading ? "animate-spin" : ""}` }), tx("common.refresh")] })] }), error && (_jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) })), notice && (_jsx(Alert, { children: _jsx(AlertDescription, { children: notice }) })), _jsxs("div", { className: "grid gap-6 xl:grid-cols-[380px_1fr]", children: [_jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsxs(CardTitle, { className: "flex items-center gap-2 text-base", children: [_jsx(MailPlus, { className: "h-4 w-4" }), tx("common.new-invitation")] }), _jsx(CardDescription, { children: tx("platform.a-secure-link-will-be-sent-to-the-school-administrator") })] }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: createInvitation, className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteSchool", children: tx("auth.school-name") }), _jsx(Input, { id: "inviteSchool", required: true, value: form.schoolName, onChange: (event) => setForm({ ...form, schoolName: event.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteAdmin", children: tx("common.administrator") }), _jsx(Input, { id: "inviteAdmin", required: true, value: form.adminName, onChange: (event) => setForm({ ...form, adminName: event.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteEmail", children: "Email" }), _jsx(Input, { id: "inviteEmail", type: "email", required: true, value: form.email, onChange: (event) => setForm({ ...form, email: event.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteWhatsapp", children: "WhatsApp" }), _jsx(Input, { id: "inviteWhatsapp", required: true, placeholder: "+237...", value: form.whatsapp, onChange: (event) => setForm({ ...form, whatsapp: event.target.value }) })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteType", children: tx("common.type") }), _jsx("select", { id: "inviteType", className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm", value: form.institutionTypeCode, onChange: (event) => setForm({ ...form, institutionTypeCode: event.target.value }), children: INSTITUTION_TYPES.map((type) => (_jsx("option", { value: type.value, children: type.label }, type.value))) })] }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteSection", children: tx("common.section") }), _jsxs("select", { id: "inviteSection", className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm", value: form.section, onChange: (event) => setForm({ ...form, section: event.target.value }), children: [_jsx("option", { value: "FR", children: "FR" }), _jsx("option", { value: "EN", children: "EN" }), _jsx("option", { value: "BILINGUAL", children: "BILINGUAL" })] })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteCity", children: tx("common.city") }), _jsx(Input, { id: "inviteCity", value: form.city, onChange: (event) => setForm({ ...form, city: event.target.value }) })] })] }), _jsxs(Button, { type: "submit", className: "w-full", disabled: busy === "create", children: [busy === "create" ? (_jsx(Loader2, { className: "mr-2 h-4 w-4 animate-spin" })) : (_jsx(Send, { className: "mr-2 h-4 w-4" })), tx("common.send-invitation")] })] }) })] }), _jsxs("div", { className: "space-y-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { className: "flex items-center justify-between text-base", children: [_jsx("span", { children: tx("platform.sent-invitations") }), _jsx(Badge, { variant: "secondary", children: invitations.length })] }) }), _jsx(CardContent, { children: loading && invitations.length === 0 ? (_jsxs("div", { className: "flex items-center gap-2 py-6 text-sm text-gray-500", children: [_jsx(Loader2, { className: "h-4 w-4 animate-spin" }), tx("common.loading")] })) : invitations.length === 0 ? (_jsx("p", { className: "py-6 text-sm text-gray-500", children: tx("common.no-invitations-yet") })) : (_jsx("div", { className: "divide-y", children: invitations.map((invitation) => (_jsxs("div", { className: "flex flex-col gap-3 py-4 first:pt-0 last:pb-0", children: [_jsxs("div", { className: "flex flex-wrap items-start justify-between gap-2", children: [_jsxs("div", { children: [_jsx("p", { className: "font-medium text-gray-900", children: invitation.school_name }), _jsxs("p", { className: "text-xs text-gray-500", children: [invitation.admin_name, " \u00B7 ", invitation.email, invitation.whatsapp
                                                                                ? ` · ${invitation.whatsapp}`
                                                                                : ""] }), _jsxs("p", { className: "mt-1 text-xs text-gray-400", children: [invitation.institution_type_code, " \u00B7", " ", invitation.section, " \u00B7 ", invitation.city || "-"] })] }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsx(Badge, { variant: statusVariant(invitation.status), children: invitation.status }), _jsx("span", { className: "text-xs text-gray-400", children: formatDate(invitation.expires_at) })] })] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2 text-xs text-gray-500", children: [_jsx("span", { children: deliveryLabel(invitation.delivery) }), invitation.delivery
                                                                .filter((item) => item.error)
                                                                .slice(0, 1)
                                                                .map((item) => (_jsx("span", { className: "text-amber-600", children: item.error }, item.channel)))] }), invitation.status === "PENDING" && (_jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsxs(Button, { variant: "outline", size: "sm", onClick: () => copyLink(invitation), children: [copiedId === invitation.id ? (_jsx(Check, { className: "mr-1 h-3.5 w-3.5" })) : (_jsx(Copy, { className: "mr-1 h-3.5 w-3.5" })), copiedId === invitation.id
                                                                        ? tx("common.copied")
                                                                        : tx("common.copy-link")] }), _jsxs(Button, { variant: "outline", size: "sm", disabled: busy === `resend-${invitation.id}`, onClick: () => resend(invitation), children: [_jsx(RefreshCw, { className: "mr-1 h-3.5 w-3.5" }), tx("common.resend")] }), _jsxs(Button, { variant: "ghost", size: "sm", disabled: busy === `revoke-${invitation.id}`, onClick: () => revoke(invitation), children: [_jsx(XCircle, { className: "mr-1 h-3.5 w-3.5" }), tx("common.revoke")] })] }))] }, invitation.id))) })) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { className: "flex items-center justify-between text-base", children: [_jsxs("span", { className: "flex items-center gap-2", children: [_jsx(Inbox, { className: "h-4 w-4" }), tx("common.registration-requests")] }), _jsx(Badge, { variant: "secondary", children: requests.filter((request) => request.status === "PENDING").length })] }) }), _jsx(CardContent, { children: loading && requests.length === 0 ? (_jsxs("div", { className: "flex items-center gap-2 py-6 text-sm text-gray-500", children: [_jsx(Loader2, { className: "h-4 w-4 animate-spin" }), tx("common.loading")] })) : requests.length === 0 ? (_jsx("p", { className: "py-6 text-sm text-gray-500", children: tx("common.no-requests-yet") })) : (_jsx("div", { className: "divide-y", children: requests.map((request) => (_jsxs("div", { className: "flex flex-col gap-3 py-4 first:pt-0 last:pb-0", children: [_jsxs("div", { className: "flex flex-wrap items-start justify-between gap-2", children: [_jsxs("div", { children: [_jsx("p", { className: "font-medium text-gray-900", children: request.school_name }), _jsxs("p", { className: "text-xs text-gray-500", children: [request.admin_name, " \u00B7", " ", _jsx("a", { href: `mailto:${request.email}`, className: "text-blue-600", children: request.email }), " ", "\u00B7", " ", _jsxs("a", { href: `https://wa.me/${request.whatsapp.replace(/\D/g, "")}`, target: "_blank", rel: "noreferrer", className: "text-green-600", children: ["WhatsApp ", request.whatsapp] })] }), _jsxs("p", { className: "mt-1 text-xs text-gray-400", children: [request.institution_type_code, " \u00B7 ", request.section, " \u00B7", " ", request.city || "-", " \u00B7 ", formatDate(request.created_at)] }), request.message && (_jsx("p", { className: "mt-2 max-w-xl text-xs text-gray-600", children: request.message }))] }), _jsx(Badge, { variant: statusVariant(request.status), children: request.status })] }), request.status === "PENDING" && (_jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsxs(Button, { size: "sm", disabled: busy === `request-${request.id}`, onClick: () => inviteRequest(request), children: [_jsx(UserPlus, { className: "mr-1 h-3.5 w-3.5" }), tx("common.invite")] }), _jsxs(Button, { variant: "ghost", size: "sm", disabled: busy === `reject-${request.id}`, onClick: () => rejectRequest(request), children: [_jsx(XCircle, { className: "mr-1 h-3.5 w-3.5" }), tx("common.reject")] })] }))] }, request.id))) })) })] })] })] })] }));
}
