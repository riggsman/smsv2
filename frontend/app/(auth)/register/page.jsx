import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { mapSessionUser, useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { invitationRegisterSchema, registrationRequestSchema, } from "@/lib/validations";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle, } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { fileToDataUri, LOGO_TYPES, logoFileError } from "@/lib/branding";
const INSTITUTION_TYPES = [
    { value: "PRIMARY", labelKey: "auth.primary" },
    { value: "SECONDARY", labelKey: "auth.secondary" },
    { value: "TECHNICAL_VOCATIONAL", labelKey: "auth.technical-and-vocational" },
    { value: "HIGHER_EDUCATION", labelKey: "auth.higher-education" },
];
export default function Register() {
    const router = useRouter();
    const { setSession } = useAuthStore();
    const [lang, setLang] = useState("FR");
    const [inviteToken, setInviteToken] = useState(null);
    const [invitation, setInvitation] = useState(null);
    const [inviteLoading, setInviteLoading] = useState(false);
    const [inviteError, setInviteError] = useState(null);
    const [error, setError] = useState(null);
    const [submitted, setSubmitted] = useState(false);
    const [created, setCreated] = useState(null);
    const [logoFile, setLogoFile] = useState(null);
    const [logoPreview, setLogoPreview] = useState(null);
    const [logoError, setLogoError] = useState(null);
    const chooseLogo = async (file) => {
        setLogoError(null);
        if (!file) {
            setLogoFile(null);
            setLogoPreview(null);
            return;
        }
        const problem = logoFileError(file);
        if (problem) {
            setLogoError(tx("common.the-logo-must-be-a-png-jpeg-or-webp-image-of-1-mb-or-less"));
            setLogoFile(null);
            setLogoPreview(null);
            return;
        }
        setLogoFile(file);
        setLogoPreview(await fileToDataUri(file));
    };
    const requestForm = useForm({
        resolver: zodResolver(registrationRequestSchema),
        defaultValues: {
            schoolName: "",
            section: "FR",
            city: "",
            institutionTypeCode: "SECONDARY",
            adminName: "",
            email: "",
            whatsapp: "",
            message: "",
            language: "FR",
        },
    });
    const acceptForm = useForm({
        resolver: zodResolver(invitationRegisterSchema),
        defaultValues: {
            schoolName: "",
            section: "FR",
            city: "",
            institutionTypeCode: "SECONDARY",
            adminName: "",
            whatsapp: "",
            password: "",
            confirmPassword: "",
            language: "FR",
        },
    });
    useEffect(() => {
        const token = new URLSearchParams(window.location.search).get("invitation");
        if (!token)
            return;
        setInviteToken(token);
        setInviteLoading(true);
        api
            .get(`/invitations/${encodeURIComponent(token)}`)
            .then((data) => {
            setInvitation(data);
            // Pre-fill the institution form with what the school sent in its
            // registration request (the optional message is not carried over).
            acceptForm.reset({
                schoolName: data.school_name || "",
                section: data.section || "FR",
                city: data.city || "",
                institutionTypeCode: data.institution_type_code || "SECONDARY",
                adminName: data.admin_name || "",
                whatsapp: data.whatsapp || "",
                password: "",
                confirmPassword: "",
                language: acceptForm.getValues("language") || "FR",
            });
        })
            .catch((e) => setInviteError(e.message || "Invitation not found"))
            .finally(() => setInviteLoading(false));
    }, []);
    const setLanguage = (next) => {
        setLang(next);
        requestForm.setValue("language", next);
        acceptForm.setValue("language", next);
    };
    const onRequestSubmit = async (values) => {
        setError(null);
        try {
            await api.post("/invitations/requests", {
                school_name: values.schoolName,
                section: values.section,
                city: values.city || undefined,
                institution_type_code: values.institutionTypeCode,
                admin_name: values.adminName,
                email: values.email,
                whatsapp: values.whatsapp,
                message: values.message || undefined,
            });
            setSubmitted(true);
        }
        catch (e) {
            setError(e.message || "Registration request failed");
        }
    };
    const onAcceptSubmit = async (values) => {
        if (!invitation || !inviteToken)
            return;
        setError(null);
        try {
            const res = await api.post("/auth/register", {
                school_name: values.schoolName.trim(),
                section: values.section,
                city: values.city?.trim() || undefined,
                institution_type_code: values.institutionTypeCode,
                admin_name: values.adminName.trim(),
                admin_phone: values.whatsapp.trim(),
                admin_email: invitation.email,
                password: values.password,
                language: values.language,
                invitation_token: inviteToken,
                logo: logoPreview || undefined,
            });
            setSession(res.access_token, res.refresh_token, mapSessionUser(res.user));
            document.cookie = `access_token=${res.access_token}; path=/; max-age=86400; sameSite=lax`;
            setCreated({ name: values.schoolName.trim(), code: res.institution_code || null });
        }
        catch (e) {
            setError(e.message || "Registration failed");
        }
    };
    const languageToggle = (_jsx("div", { className: "flex items-center justify-center gap-4", children: ["FR", "EN"].map((value) => (_jsxs("label", { className: "cursor-pointer select-none text-sm text-gray-600", children: [_jsx("input", { type: "radio", value: value, checked: lang === value, onChange: () => setLanguage(value) }), " ", value] }, value))) }));
    if (inviteLoading) {
        return (_jsx("div", { className: "flex min-h-screen items-center justify-center", children: _jsx(Loader2, { className: "h-6 w-6 animate-spin text-blue-600" }) }));
    }
    if (inviteToken && inviteError) {
        return (_jsx("div", { className: "flex min-h-screen flex-col items-center justify-center px-4", children: _jsxs(Card, { className: "w-full max-w-md", children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: tx("auth.invitation-unavailable") }), _jsx(CardDescription, { children: inviteError })] }), _jsx(CardFooter, { children: _jsx(Link, { href: "/register", className: "text-sm font-medium text-blue-600", children: tx("auth.request-access") }) })] }) }));
    }
    if (created) {
        return (_jsx("div", { className: "flex min-h-screen flex-col items-center justify-center px-4", children: _jsxs(Card, { className: "w-full max-w-md", children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: tx("auth.institution-created") }), _jsx(CardDescription, { children: created.name })] }), _jsxs(CardContent, { className: "space-y-2", children: [_jsx(Label, { htmlFor: "createdCode", children: tx("auth.institution-code") }), _jsx(Input, { id: "createdCode", value: created.code || "—", readOnly: true, className: "font-mono" }), _jsx("p", { className: "text-xs text-gray-500", children: tx("auth.generated-by-the-system-keep-it-for-reference") })] }), _jsx(CardFooter, { children: _jsx(Button, { type: "button", className: "w-full", onClick: () => router.push("/dashboard"), children: tx("auth.go-to-dashboard") }) })] }) }));
    }
    if (invitation && inviteToken) {
        const errors = acceptForm.formState.errors;
        const fieldError = (name) => errors[name] ? _jsx("p", { className: "text-sm text-red-600", children: errors[name].message }) : null;
        const selectClass = "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500";
        const typeOptions = INSTITUTION_TYPES.some((type) => type.value === invitation.institution_type_code) || !invitation.institution_type_code
            ? INSTITUTION_TYPES
            : [...INSTITUTION_TYPES, { value: invitation.institution_type_code, label: invitation.institution_type_code }];
        return (_jsx("div", { className: "flex min-h-screen flex-col items-center justify-center px-4 py-6 sm:px-6 lg:px-8", children: _jsxs("div", { className: "w-full max-w-lg space-y-6", children: [_jsxs("div", { children: [_jsx("h2", { className: "text-center text-3xl font-extrabold text-gray-900 sm:text-4xl", children: tx("auth.create-your-institution") }), _jsx("p", { className: "mt-2 text-center text-sm text-gray-600", children: tx("auth.your-details-from-the-registration-request-are-f") })] }), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: tx("auth.institution-details") }), _jsx(CardDescription, { children: invitation.email })] }), _jsxs(CardContent, { children: [error && (_jsx(Alert, { variant: "destructive", className: "mb-4", children: _jsx(AlertDescription, { children: error }) })), _jsxs("form", { onSubmit: acceptForm.handleSubmit(onAcceptSubmit), className: "space-y-4", children: [
                                        _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteSchoolName", children: tx("auth.school-name") }), _jsx(Input, { id: "inviteSchoolName", ...acceptForm.register("schoolName") }), fieldError("schoolName")] }),
                                        _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteCode", children: tx("auth.institution-code") }), _jsx(Input, { id: "inviteCode", value: "", placeholder: tx("auth.generated-automatically-when-you-save"), readOnly: true, disabled: true })] }),
                                        _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteType", children: tx("admission.institution-type") }), _jsx("select", { id: "inviteType", className: selectClass, ...acceptForm.register("institutionTypeCode"), children: typeOptions.map((type) => (_jsx("option", { value: type.value, children: type.labelKey ? tx(type.labelKey) : type.label }, type.value))) }), fieldError("institutionTypeCode")] }),
                                        _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteSection", children: tx("common.section") }), _jsxs("select", { id: "inviteSection", className: selectClass, ...acceptForm.register("section"), children: [_jsx("option", { value: "FR", children: "Francophone" }), _jsx("option", { value: "EN", children: "Anglophone" }), _jsx("option", { value: "BILINGUAL", children: tx("common.bilingual") })] })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteCity", children: tx("common.city") }), _jsx(Input, { id: "inviteCity", ...acceptForm.register("city") })] })] }),
                                        _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteAdminName", children: tx("common.administrator-name") }), _jsx(Input, { id: "inviteAdminName", ...acceptForm.register("adminName") }), fieldError("adminName")] }),
                                        _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "acceptEmail", children: tx("common.email") }), _jsx(Input, { id: "acceptEmail", type: "email", value: invitation.email, readOnly: true, disabled: true })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "inviteWhatsapp", children: tx("common.whatsapp-number") }), _jsx(Input, { id: "inviteWhatsapp", placeholder: "+237...", ...acceptForm.register("whatsapp") }), fieldError("whatsapp")] })] }),
                                        _jsxs("div", { children: [_jsx(Label, { htmlFor: "acceptLogo", children: tx("common.school-logo-optional") }), _jsxs("div", { className: "mt-1 flex items-center gap-3", children: [_jsx("div", { className: "flex h-14 w-14 items-center justify-center overflow-hidden rounded-md border bg-white", children: logoPreview ? _jsx("img", { src: logoPreview, alt: "", className: "max-h-full max-w-full object-contain" }) : _jsx("span", { className: "text-[10px] text-gray-400", children: tx("common.no-logo") }) }), _jsx(Input, { id: "acceptLogo", type: "file", accept: LOGO_TYPES, onChange: (event) => chooseLogo(event.target.files?.[0]) })] }), _jsx("p", { className: "mt-1 text-xs text-gray-500", children: tx("common.png-jpeg-or-webp-1-mb-max-the-platform-logo-is-used-until-you-add-one") }), logoError && _jsx("p", { className: "mt-1 text-sm text-red-600", children: logoError })] }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "acceptPassword", children: tx("auth.password") }), _jsx(Input, { id: "acceptPassword", type: "password", autoComplete: "new-password", ...acceptForm.register("password") }), fieldError("password")] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "acceptConfirmPassword", children: tx("auth.confirm-password") }), _jsx(Input, { id: "acceptConfirmPassword", type: "password", autoComplete: "new-password", ...acceptForm.register("confirmPassword") }), fieldError("confirmPassword")] })] }),
                                        languageToggle,
                                        _jsx(Button, { type: "submit", className: "w-full", disabled: acceptForm.formState.isSubmitting, children: acceptForm.formState.isSubmitting
                                                ? tx("common.saving")
                                                : tx("auth.create-institution") })] })] }), _jsx(CardFooter, { children: _jsx("p", { className: "text-center text-xs text-gray-500", children: lang === "FR"
                                        ? `Invitation valable jusqu'au ${new Date(invitation.expires_at).toLocaleDateString("fr-FR")}`
                                        : `Invitation valid until ${new Date(invitation.expires_at).toLocaleDateString("en-GB")}` }) })] })] }) }));
    }
    if (submitted) {
        return (_jsx("div", { className: "flex min-h-screen flex-col items-center justify-center px-4", children: _jsxs(Card, { className: "w-full max-w-md", children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: tx("auth.request-submitted") }), _jsx(CardDescription, { children: tx("auth.our-team-will-review-your-request-and-send-an-invitation") })] }), _jsxs(CardFooter, { className: "flex justify-between gap-3", children: [_jsx(Link, { href: "/login", className: "text-sm font-medium text-blue-600", children: tx("auth.sign-in") }), _jsx("button", { type: "button", onClick: () => {
                                    setSubmitted(false);
                                    requestForm.reset();
                                }, className: "text-sm font-medium text-gray-600", children: tx("auth.new-request") })] })] }) }));
    }
    return (_jsx("div", { className: "flex min-h-screen flex-col items-center justify-center px-4 py-6 sm:px-6 lg:px-8", children: _jsxs("div", { className: "w-full max-w-lg space-y-6", children: [_jsxs("div", { children: [_jsx("h2", { className: "text-center text-3xl font-extrabold text-gray-900 sm:text-4xl", children: tx("auth.request-access") }), _jsx("p", { className: "mt-2 text-center text-sm text-gray-600", children: tx("auth.tell-us-about-your-institution-a-platform-administrator-will-contact") })] }), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: tx("auth.school-registration") }), _jsx(CardDescription, { children: tx("auth.accounts-are-created-after-your-request-is-approved") })] }), _jsxs(CardContent, { children: [error && (_jsx(Alert, { variant: "destructive", className: "mb-4", children: _jsx(AlertDescription, { children: error }) })), _jsxs("form", { onSubmit: requestForm.handleSubmit(onRequestSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "schoolName", children: tx("auth.school-name") }), _jsx(Input, { id: "schoolName", ...requestForm.register("schoolName") }), requestForm.formState.errors.schoolName && (_jsx("p", { className: "text-sm text-red-600", children: requestForm.formState.errors.schoolName.message }))] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "institutionTypeCode", children: tx("admission.institution-type") }), _jsx("select", { id: "institutionTypeCode", className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", ...requestForm.register("institutionTypeCode"), children: INSTITUTION_TYPES.map((type) => (_jsx("option", { value: type.value, children: tx(type.labelKey) }, type.value))) })] }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "section", children: tx("common.section") }), _jsxs("select", { id: "section", className: "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", ...requestForm.register("section"), children: [_jsx("option", { value: "FR", children: "Francophone" }), _jsx("option", { value: "EN", children: "Anglophone" }), _jsx("option", { value: "BILINGUAL", children: tx("common.bilingual") })] })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "city", children: tx("common.city") }), _jsx(Input, { id: "city", ...requestForm.register("city") })] })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "adminName", children: tx("common.administrator-name") }), _jsx(Input, { id: "adminName", ...requestForm.register("adminName") }), requestForm.formState.errors.adminName && (_jsx("p", { className: "text-sm text-red-600", children: requestForm.formState.errors.adminName.message }))] }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "email", children: "Email" }), _jsx(Input, { id: "email", type: "email", ...requestForm.register("email") }), requestForm.formState.errors.email && (_jsx("p", { className: "text-sm text-red-600", children: requestForm.formState.errors.email.message }))] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "whatsapp", children: tx("common.whatsapp-number") }), _jsx(Input, { id: "whatsapp", placeholder: "+237...", ...requestForm.register("whatsapp") }), requestForm.formState.errors.whatsapp && (_jsx("p", { className: "text-sm text-red-600", children: requestForm.formState.errors.whatsapp.message }))] })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "message", children: tx("common.message-optional") }), _jsx("textarea", { id: "message", rows: 3, className: "flex w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", ...requestForm.register("message") })] }), languageToggle, _jsx(Button, { type: "submit", className: "w-full", disabled: requestForm.formState.isSubmitting, children: requestForm.formState.isSubmitting
                                                ? tx("common.sending")
                                                : tx("common.submit-request") })] })] }), _jsxs(CardFooter, { className: "flex justify-between gap-3", children: [_jsxs("p", { className: "text-sm text-gray-600", children: [tx("common.already-have-an-account"), " ", _jsx(Link, { href: "/login", className: "font-medium text-blue-600", children: tx("auth.sign-in") })] }), _jsx("span", { className: "text-xs text-gray-400", children: tx("common.approval-required") })] })] })] }) }));
}
