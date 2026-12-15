import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import styles from "../../admin.module.css";
import { useI18n } from "@/components/providers/i18n-provider";
import { enterTenantScope, exitTenantScope, usePlatformScope } from "@/lib/platform-scope";
const emptyPlan = {
    code: "",
    name: "",
    description: "",
    price_xaf: "",
    billing_period: "MONTHLY",
    duration_days: "30",
    is_active: true,
    max_students: "",
    max_users: "",
    sort_order: "0",
};
const pillClass = (value) => /ACTIVE|HEALTHY/i.test(value) ? styles.pillGreen
    : /EXPIRING|PENDING/i.test(value) ? styles.pillAmber
        : /EXPIRED|CANCELLED|DISABLED/i.test(value) ? styles.pillRed
            : styles.pillBlue;
export default function PlatformSubscriptionsPage() {
    const [plans, setPlans] = useState([]);
    const [subscriptions, setSubscriptions] = useState([]);
    const [policy, setPolicy] = useState(null);
    const [planForm, setPlanForm] = useState({ ...emptyPlan });
    const [editingPlan, setEditingPlan] = useState(null);
    const [editingSubscription, setEditingSubscription] = useState(null);
    const [subscriptionForm, setSubscriptionForm] = useState({ plan_id: 0, status: "ACTIVE", expires_at: "" });
    const [deletePlanId, setDeletePlanId] = useState(null);
    const [message, setMessage] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(true);
    const { tr } = useI18n();
    // Plans apply to every tenant (read-only while one is selected); a
    // tenant's subscription is adjusted only while working in its scope.
    const tenant = usePlatformScope((state) => state.tenant);
    const inScope = (schoolId) => Boolean(tenant) && String(tenant.school_id) === String(schoolId);
    const workIn = async (schoolId) => {
        setError(null);
        try {
            if (tenant)
                await exitTenantScope();
            await enterTenantScope(schoolId);
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not change the scope");
        }
    };
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const [planRows, subscriptionRows, policyRow] = await Promise.all([
                api.get("/platform/subscription-plans?include_inactive=true"),
                api.get("/platform/subscriptions"),
                api.get("/platform/subscription-policy"),
            ]);
            setPlans(planRows);
            setSubscriptions(subscriptionRows);
            setPolicy(policyRow);
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not load subscriptions");
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => { void load(); }, [load]);
    const stats = useMemo(() => {
        const horizon = Date.now() + 7 * 24 * 60 * 60 * 1000;
        return {
            active: subscriptions.filter((item) => item.status === "ACTIVE").length,
            attention: subscriptions.filter((item) => item.status === "ACTIVE" && new Date(item.expires_at).getTime() <= horizon).length,
            plans: plans.length,
        };
    }, [plans, subscriptions]);
    const savePlan = async () => {
        setMessage(null);
        setError(null);
        if (tenant) {
            setError(tr("Plans apply to every institution. Exit scope to change them."));
            return;
        }
        const body = {
            code: planForm.code,
            name: planForm.name,
            description: planForm.description || null,
            price_xaf: Number(planForm.price_xaf),
            billing_period: planForm.billing_period,
            duration_days: Number(planForm.duration_days),
            is_active: planForm.is_active,
            max_students: planForm.max_students ? Number(planForm.max_students) : null,
            max_users: planForm.max_users ? Number(planForm.max_users) : null,
            sort_order: Number(planForm.sort_order),
        };
        try {
            if (editingPlan !== null)
                await api.patch(`/platform/subscription-plans/${editingPlan}`, body);
            else
                await api.post("/platform/subscription-plans", body);
            setPlanForm({ ...emptyPlan });
            setEditingPlan(null);
            setMessage(editingPlan !== null ? "Plan updated." : "Plan created.");
            await load();
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not save plan");
        }
    };
    const saveSubscription = async (id) => {
        setMessage(null);
        setError(null);
        try {
            await api.patch(`/platform/subscriptions/${id}`, {
                plan_id: Number(subscriptionForm.plan_id),
                status: subscriptionForm.status,
                expires_at: subscriptionForm.expires_at ? new Date(subscriptionForm.expires_at).toISOString() : undefined,
            });
            setEditingSubscription(null);
            setMessage("Subscription updated.");
            await load();
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not update subscription");
        }
    };
    return (_jsxs("div", { className: styles.page, children: [_jsx("div", { className: styles.crumb, children: "EduSphere / Platform administration / Subscriptions & Plans" }), _jsxs("div", { className: styles.head, children: [_jsxs("div", { children: [_jsx("div", { className: `${styles.tag} ${styles.tagPlatform}`, children: "PLATFORM ADMIN VIEW \u00B7 GLOBAL" }), _jsx("h1", { children: "Subscriptions & Plans" }), _jsx("p", { children: "Manage tenant plans, subscription periods and platform access policy." })] }), _jsxs("div", { className: styles.actions, children: [_jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => { setPlanForm({ ...emptyPlan }); setEditingPlan(null); }, children: "\uFF0B New plan" }), _jsx("button", { className: styles.btn, onClick: () => void load(), children: "Refresh" })] })] }), message && _jsx("div", { className: styles.notice, children: message }), error && _jsx("div", { className: styles.error, children: error }), loading && _jsx("div", { className: styles.empty, children: "Loading subscription records\u2026" }), _jsxs("div", { className: styles.stats, children: [_jsxs("div", { className: styles.stat, children: [_jsxs("div", { className: styles.statTop, children: [_jsx("span", { children: "Subscriptions" }), _jsx("span", { className: styles.statIcon, children: "\u25A3" })] }), _jsx("strong", { children: subscriptions.length })] }), _jsxs("div", { className: styles.stat, children: [_jsxs("div", { className: styles.statTop, children: [_jsx("span", { children: "Active" }), _jsx("span", { className: styles.statIcon, children: "\u2713" })] }), _jsx("strong", { children: stats.active })] }), _jsxs("div", { className: styles.stat, children: [_jsxs("div", { className: styles.statTop, children: [_jsx("span", { children: "Needs attention" }), _jsx("span", { className: styles.statIcon, children: "\u26A0" })] }), _jsx("strong", { children: stats.attention })] }), _jsxs("div", { className: styles.stat, children: [_jsxs("div", { className: styles.statTop, children: [_jsx("span", { children: "Plans" }), _jsx("span", { className: styles.statIcon, children: "\u25C7" })] }), _jsx("strong", { children: stats.plans })] })] }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: "Tenant subscriptions" }), _jsxs("span", { className: `${styles.pill} ${styles.pillBlue}`, children: [subscriptions.length, " records"] })] }), _jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: "Institution" }), _jsx("th", { children: "Plan" }), _jsx("th", { children: "Status" }), _jsx("th", { children: "Access" }), _jsx("th", { children: "Expires" }), _jsx("th", { children: "Actions" })] }) }), _jsxs("tbody", { children: [subscriptions.map((item) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: item.school_name ?? `School #${item.school_id}` }) }), _jsx("td", { children: item.plan_name ?? "—" }), _jsx("td", { children: _jsx("span", { className: `${styles.pill} ${pillClass(item.status)}`, children: item.status }) }), _jsx("td", { children: _jsx("span", { className: `${styles.pill} ${pillClass(item.access_state ?? "")}`, children: item.access_state ?? "—" }) }), _jsx("td", { children: new Date(item.expires_at).toLocaleDateString() }), _jsx("td", { children: !inScope(item.school_id) ? _jsx("button", { className: `${styles.btn} ${styles.btnSmall}`, onClick: () => workIn(item.school_id), children: tr("Work in this institution") }) : _jsx("button", { className: `${styles.btn} ${styles.btnSmall}`, onClick: () => {
                                                            setEditingSubscription(item.id);
                                                            setSubscriptionForm({ plan_id: item.plan_id, status: item.status, expires_at: item.expires_at.slice(0, 10) });
                                                        }, children: "Adjust" }) })] }, item.id))), editingSubscription !== null && (_jsx("tr", { children: _jsxs("td", { colSpan: 6, children: [_jsxs("div", { className: styles.formGrid, children: [_jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Plan" }), _jsx("select", { className: styles.input, value: subscriptionForm.plan_id, onChange: (event) => setSubscriptionForm({ ...subscriptionForm, plan_id: Number(event.target.value) }), children: plans.map((plan) => _jsx("option", { value: plan.id, children: plan.name }, plan.id)) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Status" }), _jsxs("select", { className: styles.input, value: subscriptionForm.status, onChange: (event) => setSubscriptionForm({ ...subscriptionForm, status: event.target.value }), children: [_jsx("option", { children: "ACTIVE" }), _jsx("option", { children: "CANCELLED" })] })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Expires at" }), _jsx("input", { className: styles.input, type: "date", value: subscriptionForm.expires_at, onChange: (event) => setSubscriptionForm({ ...subscriptionForm, expires_at: event.target.value }) })] })] }), _jsxs("div", { className: styles.formActions, children: [_jsx("button", { className: styles.btn, onClick: () => setEditingSubscription(null), children: "Cancel" }), _jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => void saveSubscription(editingSubscription), children: "Save changes" })] })] }) }))] })] }) })] }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: editingPlan !== null ? "Edit plan" : "Create plan" }), _jsx("span", { className: `${styles.pill} ${styles.pillBlue}`, children: "Platform catalogue" })] }), _jsxs("div", { className: styles.formGrid, children: [_jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Code" }), _jsx("input", { className: styles.input, value: planForm.code, disabled: editingPlan !== null, onChange: (event) => setPlanForm({ ...planForm, code: event.target.value.toUpperCase() }) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Name" }), _jsx("input", { className: styles.input, value: planForm.name, onChange: (event) => setPlanForm({ ...planForm, name: event.target.value }) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Price (XAF)" }), _jsx("input", { className: styles.input, type: "number", value: planForm.price_xaf, onChange: (event) => setPlanForm({ ...planForm, price_xaf: event.target.value }) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Billing period" }), _jsxs("select", { className: styles.input, value: planForm.billing_period, onChange: (event) => setPlanForm({ ...planForm, billing_period: event.target.value }), children: [_jsx("option", { children: "MONTHLY" }), _jsx("option", { children: "QUARTERLY" }), _jsx("option", { children: "ANNUAL" })] })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Duration (days)" }), _jsx("input", { className: styles.input, type: "number", value: planForm.duration_days, onChange: (event) => setPlanForm({ ...planForm, duration_days: event.target.value }) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Sort order" }), _jsx("input", { className: styles.input, type: "number", value: planForm.sort_order, onChange: (event) => setPlanForm({ ...planForm, sort_order: event.target.value }) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Max students" }), _jsx("input", { className: styles.input, type: "number", value: planForm.max_students, onChange: (event) => setPlanForm({ ...planForm, max_students: event.target.value }) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Max users" }), _jsx("input", { className: styles.input, type: "number", value: planForm.max_users, onChange: (event) => setPlanForm({ ...planForm, max_users: event.target.value }) })] }), _jsxs("div", { className: `${styles.field} ${styles.fieldFull}`, children: [_jsx("label", { children: "Description" }), _jsx("textarea", { className: styles.input, value: planForm.description, onChange: (event) => setPlanForm({ ...planForm, description: event.target.value }) })] }), _jsx("div", { className: `${styles.field} ${styles.fieldFull}`, children: _jsxs("label", { children: [_jsx("input", { type: "checkbox", checked: planForm.is_active, onChange: (event) => setPlanForm({ ...planForm, is_active: event.target.checked }) }), " Active"] }) })] }), _jsxs("div", { className: styles.formActions, children: [editingPlan !== null && _jsx("button", { className: styles.btn, onClick: () => { setEditingPlan(null); setPlanForm({ ...emptyPlan }); }, children: "Cancel" }), _jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => void savePlan(), children: editingPlan !== null ? "Save plan" : "Create plan" })] })] }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: "Plan catalogue" }), _jsxs("span", { className: `${styles.pill} ${styles.pillBlue}`, children: [plans.length, " plans"] })] }), _jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: "Code" }), _jsx("th", { children: "Name" }), _jsx("th", { children: "Price" }), _jsx("th", { children: "Period" }), _jsx("th", { children: "Status" }), _jsx("th", { children: "Actions" })] }) }), _jsx("tbody", { children: plans.map((plan) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: plan.code }) }), _jsx("td", { children: plan.name }), _jsxs("td", { children: [plan.price_xaf.toLocaleString(), " XAF"] }), _jsxs("td", { children: [plan.billing_period, " \u00B7 ", plan.duration_days, "d"] }), _jsx("td", { children: _jsx("span", { className: `${styles.pill} ${pillClass(plan.is_active ? "ACTIVE" : "DISABLED")}`, children: plan.is_active ? "ACTIVE" : "DISABLED" }) }), _jsxs("td", { children: [_jsx("button", { className: `${styles.btn} ${styles.btnSmall}`, onClick: () => {
                                                            setEditingPlan(plan.id);
                                                            setPlanForm({ code: plan.code, name: plan.name, description: plan.description ?? "", price_xaf: String(plan.price_xaf), billing_period: plan.billing_period, duration_days: String(plan.duration_days), is_active: plan.is_active, max_students: plan.max_students ? String(plan.max_students) : "", max_users: plan.max_users ? String(plan.max_users) : "", sort_order: String(plan.sort_order) });
                                                        }, children: "Edit" }), deletePlanId === plan.id ? (_jsx("button", { className: `${styles.btn} ${styles.btnSmall} ${styles.btnDanger}`, disabled: Boolean(tenant), onClick: async () => { await api.delete(`/platform/subscription-plans/${plan.id}`); setDeletePlanId(null); await load(); }, children: "Confirm" })) : (_jsx("button", { className: `${styles.btn} ${styles.btnSmall} ${styles.btnDanger}`, onClick: () => setDeletePlanId(plan.id), children: "Delete" }))] })] }, plan.id))) })] }) })] }), policy && (_jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: "Subscription policy" }), _jsx("span", { className: `${styles.pill} ${styles.pillBlue}`, children: "Environment-controlled" })] }), _jsxs("div", { className: styles.featureList, children: [_jsx("div", { className: styles.feature, children: _jsxs("div", { children: [_jsx("b", { children: "Grace period" }), _jsxs("small", { children: [policy.grace_days, " days after expiry"] })] }) }), _jsx("div", { className: styles.feature, children: _jsxs("div", { children: [_jsx("b", { children: "Reminder lead days" }), _jsxs("small", { children: [policy.reminder_lead_days.join(", ") || "None", " days"] })] }) }), _jsx("div", { className: styles.feature, children: _jsxs("div", { children: [_jsx("b", { children: "Reminders" }), _jsxs("small", { children: [policy.reminders_enabled ? "Enabled" : "Disabled", " \u00B7 every ", policy.reminder_check_hours, "h"] })] }) }), _jsx("div", { className: styles.feature, children: _jsxs("div", { children: [_jsx("b", { children: "Support email" }), _jsx("small", { children: policy.support_email })] }) })] })] }))] }));
}
