import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LogoUploader } from "@/components/branding/logo-uploader";
import { useBranding } from "@/lib/branding";
import { NumberingSettings } from "@/components/numbering/numbering-settings";
const EMPTY_FORM = {
    name: "",
    section: "FR",
    city: "",
    phone: "",
    code: "",
    email: "",
    address: "",
    motto: "",
    language: "FR",
    timezone: "Africa/Douala",
};
export default function InstitutionProfilePage() {
    const { user } = useAuthStore();
    const canEdit = user?.role === "SCHOOL_ADMIN" || user?.role === "PRINCIPAL";
    const [profile, setProfile] = useState(null);
    const [form, setForm] = useState(EMPTY_FORM);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const branding = useBranding();
    const canEditLogo = ["SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL"].includes(user?.role);
    const loadProfile = async () => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/institution/profile");
            setProfile(data);
            setForm({
                name: data.name,
                section: data.section,
                city: data.city || "",
                phone: data.phone || "",
                code: data.code || "",
                email: data.email || "",
                address: data.address || "",
                motto: data.motto || "",
                language: data.language,
                timezone: data.timezone,
            });
        }
        catch (e) {
            setError(e.message || "Unable to load institution profile");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        loadProfile();
    }, []);
    const update = (field, value) => {
        setForm((current) => ({ ...current, [field]: value }));
    };
    const save = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const updated = await api.patch("/institution/profile", {
                name: form.name,
                section: form.section,
                city: form.city || null,
                phone: form.phone || null,
                code: form.code || null,
                email: form.email || null,
                address: form.address || null,
                motto: form.motto || null,
                language: form.language,
                timezone: form.timezone,
            });
            setProfile(updated);
            setMessage(tx("platform.profile-saved"));
        }
        catch (e) {
            setError(e.message || "Unable to save institution profile");
        }
        finally {
            setSaving(false);
        }
    };
    if (loading) {
        return _jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") });
    }
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("platform.institution-profile") }), _jsx("p", { className: "text-gray-600", children: tx("common.manage-your-institution-identity-and-contact-details") })] }), error && _jsx("p", { className: "text-sm text-red-600", children: error }), message && _jsx("p", { className: "text-sm text-green-600", children: message }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("common.institution-logo") }) }), _jsx(CardContent, { children: _jsx(LogoUploader, { uploadPath: "/institution/branding/logo", removePath: "/institution/branding/logo", currentUrl: branding.logoUrl, hasOwnLogo: branding.hasOwnLogo, disabled: !canEditLogo, fallbackNote: tx("common.platform-logo-shown-until-you-upload-your-own") }) })] }), _jsx(NumberingSettings, { canEdit: canEditLogo }), _jsxs(Card, { children: [_jsxs(CardHeader, { className: "flex flex-row items-center justify-between", children: [_jsx(CardTitle, { className: "text-base", children: tx("platform.general-information") }), _jsxs("div", { className: "flex items-center gap-2", children: [profile?.institution_type_code && (_jsx(Badge, { variant: "outline", children: profile.institution_type_code })), _jsx(Badge, { variant: profile?.status === "ACTIVE" ? "default" : "secondary", children: profile?.status })] })] }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: save, className: "space-y-6", children: [_jsxs("div", { className: "grid gap-4 md:grid-cols-2", children: [_jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "name", children: tx("common.name") }), _jsx(Input, { id: "name", value: form.name, onChange: (event) => update("name", event.target.value), disabled: !canEdit, required: true })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "code", children: tx("common.code") }), _jsx(Input, { id: "code", value: form.code, onChange: (event) => update("code", event.target.value), disabled: !canEdit, placeholder: "INST-001" })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "section", children: tx("common.section") }), _jsxs("select", { id: "section", value: form.section, onChange: (event) => update("section", event.target.value), disabled: !canEdit, className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "FR", children: "Francophone" }), _jsx("option", { value: "EN", children: "Anglophone" }), _jsx("option", { value: "BILINGUAL", children: "Bilingual" })] })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "city", children: tx("common.city") }), _jsx(Input, { id: "city", value: form.city, onChange: (event) => update("city", event.target.value), disabled: !canEdit })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "phone", children: tx("common.phone") }), _jsx(Input, { id: "phone", value: form.phone, onChange: (event) => update("phone", event.target.value), disabled: !canEdit })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "email", children: "Email" }), _jsx(Input, { id: "email", type: "email", value: form.email, onChange: (event) => update("email", event.target.value), disabled: !canEdit })] }), _jsxs("div", { className: "space-y-2 md:col-span-2", children: [_jsx(Label, { htmlFor: "address", children: tx("common.address") }), _jsx(Input, { id: "address", value: form.address, onChange: (event) => update("address", event.target.value), disabled: !canEdit })] }), _jsxs("div", { className: "space-y-2 md:col-span-2", children: [_jsx(Label, { htmlFor: "motto", children: tx("common.motto") }), _jsx(Input, { id: "motto", value: form.motto, onChange: (event) => update("motto", event.target.value), disabled: !canEdit })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "language", children: tx("common.language") }), _jsxs("select", { id: "language", value: form.language, onChange: (event) => update("language", event.target.value), disabled: !canEdit, className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "FR", children: "Fran\u00E7ais" }), _jsx("option", { value: "EN", children: "English" })] })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "timezone", children: tx("platform.timezone") }), _jsx(Input, { id: "timezone", value: form.timezone, onChange: (event) => update("timezone", event.target.value), disabled: !canEdit })] })] }), _jsxs("div", { className: "flex items-center justify-between border-t pt-4", children: [_jsxs("p", { className: "text-sm text-gray-500", children: [tx("common.type"), ":", " ", _jsx("span", { className: "font-medium text-gray-700", children: profile?.institution_type_name || "Not set" }), " · ", profile?.membership_count || 0, " ", tx("common.members-2")] }), canEdit && (_jsx(Button, { type: "submit", disabled: saving, children: saving
                                                ? tx("common.saving")
                                                : tx("common.save") }))] })] }) })] })] }));
}
