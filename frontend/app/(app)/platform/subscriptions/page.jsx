import { useCallback, useEffect, useMemo, useState } from "react";
import { Building2, Layers, PlusCircle, ShieldCheck } from "lucide-react";
import { api } from "@/lib/api/client";
import styles from "../../admin.module.css";
import { Pagination, usePagination } from "@/components/ui/pagination";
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
    const subscriptionPage = usePagination(subscriptions, 10);
    const [tab, setTab] = useState("subscriptions");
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
            setTab("catalogue");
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
    const tabs = [
        ["subscriptions", tr("Tenant subscriptions"), Building2, subscriptions.length],
        ["plan", editingPlan !== null ? tr("Edit plan") : tr("Create plan"), PlusCircle, null],
        ["catalogue", tr("Plan catalogue"), Layers, plans.length],
        ["policy", tr("Subscription policy"), ShieldCheck, null],
    ];
    const startNewPlan = () => {
        setPlanForm({ ...emptyPlan });
        setEditingPlan(null);
        setTab("plan");
    };
    const editPlan = (plan) => {
        setEditingPlan(plan.id);
        setPlanForm({
            code: plan.code,
            name: plan.name,
            description: plan.description ?? "",
            price_xaf: String(plan.price_xaf),
            billing_period: plan.billing_period,
            duration_days: String(plan.duration_days),
            is_active: plan.is_active,
            max_students: plan.max_students ? String(plan.max_students) : "",
            max_users: plan.max_users ? String(plan.max_users) : "",
            sort_order: String(plan.sort_order),
        });
        setTab("plan");
    };
    const field = (label, input, full = false) => (
        <div className={full ? `${styles.field} ${styles.fieldFull}` : styles.field}>
            <label>{label}</label>
            {input}
        </div>
    );
    const setPlan = (key) => (event) => setPlanForm({ ...planForm, [key]: event.target.value });

    return (
        <div className={styles.page}>
            <div className={styles.crumb}>EduSphere / Platform administration / Subscriptions &amp; Plans</div>
            <div className={styles.head}>
                <div>
                    <div className={`${styles.tag} ${styles.tagPlatform}`}>PLATFORM ADMIN VIEW · GLOBAL</div>
                    <h1>{tr("Subscriptions & Plans")}</h1>
                    <p>{tr("Manage tenant plans, subscription periods and platform access policy.")}</p>
                </div>
                <div className={styles.actions}>
                    <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={startNewPlan}>＋ {tr("New plan")}</button>
                    <button className={styles.btn} onClick={() => void load()}>{tr("Refresh")}</button>
                </div>
            </div>
            {message && <div className={styles.notice}>{message}</div>}
            {error && <div className={styles.error}>{error}</div>}
            {loading && <div className={styles.empty}>{tr("Loading subscription records…")}</div>}

            <div className={styles.stats}>
                {[
                    [tr("Subscriptions"), "▣", subscriptions.length],
                    [tr("Active"), "✓", stats.active],
                    [tr("Needs attention"), "⚠", stats.attention],
                    [tr("Plans"), "◇", stats.plans],
                ].map(([label, icon, value]) => (
                    <div key={label} className={styles.stat}>
                        <div className={styles.statTop}><span>{label}</span><span className={styles.statIcon}>{icon}</span></div>
                        <strong>{value}</strong>
                    </div>
                ))}
            </div>

            <div className="overflow-x-auto border-b border-gray-200">
                <div role="tablist" aria-label={tr("Subscriptions & Plans")} className="flex min-w-max gap-1">
                    {tabs.map(([key, label, Icon, count]) => {
                        const selected = tab === key;
                        return (
                            <button
                                key={key}
                                type="button"
                                role="tab"
                                id={`subscriptions-tab-${key}`}
                                aria-selected={selected}
                                aria-controls={`subscriptions-panel-${key}`}
                                onClick={() => setTab(key)}
                                className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${selected
                                    ? "border-primary text-primary"
                                    : "border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-800"}`}
                            >
                                <Icon className="h-4 w-4" aria-hidden="true" />
                                {label}
                                {count != null && !loading ? (
                                    <span className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${selected ? "bg-primary/10 text-primary" : "bg-gray-100 text-gray-600"}`}>{count}</span>
                                ) : null}
                            </button>
                        );
                    })}
                </div>
            </div>

            <div role="tabpanel" id="subscriptions-panel-subscriptions" aria-labelledby="subscriptions-tab-subscriptions" hidden={tab !== "subscriptions"}>
                <section className={styles.panel}>
                    <div className={styles.panelHead}>
                        <h3>{tr("Tenant subscriptions")}</h3>
                        <span className={`${styles.pill} ${styles.pillBlue}`}>{subscriptions.length} {tr("records")}</span>
                    </div>
                    <div className={styles.tableWrap}>
                        <table className={styles.table}>
                            <thead>
                                <tr>
                                    <th>{tr("Institution")}</th>
                                    <th>{tr("Plan")}</th>
                                    <th>{tr("Status")}</th>
                                    <th>{tr("Access")}</th>
                                    <th>{tr("Expires")}</th>
                                    <th>{tr("Actions")}</th>
                                </tr>
                            </thead>
                            <tbody>
                                {subscriptionPage.pageItems.map((item) => (
                                    <tr key={item.id}>
                                        <td><b>{item.school_name ?? `School #${item.school_id}`}</b></td>
                                        <td>{item.plan_name ?? "—"}</td>
                                        <td><span className={`${styles.pill} ${pillClass(item.status)}`}>{item.status}</span></td>
                                        <td><span className={`${styles.pill} ${pillClass(item.access_state ?? "")}`}>{item.access_state ?? "—"}</span></td>
                                        <td>{new Date(item.expires_at).toLocaleDateString()}</td>
                                        <td>
                                            {!inScope(item.school_id) ? (
                                                <button className={`${styles.btn} ${styles.btnSmall}`} onClick={() => workIn(item.school_id)}>{tr("Work in this institution")}</button>
                                            ) : (
                                                <button
                                                    className={`${styles.btn} ${styles.btnSmall}`}
                                                    onClick={() => {
                                                        setEditingSubscription(item.id);
                                                        setSubscriptionForm({ plan_id: item.plan_id, status: item.status, expires_at: item.expires_at.slice(0, 10) });
                                                    }}
                                                >
                                                    {tr("Adjust")}
                                                </button>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                                {editingSubscription !== null && (
                                    <tr>
                                        <td colSpan={6}>
                                            <div className={styles.formGrid}>
                                                {field(tr("Plan"), (
                                                    <select className={styles.input} value={subscriptionForm.plan_id} onChange={(event) => setSubscriptionForm({ ...subscriptionForm, plan_id: Number(event.target.value) })}>
                                                        {plans.map((plan) => <option key={plan.id} value={plan.id}>{plan.name}</option>)}
                                                    </select>
                                                ))}
                                                {field(tr("Status"), (
                                                    <select className={styles.input} value={subscriptionForm.status} onChange={(event) => setSubscriptionForm({ ...subscriptionForm, status: event.target.value })}>
                                                        <option>ACTIVE</option>
                                                        <option>CANCELLED</option>
                                                    </select>
                                                ))}
                                                {field(tr("Expires at"), (
                                                    <input className={styles.input} type="date" value={subscriptionForm.expires_at} onChange={(event) => setSubscriptionForm({ ...subscriptionForm, expires_at: event.target.value })} />
                                                ))}
                                            </div>
                                            <div className={styles.formActions}>
                                                <button className={styles.btn} onClick={() => setEditingSubscription(null)}>{tr("Cancel")}</button>
                                                <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={() => void saveSubscription(editingSubscription)}>{tr("Save changes")}</button>
                                            </div>
                                        </td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                    <Pagination {...subscriptionPage} />
                </section>
            </div>

            <div role="tabpanel" id="subscriptions-panel-plan" aria-labelledby="subscriptions-tab-plan" hidden={tab !== "plan"}>
                <section className={styles.panel}>
                    <div className={styles.panelHead}>
                        <h3>{editingPlan !== null ? tr("Edit plan") : tr("Create plan")}</h3>
                        <span className={`${styles.pill} ${styles.pillBlue}`}>{tr("Platform catalogue")}</span>
                    </div>
                    <div className={styles.formGrid}>
                        {field(tr("Code"), <input className={styles.input} value={planForm.code} disabled={editingPlan !== null} onChange={(event) => setPlanForm({ ...planForm, code: event.target.value.toUpperCase() })} />)}
                        {field(tr("Name"), <input className={styles.input} value={planForm.name} onChange={setPlan("name")} />)}
                        {field(tr("Price (XAF)"), <input className={styles.input} type="number" value={planForm.price_xaf} onChange={setPlan("price_xaf")} />)}
                        {field(tr("Billing period"), (
                            <select className={styles.input} value={planForm.billing_period} onChange={setPlan("billing_period")}>
                                <option>MONTHLY</option>
                                <option>QUARTERLY</option>
                                <option>ANNUAL</option>
                            </select>
                        ))}
                        {field(tr("Duration (days)"), <input className={styles.input} type="number" value={planForm.duration_days} onChange={setPlan("duration_days")} />)}
                        {field(tr("Sort order"), <input className={styles.input} type="number" value={planForm.sort_order} onChange={setPlan("sort_order")} />)}
                        {field(tr("Max students"), <input className={styles.input} type="number" value={planForm.max_students} onChange={setPlan("max_students")} />)}
                        {field(tr("Max users"), <input className={styles.input} type="number" value={planForm.max_users} onChange={setPlan("max_users")} />)}
                        {field(tr("Description"), <textarea className={styles.input} value={planForm.description} onChange={setPlan("description")} />, true)}
                        <div className={`${styles.field} ${styles.fieldFull}`}>
                            <label>
                                <input type="checkbox" checked={planForm.is_active} onChange={(event) => setPlanForm({ ...planForm, is_active: event.target.checked })} /> {tr("Active")}
                            </label>
                        </div>
                    </div>
                    <div className={styles.formActions}>
                        {editingPlan !== null && (
                            <button className={styles.btn} onClick={() => { setEditingPlan(null); setPlanForm({ ...emptyPlan }); setTab("catalogue"); }}>{tr("Cancel")}</button>
                        )}
                        <button className={`${styles.btn} ${styles.btnPrimary}`} onClick={() => void savePlan()}>
                            {editingPlan !== null ? tr("Save plan") : tr("Create plan")}
                        </button>
                    </div>
                </section>
            </div>

            <div role="tabpanel" id="subscriptions-panel-catalogue" aria-labelledby="subscriptions-tab-catalogue" hidden={tab !== "catalogue"}>
                <section className={styles.panel}>
                    <div className={styles.panelHead}>
                        <h3>{tr("Plan catalogue")}</h3>
                        <span className={`${styles.pill} ${styles.pillBlue}`}>{plans.length} {tr("plans")}</span>
                    </div>
                    <div className={styles.tableWrap}>
                        <table className={styles.table}>
                            <thead>
                                <tr>
                                    <th>{tr("Code")}</th>
                                    <th>{tr("Name")}</th>
                                    <th>{tr("Price")}</th>
                                    <th>{tr("Period")}</th>
                                    <th>{tr("Status")}</th>
                                    <th>{tr("Actions")}</th>
                                </tr>
                            </thead>
                            <tbody>
                                {plans.map((plan) => (
                                    <tr key={plan.id}>
                                        <td><b>{plan.code}</b></td>
                                        <td>{plan.name}</td>
                                        <td>{plan.price_xaf.toLocaleString()} XAF</td>
                                        <td>{plan.billing_period} · {plan.duration_days}d</td>
                                        <td>
                                            <span className={`${styles.pill} ${pillClass(plan.is_active ? "ACTIVE" : "DISABLED")}`}>{plan.is_active ? "ACTIVE" : "DISABLED"}</span>
                                        </td>
                                        <td>
                                            <button className={`${styles.btn} ${styles.btnSmall}`} onClick={() => editPlan(plan)}>{tr("Edit")}</button>
                                            {deletePlanId === plan.id ? (
                                                <button
                                                    className={`${styles.btn} ${styles.btnSmall} ${styles.btnDanger}`}
                                                    disabled={Boolean(tenant)}
                                                    onClick={async () => {
                                                        await api.delete(`/platform/subscription-plans/${plan.id}`);
                                                        setDeletePlanId(null);
                                                        await load();
                                                    }}
                                                >
                                                    {tr("Confirm")}
                                                </button>
                                            ) : (
                                                <button className={`${styles.btn} ${styles.btnSmall} ${styles.btnDanger}`} onClick={() => setDeletePlanId(plan.id)}>{tr("Delete")}</button>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </section>
            </div>

            <div role="tabpanel" id="subscriptions-panel-policy" aria-labelledby="subscriptions-tab-policy" hidden={tab !== "policy"}>
                <section className={styles.panel}>
                    <div className={styles.panelHead}>
                        <h3>{tr("Subscription policy")}</h3>
                        <span className={`${styles.pill} ${styles.pillBlue}`}>{tr("Environment-controlled")}</span>
                    </div>
                    {policy ? (
                        <div className={styles.featureList}>
                            <div className={styles.feature}><div><b>{tr("Grace period")}</b><small>{policy.grace_days} {tr("days after expiry")}</small></div></div>
                            <div className={styles.feature}><div><b>{tr("Reminder lead days")}</b><small>{policy.reminder_lead_days.join(", ") || tr("None")} {tr("days")}</small></div></div>
                            <div className={styles.feature}><div><b>{tr("Reminders")}</b><small>{policy.reminders_enabled ? tr("Enabled") : tr("Disabled")} · {tr("every")} {policy.reminder_check_hours}h</small></div></div>
                            <div className={styles.feature}><div><b>{tr("Support email")}</b><small>{policy.support_email}</small></div></div>
                        </div>
                    ) : (
                        <div className={styles.empty}>{tr("The subscription policy could not be loaded.")}</div>
                    )}
                </section>
            </div>
        </div>
    );
}
