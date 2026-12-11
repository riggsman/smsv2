import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { mapSessionUser, useAuthStore } from "@/lib/store/auth";
import { api, ApiError } from "@/lib/api/client";
import { loginSchema } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { useI18n } from "@/components/providers/i18n-provider";
import { portalHome } from "@/lib/access/role-portals";
export default function Login() {
    const { setSession } = useAuthStore();
    const { language, setLanguage, tr } = useI18n();
    const [error, setError] = useState(null);
    const [redirecting, setRedirecting] = useState(false);
    const supportPhone = error?.details?.support_phone;
    const supportEmail = error?.details?.support_email;
    const isSubscriptionBlock = error?.code === "TENANT_SUBSCRIPTION_HARD_BLOCKED";
    const showSupport = isSubscriptionBlock || error?.code === "INSTITUTION_INACTIVE";
    const formatDate = (value) => {
        if (!value)
            return null;
        const date = new Date(value);
        return Number.isNaN(date.getTime())
            ? value
            : new Intl.DateTimeFormat(language === "FR" ? "fr-FR" : "en-GB", { dateStyle: "medium" }).format(date);
    };
    const expiresAt = formatDate(error?.details?.expires_at);
    const hardBlockAt = formatDate(error?.details?.hard_block_at);
    const form = useForm({
        resolver: zodResolver(loginSchema),
        defaultValues: { identifier: "", password: "", language },
    });
    useEffect(() => {
        form.setValue("language", language);
    }, [language, form]);
    const onSubmit = async (values) => {
        setError(null);
        try {
            const payload = Object.fromEntries(Object.entries(values).filter(([_, v]) => v !== "" && v !== null && v !== undefined));
            const res = await api.post("/auth/login", payload);
            const sessionUser = mapSessionUser(res.user);
            const destination = portalHome(sessionUser.role);
            setSession(res.access_token, res.refresh_token, sessionUser);
            document.cookie = `access_token=${res.access_token}; path=/; max-age=86400; sameSite=lax`;
            setRedirecting(true);
            window.location.replace(destination);
        }
        catch (e) {
            if (e instanceof ApiError) {
                setError({ message: tr(e.message), code: e.code, details: e.details });
            }
            else {
                setError({ message: tr(e.message || tx("auth.login-failed")) });
            }
        }
    };
    return (_jsx("div", { className: "min-h-screen flex flex-col items-center justify-center px-4 py-6 sm:px-6 lg:px-8", children: _jsxs("div", { className: "max-w-md w-full space-y-8", children: [_jsxs("div", { children: [_jsx("h2", { className: "mt-6 mt-10 text-center text-3xl font-extrabold text-gray-900 sm:text-4xl", children: tx("auth.login") }), _jsx("p", { className: "mt-2 text-center text-sm text-gray-600", children: tx("common.cbs-school-management-system") })] }), _jsxs(Card, { className: "mt-8", children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { children: tx("auth.sign-in") }), _jsx(CardDescription, { children: tx("auth.enter-your-phone-email-and-password") })] }), _jsxs(CardContent, { children: [error && (_jsx(Alert, { variant: "destructive", children: _jsxs(AlertDescription, { children: [_jsx("p", { children: tr(error.message) }), isSubscriptionBlock && (_jsxs("div", { className: "mt-3 space-y-1 text-sm", children: [_jsx("p", { className: "font-medium", children: tx("auth.your-subscription-has-expired-and-access-is-blocked") }), error.details?.subscription_state && (_jsxs("p", { children: [tx("common.state"), ": ", error.details.subscription_state] })), expiresAt && (_jsxs("p", { children: [tx("auth.expired-on"), ": ", expiresAt] })), hardBlockAt && (_jsxs("p", { children: [tx("auth.hard-block-from"), ": ", hardBlockAt] })), error.details?.renewal_url && (_jsx("p", { children: _jsx("a", { className: "font-medium underline", href: error.details.renewal_url, children: tx("auth.renew-or-upgrade-your-plan") }) }))] })), showSupport && (_jsxs("div", { className: "mt-3 space-y-1 text-sm", children: [_jsx("p", { className: "font-medium", children: tx("auth.contact-support") }), supportPhone && (_jsxs("p", { children: [tx("common.phone"), ": ", " ", _jsx("a", { className: "font-medium underline", href: `tel:${supportPhone.replace(/[^\d+]/g, "")}`, children: supportPhone })] })), supportEmail && (_jsxs("p", { children: [tx("common.email"), ": ", " ", _jsx("a", { className: "font-medium underline", href: `mailto:${supportEmail}`, children: supportEmail })] }))] }))] }) })), redirecting ? (_jsx("p", { className: "py-10 text-center text-sm text-gray-600", role: "status", children: tx("auth.opening-your-dashboard") })) : null, _jsxs("form", { onSubmit: form.handleSubmit(onSubmit), className: "mt-8 space-y-6", hidden: redirecting, children: [_jsxs("div", { className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { htmlFor: "identifier", children: tx("auth.phone-email") }), _jsx(Input, { id: "identifier", type: "text", ...form.register("identifier"), placeholder: tx("auth.237670123456-or-email") }), form.formState.errors.identifier && (_jsx("p", { className: "text-sm text-red-600", children: tr(form.formState.errors.identifier.message ?? "") }))] }), _jsxs("div", { children: [_jsx(Label, { htmlFor: "password", children: tx("auth.password") }), _jsx(Input, { id: "password", type: "password", ...form.register("password"), placeholder: "\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022" }), form.formState.errors.password && (_jsx("p", { className: "text-sm text-red-600", children: tr(form.formState.errors.password.message ?? "") }))] }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsxs("label", { className: "text-sm text-gray-600 cursor-pointer select-none", children: [_jsx("input", { type: "radio", value: "FR", checked: language === "FR", onChange: () => setLanguage("FR") }), " ", "\uD83C\uDDE8\uD83C\uDDF2 FR"] }), _jsxs("label", { className: "text-sm text-gray-600 cursor-pointer select-none", children: [_jsx("input", { type: "radio", value: "EN", checked: language === "EN", onChange: () => setLanguage("EN") }), " ", "\uD83C\uDDEC\uD83C\uDDE7 EN"] })] })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: form.formState.isSubmitting || redirecting, children: tx("auth.sign-in") })] })] }), _jsxs(CardFooter, { className: "flex flex-col space-y-4 sm:flex-row sm:justify-between sm:items-center", children: [_jsxs("p", { className: "text-sm text-gray-600", children: [tx("auth.don-t-have-an-account"), " ", _jsx("a", { href: "/register", className: "font-medium text-blue-600 hover:text-blue-500", children: tx("auth.sign-up") })] }), _jsx("p", { className: "text-sm text-gray-600", children: _jsx("a", { href: "/password-reset", className: "font-medium text-blue-600 hover:text-blue-500", children: tx("auth.forgot-password") }) })] })] })] }) }));
}
