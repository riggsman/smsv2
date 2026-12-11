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
import { invitationAcceptSchema, registrationRequestSchema, } from "@/lib/validations";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle, } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
        resolver: zodResolver(invitationAcceptSchema),
        defaultValues: {
            password: "",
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
            .then((data) => setInvitation(data))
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
                school_name: invitation.school_name,
                section: invitation.section,
                city: invitation.city || undefined,
                institution_type_code: invitation.institution_type_code || "SECONDARY",
                admin_name: invitation.admin_name,
                admin_phone: invitation.whatsapp || "",
                admin_email: invitation.email,
                password: values.password,
                language: values.language,
                invitation_token: inviteToken,
            });
            setSession(res.access_token, res.refresh_token, mapSessionUser(res.user));
            document.cookie = `access_token=${res.access_token}; path=/; max-age=86400; sameSite=lax`;
            router.push("/dashboard");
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
    if (invitation && inviteToken) {
        return (_jsx("div", { className: "flex min-h-screen flex-col items-center justify-center px-4 py-6 sm:px-6 lg:px-8", children: _jsxs("div", { className: "w-full max-w-md space-y-6", children: [_jsxs("div", { children: [_jsx("h2", { className: "text-center text-3xl font-extrabold text-gray-900 sm:text-4xl", children: tx("auth.activate-your-school") }), _jsx("p", { className: "mt-2 text-center text-sm text-gray-600", children: tx("auth.your-invitation-is-ready-set-your-password") })] }), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: invitation.school_name }), _jsxs(CardDescription, { children: [invitation.admin_name, " \u00B7 ", invitation.email, invitation.whatsapp ? ` · ${invitation.whatsapp}` : ""] })] }), _jsxs(CardContent, { children: [error && (_jsx(Alert, { variant: "destructive", className: "mb-4", children: _jsx(AlertDescription, { children: error }) })), _jsxs("form", { onSubmit: acceptForm.handleSubmit(onAcceptSubmit), className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "acceptEmail", children: tx("common.email") }), _jsx(Input, { id: "acceptEmail", value: invitation.email, disabled: true })] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "acceptPassword", children: tx("auth.password") }), _jsx(Input, { id: "acceptPassword", type: "password", ...acceptForm.register("password") }), acceptForm.formState.errors.password && (_jsx("p", { className: "text-sm text-red-600", children: acceptForm.formState.errors.password.message }))] }), languageToggle, _jsx(Button, { type: "submit", className: "w-full", disabled: acceptForm.formState.isSubmitting, children: acceptForm.formState.isSubmitting
                                                    ? tx("common.activating")
                                                    : tx("common.activate-my-school") })] })] }), _jsx(CardFooter, { children: _jsx("p", { className: "text-center text-xs text-gray-500", children: lang === "FR"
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
