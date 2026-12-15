/**
 * Features, two views:
 *  - an institution selected in the top bar: switch each feature on or off for
 *    that institution only (recorded against it), plus its recent changes;
 *  - no institution selected: platform-wide policy per module (ceiling, default
 *    for new institutions, whether institutions may toggle it).
 */
import { Fragment, useEffect, useMemo, useState } from "react";
import { Building2, ChevronDown, ChevronRight, Globe, History, Lock, RefreshCw, Search } from "lucide-react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { usePlatformScope } from "@/lib/platform-scope";
import { Button } from "@/components/ui/button";
import { Notice, Toggle, inputClass } from "@/components/institution/profile-kit";
import { Pagination, usePagination } from "@/components/ui/pagination";

const ACTION_LABELS = {
    PLATFORM_TENANT_FEATURE_UPDATE: "Feature changed",
    PLATFORM_SCOPE_ENTER: "Platform administrator entered",
    PLATFORM_SCOPE_EXIT: "Platform administrator left",
    PLATFORM_INSTITUTION_UPDATE: "Institution details changed",
    PLATFORM_INSTITUTION_ACTIVATE: "Institution activated",
    PLATFORM_INSTITUTION_DEACTIVATE: "Institution deactivated",
    PLATFORM_INSTITUTION_LOGO_UPDATE: "Logo changed",
    PLATFORM_INSTITUTION_LOGO_REMOVE: "Logo removed",
    PLATFORM_INSTITUTION_CODE_UPDATE: "Institution code changed",
    PLATFORM_SUBSCRIPTION_UPDATE: "Subscription changed",
    PLATFORM_SUBSCRIPTION_PAYMENT_CONFIRM: "Subscription payment confirmed",
    PLATFORM_SUBSCRIPTION_PAYMENT_FAIL: "Subscription payment marked failed",
};

const MODE_STYLES = {
    AVAILABLE: { label: "Available", tone: "bg-sky-50 text-sky-700 ring-sky-600/20" },
    FORCED_ON: { label: "Forced on", tone: "bg-indigo-50 text-indigo-700 ring-indigo-600/20" },
    DISABLED: { label: "Disabled", tone: "bg-red-50 text-red-700 ring-red-600/20" },
};

function Pill({ tone, children }) {
    return (
        <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${tone}`}>
            {children}
        </span>
    );
}

function ModePill({ mode }) {
    const { tr } = useI18n();
    const style = MODE_STYLES[mode];
    if (!style)
        return <Pill tone="bg-slate-100 text-slate-600 ring-slate-500/20">{tr("No policy")}</Pill>;
    return <Pill tone={style.tone}>{tr(style.label)}</Pill>;
}

function OnOffPill({ enabled }) {
    const { tr } = useI18n();
    return enabled
        ? <Pill tone="bg-emerald-50 text-emerald-700 ring-emerald-600/20"><span className="h-1.5 w-1.5 rounded-full bg-current" />{tr("On")}</Pill>
        : <Pill tone="bg-slate-100 text-slate-600 ring-slate-500/20"><span className="h-1.5 w-1.5 rounded-full bg-current" />{tr("Off")}</Pill>;
}

function Stat({ label, value, tone = "text-slate-900" }) {
    return (
        <div className="rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
            <div className={`mt-1 text-2xl font-bold ${tone}`}>{value}</div>
        </div>
    );
}

function PageHeader({ icon: Icon, iconTone, eyebrow, title, subtitle, actions }) {
    return (
        <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-4">
                <span className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${iconTone}`}>
                    <Icon className="h-6 w-6" aria-hidden="true" />
                </span>
                <div>
                    <div className="text-xs font-semibold uppercase tracking-widest text-slate-500">{eyebrow}</div>
                    <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
                    <p className="mt-1 max-w-2xl text-sm text-slate-600">{subtitle}</p>
                </div>
            </div>
            {actions ? <div className="flex gap-2">{actions}</div> : null}
        </div>
    );
}

function SearchBox({ value, onChange, placeholder }) {
    return (
        <div className="relative w-full sm:max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
            <input value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className={`${inputClass} pl-9`} />
        </div>
    );
}

