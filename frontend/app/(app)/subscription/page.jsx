import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { requestAuthorizationRefresh } from "@/lib/hooks/use-authorization";
import { useAuthStore } from "@/lib/store/auth";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, } from "@/components/ui/card";
const SUCCESS_STATUSES = ["CONFIRMED", "SUCCESS", "SUCCEEDED", "PAID", "COMPLETED"];
const FAILURE_STATUSES = ["FAILED", "CANCELLED", "REJECTED", "EXPIRED"];
export default function SubscriptionPage() {
    const { user, authorization } = useAuthStore();
    const lang = user?.language === "FR" ? "FR" : "EN";
    const canManage = ["SCHOOL_ADMIN", "PRINCIPAL", "BURSAR"].includes(user?.role ?? "");
    const [current, setCurrent] = useState(authorization?.subscription ?? null);
    const [plans, setPlans] = useState([]);
    const [selectedPlanId, setSelectedPlanId] = useState("");
    const [action, setAction] = useState("NEW");
    const [method, setMethod] = useState("MOMO");
    const [loading, setLoading] = useState(true);
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const [payment, setPayment] = useState(null);
    const [paymentId, setPaymentId] = useState(null);
    const describeError = (e, fallback) => e instanceof ApiError || e instanceof Error ? e.message || fallback : fallback;
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [currentResult, planResult] = await Promise.all([
                api.get("/subscriptions/current").catch((e) => {
                    if (e instanceof ApiError && (e.status === 404 || e.code === "SUBSCRIPTION_NOT_FOUND")) {
                        return null;
                    }
                    throw e;
                }),
                api.get("/subscriptions/plans"),
            ]);
            const list = Array.isArray(planResult) ? planResult : planResult?.plans ?? [];
            const accessState = currentResult && "access" in currentResult ? currentResult.access : currentResult;
            setCurrent(accessState ?? null);
            setPlans(list);
            setSelectedPlanId((previous) => previous || String(list.find((plan) => plan.is_active)?.id ?? ""));
            setAction(accessState ? "RENEW" : "NEW");
        }
        catch (e) {
            setError(describeError(e, tx("subscription.unable-to-load-subscription-details")));
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => {
        void load();
    }, [load]);
    useEffect(() => {
        if (!paymentId)
            return;
        let active = true;
        const reference = encodeURIComponent(String(paymentId));
        const poll = async () => {
            try {
                const result = await api.get(`/subscriptions/payments/${reference}`);
                if (!active)
                    return;
                setPayment({
                    ...result,
                    receipt_url: result.receipt_url ?? result.receipt_pdf_url ?? null,
                });
                const status = (result.status ?? "").toUpperCase();
                if (SUCCESS_STATUSES.includes(status) || FAILURE_STATUSES.includes(status)) {
                    setPaymentId(null);
                    requestAuthorizationRefresh();
                    if (SUCCESS_STATUSES.includes(status)) {
                        setNotice(result.message ||
                            tx("subscription.payment-confirmed-your-subscription-is-active-again"));
                        void load();
                    }
                    else {
                        setError(result.failure_reason ||
                            result.message ||
                            tx("subscription.payment-failed-your-subscription-was-not-changed"));
                        void load();
                    }
                }
            }
            catch (e) {
                if (!active)
                    return;
                setPaymentId(null);
                setError(describeError(e, tx("subscription.unable-to-check-payment-status")));
            }
        };
        void poll();
        const timer = window.setInterval(poll, 5000);
        return () => {
            active = false;
            window.clearInterval(timer);
        };
    }, [paymentId, load]);
    const formatDate = (value) => {
        if (!value)
            return "-";
        const date = new Date(value);
        if (Number.isNaN(date.getTime()))
            return value;
        return new Intl.DateTimeFormat(lang === "FR" ? "fr-FR" : "en-GB", {
            dateStyle: "medium",
        }).format(date);
    };
    const formatAmount = (value) => {
        if (value === null || value === undefined || value === "")
            return "-";
        return new Intl.NumberFormat(lang === "FR" ? "fr-FR" : "en-GB", {
            style: "currency",
            currency: "XAF",
            maximumFractionDigits: 0,
        }).format(Number(value));
    };
    const selectedPlan = plans.find((plan) => String(plan.id) === selectedPlanId);
    const isBlocked = current?.state === "EXPIRED_SOFT" ||
        current?.state === "EXPIRED_HARD" ||
        current?.state === "CANCELLED";
    const checkout = async () => {
        if (!canManage) {
            setError(tx("common.only-school-administrators-principals-and-bursars-can-manage-subscriptions"));
            return;
        }
        if (!selectedPlan) {
            setError(tx("validation.select-a-plan-first"));
            return;
        }
        setSubmitting(true);
        setError(null);
        setNotice(null);
        setPayment(null);
        try {
            const result = await api.post("/subscriptions/checkout", {
                plan_id: selectedPlan.id,
                action,
                method,
            });
            setPayment({
                id: result.payment_id,
                status: result.status ?? "PENDING",
                failure_reason: null,
                receipt_url: null,
                message: result.message ?? null,
            });
            setNotice(result.message ||
                tx("subscription.payment-request-created-waiting-for-confirmation"));
            setPaymentId(result.payment_id);
        }
        catch (e) {
            setError(describeError(e, tx("subscription.could-not-start-checkout")));
        }
        finally {
            setSubmitting(false);
        }
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between", children: [_jsxs("div", { children: [_jsx("p", { className: "text-xs font-semibold uppercase tracking-wide text-blue-600", children: tx("navigation.tenant-workspace") }), _jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: tx("subscription.subscription") }), _jsx("p", { className: "text-sm text-gray-600", children: tx("subscription.review-your-current-package-renew-it-or-upgrade-to-restore") })] }), _jsx(Link, { href: "/dashboard", className: "inline-flex h-10 items-center rounded-md border border-gray-200 bg-white px-4 text-sm font-medium text-gray-700 hover:bg-gray-50", children: tx("navigation.back-to-dashboard") })] }), error && (_jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) })), notice && (_jsx(Alert, { children: _jsx(AlertDescription, { children: notice }) })), !canManage && (_jsx(Alert, { children: _jsx(AlertDescription, { children: tx("common.you-can-view-subscription-details-here-contact-a-school-administrator") }) })), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { className: "text-base", children: tx("subscription.current-subscription") }), _jsx(CardDescription, { children: tx("subscription.access-state-derived-from-your-plan-and-expiry-date") })] }), _jsx(CardContent, { children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading-2") })) : current ? (_jsxs("div", { className: "grid gap-4 sm:grid-cols-2 lg:grid-cols-4", children: [_jsxs("div", { children: [_jsx("p", { className: "text-xs uppercase text-gray-500", children: tx("subscription.plan") }), _jsx("p", { className: "mt-1 font-medium text-gray-900", children: current.plan || "-" })] }), _jsxs("div", { children: [_jsx("p", { className: "text-xs uppercase text-gray-500", children: tx("common.state") }), _jsx("div", { className: "mt-1", children: _jsx(Badge, { variant: isBlocked ? "destructive" : "secondary", children: current.state }) })] }), _jsxs("div", { children: [_jsx("p", { className: "text-xs uppercase text-gray-500", children: tx("subscription.expires") }), _jsx("p", { className: "mt-1 font-medium text-gray-900", children: formatDate(current.expires_at) })] }), _jsxs("div", { children: [_jsx("p", { className: "text-xs uppercase text-gray-500", children: tx("subscription.downloads") }), _jsx("p", { className: "mt-1 font-medium text-gray-900", children: current.allow_downloads === false
                                                ? tx("common.disabled-3")
                                                : tx("subscription.allowed") })] }), current.message && (_jsx("p", { className: "text-sm text-gray-600 sm:col-span-2 lg:col-span-4", children: current.message })), isBlocked && (_jsx("p", { className: "text-sm text-amber-700 sm:col-span-2 lg:col-span-4", children: tx("subscription.renew-or-upgrade-your-subscription-to-restore-downloads") }))] })) : (_jsx(Alert, { children: _jsx(AlertDescription, { children: tx("subscription.no-active-subscription-found-choose-a-plan-below-to-get") }) })) })] }), _jsxs("div", { children: [_jsx("h2", { className: "mb-3 text-lg font-semibold text-gray-900", children: tx("subscription.available-plans") }), plans.length === 0 ? (_jsx(Alert, { children: _jsx(AlertDescription, { children: tx("subscription.no-plans-are-available-yet") }) })) : (_jsx("div", { className: "grid gap-4 md:grid-cols-2 xl:grid-cols-3", children: plans.map((plan) => {
                            const selected = String(plan.id) === selectedPlanId;
                            return (_jsxs("button", { type: "button", onClick: () => setSelectedPlanId(String(plan.id)), disabled: !plan.is_active || !canManage, className: `rounded-xl border p-5 text-left transition-colors ${selected
                                    ? "border-blue-500 bg-blue-50 ring-2 ring-blue-200"
                                    : "border-gray-200 bg-white hover:border-blue-300"} disabled:cursor-not-allowed disabled:opacity-60`, children: [_jsxs("div", { className: "flex items-start justify-between gap-2", children: [_jsxs("div", { children: [_jsx("p", { className: "font-semibold text-gray-900", children: plan.name }), _jsx("p", { className: "text-xs text-gray-500", children: plan.code })] }), !plan.is_active && (_jsx(Badge, { variant: "secondary", children: tx("common.inactive") }))] }), _jsx("p", { className: "mt-3 text-xl font-bold text-gray-900", children: formatAmount(plan.price_xaf) }), _jsxs("p", { className: "mt-1 text-xs text-gray-500", children: [plan.billing_period, " \u00B7 ", plan.duration_days, " ", tx("subscription.days")] }), plan.description && (_jsx("p", { className: "mt-3 text-sm text-gray-600", children: plan.description }))] }, plan.id));
                        }) }))] }), _jsxs(Card, { children: [_jsxs(CardHeader, { children: [_jsx(CardTitle, { className: "text-base", children: tx("finance.payment") }), _jsx(CardDescription, { children: tx("subscription.choose-the-operation-and-how-you-want-to-pay") })] }), _jsxs(CardContent, { className: "space-y-5", children: [_jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { className: "space-y-1", children: [_jsx("label", { className: "text-sm font-medium text-gray-700", htmlFor: "subscription-action", children: tx("subscription.action") }), _jsxs("select", { id: "subscription-action", value: action, onChange: (event) => setAction(event.target.value), disabled: !canManage || submitting, className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm", children: [_jsx("option", { value: "NEW", children: tx("subscription.new-subscription") }), _jsx("option", { value: "RENEW", children: tx("subscription.renew") }), _jsx("option", { value: "UPGRADE", children: tx("subscription.change-package-upgrade") })] })] }), _jsxs("div", { className: "space-y-1", children: [_jsx("label", { className: "text-sm font-medium text-gray-700", htmlFor: "subscription-method", children: tx("subscription.payment-method") }), _jsxs("select", { id: "subscription-method", value: method, onChange: (event) => setMethod(event.target.value), disabled: !canManage || submitting, className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm", children: [_jsx("option", { value: "MOMO", children: "MoMo" }), _jsx("option", { value: "ORANGE", children: "Orange Money" }), _jsx("option", { value: "CASH", children: tx("finance.cash") }), _jsx("option", { value: "BANK", children: tx("finance.bank-transfer") })] })] })] }), selectedPlan && (_jsxs("p", { className: "text-sm text-gray-600", children: [tx("subscription.selected-plan"), ": ", selectedPlan.name, " \u00B7", " ", formatAmount(selectedPlan.price_xaf)] })), _jsxs("div", { className: "flex flex-wrap items-center gap-3", children: [_jsx(Button, { onClick: checkout, disabled: !canManage || submitting || !selectedPlan, children: submitting
                                            ? tx("subscription.starting")
                                            : tx("subscription.proceed-to-payment") }), paymentId && (_jsx("span", { className: "text-sm text-gray-500", children: tx("subscription.checking-payment-status") }))] })] })] }), payment && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("subscription.payment-status") }) }), _jsxs(CardContent, { className: "space-y-2 text-sm", children: [_jsxs("div", { className: "flex flex-wrap items-center gap-3", children: [_jsxs("span", { className: "text-gray-500", children: [tx("common.status"), ":"] }), _jsx(Badge, { variant: "outline", children: payment.status }), _jsxs("span", { className: "text-gray-500", children: [tx("common.reference"), ": ", payment.id] })] }), payment.message && _jsx("p", { className: "text-gray-700", children: payment.message }), payment.failure_reason && (_jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: payment.failure_reason }) })), payment.receipt_url && (_jsx("p", { children: _jsx("a", { href: payment.receipt_url, target: "_blank", rel: "noreferrer", className: "font-medium text-blue-600 hover:text-blue-500", children: tx("common.download-receipt") }) }))] })] }))] }));
}
