import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LogoUploader } from "@/components/branding/logo-uploader";
import { apiUrl } from "@/lib/api/client";
import { InstitutionNumberingCard } from "@/components/numbering/platform-numbering";
const EMPTY = {
    name: "",
    section: "FR",
    city: "",
    phone: "",
    status: "ACTIVE",
    institution_type_id: "",
    code: "",
    email: "",
    address: "",
    motto: "",
    language: "FR",
    timezone: "Africa/Douala",
};
export default function PlatformInstitutionDetailPage() {
    const params = useParams();
    const [institution, setInstitution] = useState(null);
    const [logo, setLogo] = useState(null);
    const loadLogo = (schoolId) => api.get(`/branding/schools/${schoolId}`).then(setLogo).catch(() => setLogo(null));
    useEffect(() => {
        if (params?.id)
            loadLogo(params.id);
    }, [params?.id]);
    const [types, setTypes] = useState([]);
    const [form, setForm] = useState(EMPTY);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [notesFeature, setNotesFeature] = useState(null);
    const [notesSaving, setNotesSaving] = useState(false);
    const [templateUploading, setTemplateUploading] = useState(false);
    const [templateSummary, setTemplateSummary] = useState(null);
    const fileInputRef = useRef(null);
    const applyInstitution = (data) => {
        setInstitution(data);
        setForm({
            name: data.name,
            section: data.section,
            city: data.city || "",
            phone: data.phone || "",
            status: data.status,
            institution_type_id: data.institution_type_id
                ? String(data.institution_type_id)
                : "",
            code: data.code || "",
            email: data.email || "",
            address: data.address || "",
            motto: data.motto || "",
            language: data.language,
            timezone: data.timezone,
        });
    };
    const load = async () => {
        setLoading(true);
        setError(null);
        try {
            const [institutionData, typeData, notesData] = await Promise.all([
                api.get(`/platform/institutions/${params.id}`),
                api.get("/platform/institution-types"),
                api.get(`/platform/institutions/${params.id}/features/teacher_notes`),
            ]);
            applyInstitution(institutionData);
            setTypes(typeData);
            setNotesFeature(notesData);
        }
        catch (e) {
            setError(e.message || "Unable to load institution");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        load();
    }, [params.id]);
    const update = (field, value) => {
        setForm((current) => ({ ...current, [field]: value }));
    };
    const save = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const updated = await api.patch(`/platform/institutions/${params.id}`, {
                name: form.name,
                section: form.section,
                city: form.city || null,
                phone: form.phone || null,
                status: form.status,
                institution_type_id: form.institution_type_id
                    ? Number(form.institution_type_id)
                    : null,
                code: form.code || null,
                email: form.email || null,
                address: form.address || null,
                motto: form.motto || null,
                language: form.language,
                timezone: form.timezone,
            });
            applyInstitution(updated);
            setMessage(tx("platform.institution-saved"));
        }
        catch (e) {
            setError(e.message || "Unable to save institution");
        }
        finally {
            setSaving(false);
        }
    };
    const isUniversity = ["HIGHER_EDUCATION", "UNIVERSITY"].includes(institution?.institution_type_code || "");
    const setClassNotes = async (enabled) => {
        setNotesSaving(true);
        setError(null);
        setMessage(null);
        try {
            const updated = await api.put(`/platform/institutions/${params.id}/features/teacher_notes`, { enabled });
            setNotesFeature(updated);
            setMessage(enabled
                ? "Class notes are enabled for this institution."
                : "Class notes are disabled for this institution.");
        }
        catch (e) {
            setError(e.message || "Unable to update class notes");
        }
        finally {
            setNotesSaving(false);
        }
    };
    const downloadTemplate = async () => {
        if (!institution)
            return;
        try {
            await api.download(`/curriculum/template?school_id=${institution.id}`, isUniversity ? "university_course_template.xlsx" : "gce_course_import_template.xlsx");
            setError(null);
        }
        catch (e) {
            setError(e.message || "Unable to download template");
        }
    };
    const uploadTemplate = async (event) => {
        if (!institution)
            return;
        const file = event.target.files?.[0];
        if (!file)
            return;
        setTemplateUploading(true);
        try {
            const form = new FormData();
            form.append("file", file);
            const result = await api.upload(`/curriculum/upload?school_id=${institution.id}`, form);
            setTemplateSummary(`Courses: ${result.courses_created} created / ${result.courses_updated} updated · ` +
                `Subjects: ${result.subjects_created} created / ${result.subjects_updated} updated · ` +
                `Offerings: ${result.offerings_created} created / ${result.offerings_updated} updated · ` +
                `Skipped: ${result.skipped_rows}`);
            setError(null);
        }
        catch (e) {
            setError(e.message || "Unable to upload template");
        }
        finally {
            setTemplateUploading(false);
            event.target.value = "";
        }
    };
    if (loading) {
        return _jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") });
    }
    if (!institution) {
        return _jsx("p", { className: "text-sm text-red-600", children: error || "Institution not found" });
    }
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsxs(Link, { href: "/platform/schools", className: "mb-3 inline-flex items-center gap-1 text-sm text-blue-600 hover:text-blue-500", children: [_jsx(ArrowLeft, { className: "h-4 w-4" }), tx("navigation.back-to-institutions")] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsx("h1", { className: "text-2xl font-bold", children: institution.name }), _jsx(Badge, { variant: institution.status === "ACTIVE" ? "default" : "secondary", children: institution.status }), institution.institution_type_code && (_jsx(Badge, { variant: "outline", children: institution.institution_type_code }))] }), _jsx("p", { className: "text-gray-600", children: tx("platform.institution-profile-location-and-type") })] }), error && _jsx("p", { className: "text-sm text-red-600", children: error }), message && _jsx("p", { className: "text-sm text-green-600", children: message }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("platform.institution-profile") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: save, className: "space-y-6", children: [_jsxs("div", { className: "grid gap-4 md:grid-cols-2", children: [_jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "name", children: tx("common.name") }), _jsx(Input, { id: "name", value: form.name, onChange: (event) => update("name", event.target.value), required: true })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "type", children: tx("common.type") }), _jsxs("select", { id: "type", value: form.institution_type_id, onChange: (event) => update("institution_type_id", event.target.value), className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "", children: tx("common.not-set") }), types.map((type) => (_jsxs("option", { value: type.id, children: [type.name, type.status !== "ACTIVE" ? " (inactive)" : ""] }, type.id)))] })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "code", children: tx("common.code") }), _jsx(Input, { id: "code", value: form.code, onChange: (event) => update("code", event.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "status", children: tx("common.status") }), _jsxs("select", { id: "status", value: form.status, onChange: (event) => update("status", event.target.value), className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "ACTIVE", children: "ACTIVE" }), _jsx("option", { value: "INACTIVE", children: "INACTIVE" }), _jsx("option", { value: "SUSPENDED", children: "SUSPENDED" }), _jsx("option", { value: "CLOSED", children: "CLOSED" })] })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "section", children: tx("common.section") }), _jsxs("select", { id: "section", value: form.section, onChange: (event) => update("section", event.target.value), className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "FR", children: "Francophone" }), _jsx("option", { value: "EN", children: "Anglophone" }), _jsx("option", { value: "BILINGUAL", children: "Bilingual" })] })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "city", children: tx("common.city") }), _jsx(Input, { id: "city", value: form.city, onChange: (event) => update("city", event.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "phone", children: tx("common.phone") }), _jsx(Input, { id: "phone", value: form.phone, onChange: (event) => update("phone", event.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "email", children: "Email" }), _jsx(Input, { id: "email", type: "email", value: form.email, onChange: (event) => update("email", event.target.value) })] }), _jsxs("div", { className: "space-y-2 md:col-span-2", children: [_jsx(Label, { htmlFor: "address", children: tx("common.address") }), _jsx(Input, { id: "address", value: form.address, onChange: (event) => update("address", event.target.value) })] }), _jsxs("div", { className: "space-y-2 md:col-span-2", children: [_jsx(Label, { htmlFor: "motto", children: tx("common.motto") }), _jsx(Input, { id: "motto", value: form.motto, onChange: (event) => update("motto", event.target.value) })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "language", children: tx("common.language") }), _jsxs("select", { id: "language", value: form.language, onChange: (event) => update("language", event.target.value), className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "FR", children: "Français" }), _jsx("option", { value: "EN", children: "English" })] })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "timezone", children: tx("platform.timezone") }), _jsx(Input, { id: "timezone", value: form.timezone, onChange: (event) => update("timezone", event.target.value) })] })] }), _jsxs("div", { className: "flex items-center justify-between border-t pt-4", children: [_jsxs("p", { className: "text-sm text-gray-500", children: [institution.membership_count, " ", tx("common.active-members")] }), _jsx(Button, { type: "submit", disabled: saving, children: saving
                                                ? tx("common.saving")
                                                : tx("common.save") })] })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("common.institution-logo") }) }), _jsx(CardContent, { children: _jsx(LogoUploader, { uploadPath: `/platform/branding/schools/${params?.id}/logo`, removePath: `/platform/branding/schools/${params?.id}/logo`, currentUrl: apiUrl(logo?.logo_url), hasOwnLogo: Boolean(logo?.has_own_logo), fallbackNote: tx("common.platform-logo-shown-until-the-institution-uploads-its-own"), onChanged: () => loadLogo(params?.id) }) })] }), _jsx(InstitutionNumberingCard, { schoolId: params?.id }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: "Class notes" }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600", children: notesFeature?.university_default ? "University institutions have class notes enabled unless you turn them off here." : "This institution cannot upload class notes until a platform administrator enables them." }), _jsxs("label", { className: "mt-3 flex items-center gap-2 text-sm", children: [_jsx("input", { type: "checkbox", checked: Boolean(notesFeature?.enabled), disabled: notesSaving || !notesFeature, onChange: (event) => setClassNotes(event.target.checked) }), _jsx("span", { children: notesFeature?.enabled ? "Enabled for this institution" : "Not enabled for this institution" })] })] })] }), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { className: "text-base", children: tx("academic.courses-subjects") }), _jsx("p", { className: "text-sm text-gray-600", children: isUniversity
                                    ? tx("academic.standard-university-structure-for-this-institution")
                                    : tx("academic.gce-template-with-2nd-cycle-course-offerings") }), templateSummary && _jsx("p", { className: "mt-2 text-sm text-green-700", children: templateSummary })] }), _jsx(CardContent, { children: _jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsx(Button, { variant: "outline", onClick: downloadTemplate, children: tx("common.download-template") }), _jsx("input", { ref: fileInputRef, type: "file", accept: ".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", className: "hidden", onChange: uploadTemplate }), _jsx(Button, { variant: "outline", onClick: () => fileInputRef.current?.click(), disabled: templateUploading, children: templateUploading ? "..." : tx("common.upload-template") })] }) })] })] }));
}