function FilterTabs({ value, onChange, options }) {
    return (
        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5" role="group">
            {options.map(([key, label, count]) => (
                <button
                    key={key}
                    type="button"
                    onClick={() => onChange(key)}
                    aria-pressed={value === key}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${value === key ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"}`}
                >
                    {label}{count != null ? <span className="ml-1 text-slate-400">{count}</span> : null}
                </button>
            ))}
        </div>
    );
}

const th = "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500";
const td = "px-4 py-3 align-middle";

// --- One institution -----------------------------------------------------------------

function describeChange(row, tr) {
    const value = row.new_value || {};
    if (row.action === "PLATFORM_TENANT_FEATURE_UPDATE")
        return `${value.feature}: ${value.enabled ? tr("On") : tr("Off")}`;
    return Object.entries(value)
        .filter(([key]) => key !== "by_platform")
        .map(([key, item]) => `${key}: ${typeof item === "object" ? JSON.stringify(item) : item}`)
        .join(", ");
}

/** Why a feature cannot be switched, or null when it can. */
function lockReason(feature, byCode, tr) {
    if (feature.enabled ? feature.can_disable : feature.can_enable)
        return null;
    if (feature.global_mode === "FORCED_ON")
        return tr("Forced on by the platform");
    if (feature.global_mode === "DISABLED")
        return tr("Disabled on the platform");
    const missing = (feature.depends_on || []).filter((code) => !byCode.get(code)?.enabled);
    if (!feature.enabled && missing.length)
        return `${tr("Turn on first")}: ${missing.map((code) => byCode.get(code)?.name || code).join(", ")}`;
    return tr("Locked by platform policy");
}

function TenantFeatures({ tenant }) {
    const { tr } = useI18n();
    const [features, setFeatures] = useState(null);
    const [history, setHistory] = useState([]);
    const [reason, setReason] = useState("");
    const [query, setQuery] = useState("");
    const [filter, setFilter] = useState("all");
    const [busyId, setBusyId] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const load = async () => {
        try {
            const [data, log] = await Promise.all([
                api.get("/platform/scope/features"),
                api.get("/platform/scope/history?limit=100"),
            ]);
            setFeatures(data.features || []);
            setHistory(log || []);
            setError(null);
        }
        catch (e) {
            setError(e.message || tr("Unable to load features"));
            setFeatures((current) => current || []);
        }
    };
    useEffect(() => {
        setFeatures(null);
        setHistory([]);
        setMessage(null);
        load();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [tenant.school_id]);

    const toggle = async (feature) => {
        setBusyId(feature.id);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/platform/scope/features/${feature.id}`, { enabled: !feature.enabled, reason: reason.trim() || null });
            setMessage(`${tr(feature.name)}: ${!feature.enabled ? tr("On") : tr("Off")} — ${tenant.name}`);
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to save"));
        }
        finally {
            setBusyId(null);
        }
    };

    const list = features || [];
    const byCode = useMemo(() => new Map(list.map((feature) => [feature.code, feature])), [list]);
    const counts = useMemo(() => ({
        all: list.length,
        on: list.filter((f) => f.enabled).length,
        off: list.filter((f) => !f.enabled).length,
        locked: list.filter((f) => !(f.enabled ? f.can_disable : f.can_enable)).length,
    }), [list]);

    const groups = useMemo(() => {
        const text = query.trim().toLowerCase();
        const map = new Map();
        for (const feature of list) {
            if (filter === "on" && !feature.enabled)
                continue;
            if (filter === "off" && feature.enabled)
                continue;
            if (text && !`${feature.name} ${feature.code} ${feature.module_name || ""} ${feature.description || ""}`.toLowerCase().includes(text))
                continue;
            const key = feature.module_name || tr("Other");
            if (!map.has(key))
                map.set(key, []);
            map.get(key).push(feature);
        }
        return [...map.entries()];
    }, [list, query, filter, tr]);

    const historyPage = usePagination(history, 10);

    return (
        <div className="mx-auto max-w-7xl space-y-6 pb-8">
            <PageHeader
                icon={Building2}
                iconTone="bg-amber-100 text-amber-700"
                eyebrow={`${tr("Features")} · ${tr("Institution")}`}
                title={tenant.name}
                subtitle={tr("What you switch here affects this institution only and is recorded against it.")}
                actions={<Button type="button" variant="outline" size="sm" onClick={load}><RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />{tr("Refresh")}</Button>}
            />

            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <Stat label={tr("Features")} value={counts.all} />
                <Stat label={tr("On")} value={counts.on} tone="text-emerald-600" />
                <Stat label={tr("Off")} value={counts.off} tone="text-slate-500" />
                <Stat label={tr("Locked")} value={counts.locked} tone="text-amber-600" />
            </div>

            <Notice>{error}</Notice>
            <Notice tone="success">{message}</Notice>

            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
                    <div className="flex flex-wrap items-center gap-3">
                        <SearchBox value={query} onChange={setQuery} placeholder={tr("Search features")} />
                        <FilterTabs
                            value={filter}
                            onChange={setFilter}
                            options={[["all", tr("All"), counts.all], ["on", tr("On"), counts.on], ["off", tr("Off"), counts.off]]}
                        />
                    </div>
                    <input
                        value={reason}
                        maxLength={500}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder={tr("Reason for the change (optional, saved in the log)")}
                        className={`${inputClass} sm:max-w-sm`}
                    />
                </div>
                <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50">
                            <tr>
                                <th className={th}>{tr("Feature")}</th>
                                <th className={th}>{tr("Code")}</th>
                                <th className={th}>{tr("Platform policy")}</th>
                                <th className={th}>{tr("Requires")}</th>
                                <th className={th}>{tr("Status")}</th>
                                <th className={`${th} text-right`}>{tr("On / Off")}</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {features === null ? (
                                [0, 1, 2, 3, 4].map((n) => (
                                    <tr key={n}><td colSpan={6} className="px-4 py-3"><div className="h-6 animate-pulse rounded bg-slate-100" /></td></tr>
                                ))
                            ) : groups.length === 0 ? (
                                <tr><td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">{tr("No features match.")}</td></tr>
                            ) : groups.map(([moduleName, rows]) => (
                                <Fragment key={moduleName}>
                                    <tr className="bg-slate-50/70">
                                        <td colSpan={6} className="px-4 py-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
                                            {tr(moduleName)} <span className="ml-1 font-normal text-slate-400">{rows.length}</span>
                                        </td>
                                    </tr>
                                    {rows.map((feature) => {
                                        const locked = lockReason(feature, byCode, tr);
                                        return (
                                            <tr key={feature.id} className="hover:bg-slate-50/60">
                                                <td className={td}>
                                                    <div className={`font-medium text-slate-900 ${feature.parent_feature_id ? "pl-4" : ""}`}>{tr(feature.name)}</div>
                                                    {feature.description ? <div className={`max-w-md truncate text-xs text-slate-500 ${feature.parent_feature_id ? "pl-4" : ""}`} title={feature.description}>{feature.description}</div> : null}
                                                </td>
                                                <td className={td}><code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600">{feature.code}</code></td>
                                                <td className={td}>
                                                    <div className="flex flex-wrap items-center gap-1.5">
                                                        <ModePill mode={feature.global_mode} />
                                                        {feature.allow_tenant_toggle === false ? <Pill tone="bg-slate-100 text-slate-600 ring-slate-500/20">{tr("Tenant cannot change")}</Pill> : null}
                                                    </div>
                                                </td>
                                                <td className={td}>
                                                    {feature.depends_on?.length ? (
                                                        <div className="flex flex-wrap gap-1">
                                                            {feature.depends_on.map((code) => {
                                                                const dep = byCode.get(code);
                                                                return (
                                                                    <span key={code} className={`rounded px-1.5 py-0.5 text-xs ${dep?.enabled ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                                                                        {dep ? tr(dep.name) : code}
                                                                    </span>
                                                                );
                                                            })}
                                                        </div>
                                                    ) : <span className="text-xs text-slate-400">—</span>}
                                                </td>
                                                <td className={td}><OnOffPill enabled={feature.enabled} /></td>
                                                <td className={`${td} text-right`}>
                                                    <div className="flex items-center justify-end gap-2">
                                                        {locked ? <span title={locked} className="text-amber-600"><Lock className="h-4 w-4" aria-label={locked} /></span> : null}
                                                        <Toggle
                                                            checked={feature.enabled}
                                                            disabled={Boolean(locked) || busyId === feature.id}
                                                            onChange={() => toggle(feature)}
                                                            label={`${tr(feature.name)}: ${feature.enabled ? tr("Turn off") : tr("Turn on")}`}
                                                        />
                                                    </div>
                                                    {locked ? <div className="mt-1 text-right text-[11px] text-amber-700">{locked}</div> : null}
                                                </td>
                                            </tr>
                                        );
                                    })}
                                </Fragment>
                            ))}
                        </tbody>
                    </table>
                </div>
            </section>

            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex items-center gap-2 border-b border-slate-200 px-4 py-3">
                    <History className="h-4 w-4 text-slate-500" aria-hidden="true" />
                    <h2 className="text-sm font-semibold text-slate-900">{tr("Recent changes for this institution")}</h2>
                </div>
                <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50">
                            <tr>
                                <th className={th}>{tr("When")}</th>
                                <th className={th}>{tr("Action")}</th>
                                <th className={th}>{tr("Details")}</th>
                                <th className={th}>{tr("Reason")}</th>
                                <th className={th}>{tr("By")}</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {history.length === 0 ? (
                                <tr><td colSpan={5} className="px-4 py-8 text-center text-sm text-slate-500">{tr("No changes yet.")}</td></tr>
                            ) : historyPage.pageItems.map((row) => (
                                <tr key={row.id}>
                                    <td className={`${td} whitespace-nowrap text-xs text-slate-500`}>{row.created_at ? new Date(row.created_at).toLocaleString() : ""}</td>
                                    <td className={`${td} font-medium text-slate-900`}>{tr(ACTION_LABELS[row.action] || row.action)}</td>
                                    <td className={`${td} max-w-sm truncate text-slate-600`} title={describeChange(row, tr)}>{describeChange(row, tr) || "—"}</td>
                                    <td className={`${td} max-w-xs truncate text-slate-500`} title={row.reason || ""}>{row.reason || "—"}</td>
                                    <td className={`${td} whitespace-nowrap text-slate-700`}>{row.actor_name || "—"}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
                {history.length > 0 ? <div className="border-t border-slate-100 px-3"><Pagination {...historyPage} /></div> : null}
            </section>
        </div>
    );
}

// --- Platform-wide ------------------------------------------------------------------

function policyForm(item) {
    return {
        global_mode: item.global_mode || "AVAILABLE",
        default_tenant_enabled: item.default_tenant_enabled ?? true,
        allow_tenant_toggle: item.allow_tenant_toggle ?? true,
        restriction_reason: item.restriction_reason || "",
    };
}

function PolicyEditor({ item, onSaved }) {
    const { tr } = useI18n();
    const [form, setForm] = useState(() => policyForm(item));
    const [impact, setImpact] = useState(null);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const set = (key, value) => setForm((current) => ({ ...current, [key]: value }));

    const save = async () => {
        setSaving(true);
        setError(null);
        try {
            await api.put(`/platform/features/${item.feature_id}/policy`, {
                ...form,
                restriction_reason: form.restriction_reason.trim() || null,
                version: item.policy_version,
            });
            onSaved(`${item.name}: ${tr("policy saved.")}`);
        }
        catch (e) {
            setError(e.message || tr("Unable to save module policy"));
        }
        finally {
            setSaving(false);
        }
    };

    const checkImpact = async () => {
        setError(null);
        try {
            setImpact(await api.get(`/platform/features/${item.feature_id}/impact`));
        }
        catch (e) {
            setError(e.message || tr("Unable to load feature impact"));
        }
    };

    return (
        <div className="grid gap-5 bg-slate-50/80 px-6 py-5 lg:grid-cols-3">
            <div className="space-y-1.5">
                <label htmlFor={`mode-${item.id}`} className="block text-sm font-medium text-slate-700">{tr("Global mode")}</label>
                <select id={`mode-${item.id}`} className={inputClass} value={form.global_mode} onChange={(e) => set("global_mode", e.target.value)}>
                    <option value="AVAILABLE">{tr("Available")}</option>
                    <option value="FORCED_ON">{tr("Forced on")}</option>
                    <option value="DISABLED">{tr("Disabled")}</option>
                </select>
                <p className="text-xs text-slate-500">{tr("Forced-on features ignore tenant disable. Disabled features are hidden and blocked for every tenant.")}</p>
            </div>
            <div className="space-y-3">
                <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-white p-3">
                    <div>
                        <div className="text-sm font-medium text-slate-900">{tr("Enabled for new tenants")}</div>
                        <div className="text-xs text-slate-500">{tr("New institutions inherit this default until they configure the feature.")}</div>
                    </div>
                    <Toggle checked={form.default_tenant_enabled} onChange={(value) => set("default_tenant_enabled", value)} label={tr("Enabled for new tenants")} />
                </div>
                <div className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-white p-3">
                    <div>
                        <div className="text-sm font-medium text-slate-900">{tr("Allow tenant toggling")}</div>
                        <div className="text-xs text-slate-500">{tr("When disabled, institutions cannot turn this feature on or off.")}</div>
                    </div>
                    <Toggle checked={form.allow_tenant_toggle} onChange={(value) => set("allow_tenant_toggle", value)} label={tr("Allow tenant toggling")} />
                </div>
            </div>
            <div className="space-y-3">
                <div className="space-y-1.5">
                    <label htmlFor={`reason-${item.id}`} className="block text-sm font-medium text-slate-700">{tr("Restriction reason")}</label>
                    <input id={`reason-${item.id}`} className={inputClass} value={form.restriction_reason} onChange={(e) => set("restriction_reason", e.target.value)} placeholder={tr("Shown to institution administrators when restricted")} />
                </div>
                {impact ? (
                    <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                        <div className="font-semibold">{tr("Impact preview")}</div>
                        <div className="mt-1">
                            {impact.tenant_enabled_count} {tr("institutions have it on")} · {impact.children.length} {tr("child features")} · {impact.dependants.length} {tr("dependants")}
                        </div>
                        {impact.blocks_disable ? <div className="mt-1 font-semibold">{tr("This feature cannot be disabled while dependants are registered.")}</div> : null}
                    </div>
                ) : null}
                {error ? <div className="text-sm text-red-600">{error}</div> : null}
                <div className="flex flex-wrap gap-2">
                    <Button type="button" size="sm" onClick={save} disabled={saving || !item.feature_id}>{saving ? tr("Saving...") : tr("Save policy")}</Button>
                    <Button type="button" size="sm" variant="outline" onClick={checkImpact} disabled={!item.feature_id}>{tr("Check impact")}</Button>
                </div>
            </div>
        </div>
    );
}

function PlatformFeatures() {
    const { tr } = useI18n();
    const [modules, setModules] = useState(null);
    const [query, setQuery] = useState("");
    const [filter, setFilter] = useState("all");
    const [openId, setOpenId] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const load = async () => {
        try {
            const data = await api.get("/platform/modules");
            setModules(data.modules || []);
            setError(null);
        }
        catch (e) {
            setError(e.message || tr("Unable to load module registry"));
            setModules((current) => current || []);
        }
    };
    useEffect(() => {
        load();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    const list = modules || [];
    const counts = useMemo(() => ({
        all: list.length,
        AVAILABLE: list.filter((m) => (m.global_mode || "AVAILABLE") === "AVAILABLE").length,
        FORCED_ON: list.filter((m) => m.global_mode === "FORCED_ON").length,
        DISABLED: list.filter((m) => m.global_mode === "DISABLED").length,
    }), [list]);
    const rows = useMemo(() => {
        const text = query.trim().toLowerCase();
        return list.filter((item) => {
            if (filter !== "all" && (item.global_mode || "AVAILABLE") !== filter)
                return false;
            return !text || `${item.name} ${item.code} ${item.category || ""}`.toLowerCase().includes(text);
        });
    }, [list, query, filter]);
    const page = usePagination(rows, 10);

    return (
        <div className="mx-auto max-w-7xl space-y-6 pb-8">
            <PageHeader
                icon={Globe}
                iconTone="bg-sky-100 text-sky-700"
                eyebrow={`${tr("Features")} · ${tr("Platform-wide")}`}
                title={tr("Modules and features")}
                subtitle={`${tr("You are working platform-wide: the policies below apply to every institution.")} ${tr("To switch features for one institution, select it in the top bar.")}`}
                actions={<Button type="button" variant="outline" size="sm" onClick={load}><RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />{tr("Refresh")}</Button>}
            />

            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <Stat label={tr("Modules")} value={counts.all} />
                <Stat label={tr("Available")} value={counts.AVAILABLE} tone="text-sky-600" />
                <Stat label={tr("Forced on")} value={counts.FORCED_ON} tone="text-indigo-600" />
                <Stat label={tr("Disabled")} value={counts.DISABLED} tone="text-red-600" />
            </div>

            <Notice>{error}</Notice>
            <Notice tone="success">{message}</Notice>

            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 px-4 py-3">
                    <SearchBox value={query} onChange={setQuery} placeholder={tr("Search modules")} />
                    <FilterTabs
                        value={filter}
                        onChange={setFilter}
                        options={[
                            ["all", tr("All"), counts.all],
                            ["AVAILABLE", tr("Available"), counts.AVAILABLE],
                            ["FORCED_ON", tr("Forced on"), counts.FORCED_ON],
                            ["DISABLED", tr("Disabled"), counts.DISABLED],
                        ]}
                    />
                </div>
                <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50">
                            <tr>
                                <th className={`${th} w-10`} aria-label={tr("Expand")} />
                                <th className={th}>{tr("Module")}</th>
                                <th className={th}>{tr("Category")}</th>
                                <th className={`${th} text-center`}>{tr("Capabilities")}</th>
                                <th className={th}>{tr("Global mode")}</th>
                                <th className={th}>{tr("New tenants")}</th>
                                <th className={th}>{tr("Tenant toggle")}</th>
                                <th className={`${th} text-right`}>{tr("Actions")}</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {modules === null ? (
                                [0, 1, 2, 3, 4].map((n) => (
                                    <tr key={n}><td colSpan={8} className="px-4 py-3"><div className="h-6 animate-pulse rounded bg-slate-100" /></td></tr>
                                ))
                            ) : page.pageItems.length === 0 ? (
                                <tr><td colSpan={8} className="px-4 py-10 text-center text-sm text-slate-500">{tr("No modules match.")}</td></tr>
                            ) : page.pageItems.map((item) => {
                                const open = openId === item.id;
                                return (
                                    <Fragment key={item.id}>
                                        <tr className={open ? "bg-indigo-50/40" : "hover:bg-slate-50/60"}>
                                            <td className={td}>
                                                <button
                                                    type="button"
                                                    onClick={() => setOpenId(open ? null : item.id)}
                                                    aria-expanded={open}
                                                    aria-label={open ? tr("Collapse") : tr("Expand")}
                                                    className="rounded p-1 text-slate-500 hover:bg-slate-100"
                                                >
                                                    {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                                                </button>
                                            </td>
                                            <td className={td}>
                                                <div className="font-medium text-slate-900">{tr(item.name)}</div>
                                                <code className="text-xs text-slate-500">{item.code}</code>
                                            </td>
                                            <td className={`${td} capitalize text-slate-600`}>{item.category || tr("general")}</td>
                                            <td className={`${td} text-center font-medium text-slate-700`}>{item.feature_count ?? 0}</td>
                                            <td className={td}><ModePill mode={item.global_mode} /></td>
                                            <td className={td}><OnOffPill enabled={item.default_tenant_enabled ?? true} /></td>
                                            <td className={td}>
                                                {item.allow_tenant_toggle ?? true
                                                    ? <span className="text-sm text-slate-700">{tr("Allowed")}</span>
                                                    : <span className="inline-flex items-center gap-1 text-sm text-amber-700"><Lock className="h-3.5 w-3.5" aria-hidden="true" />{tr("Locked")}</span>}
                                            </td>
                                            <td className={`${td} text-right`}>
                                                <Button type="button" size="sm" variant={open ? "default" : "outline"} onClick={() => setOpenId(open ? null : item.id)}>
                                                    {open ? tr("Close") : tr("Configure")}
                                                </Button>
                                            </td>
                                        </tr>
                                        {open ? (
                                            <tr>
                                                <td colSpan={8} className="p-0">
                                                    <PolicyEditor
                                                        key={`${item.id}-${item.policy_version}`}
                                                        item={item}
                                                        onSaved={async (text) => {
                                                            setMessage(text);
                                                            await load();
                                                        }}
                                                    />
                                                </td>
                                            </tr>
                                        ) : null}
                                    </Fragment>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
                <div className="border-t border-slate-100 px-3"><Pagination {...page} /></div>
            </section>
        </div>
    );
}

export default function PlatformFeaturesPage() {
    const tenant = usePlatformScope((state) => state.tenant);
    return tenant ? <TenantFeatures tenant={tenant} /> : <PlatformFeatures />;
}
