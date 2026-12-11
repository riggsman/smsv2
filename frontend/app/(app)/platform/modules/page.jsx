import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
const MODE_LABELS = {
    AVAILABLE: "Available",
    FORCED_ON: "Forced on",
    DISABLED: "Disabled",
};
export default function PlatformModulesPage() {
    const { user } = useAuthStore();
    const [modules, setModules] = useState([]);
    const [selected, setSelected] = useState(null);
    const [form, setForm] = useState({
        global_mode: "AVAILABLE",
        default_tenant_enabled: true,
        allow_tenant_toggle: true,
        restriction_reason: "",
    });
    const [impact, setImpact] = useState(null);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const reload = async (keepId) => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/platform/modules");
            setModules(data.modules);
            const next = data.modules.find((item) => item.id === keepId) ||
                data.modules[0] ||
                null;
            setSelected(next);
            if (next) {
                setForm({
                    global_mode: next.global_mode || "AVAILABLE",
                    default_tenant_enabled: next.default_tenant_enabled ?? true,
                    allow_tenant_toggle: next.allow_tenant_toggle ?? true,
                    restriction_reason: next.restriction_reason || "",
                });
                setImpact(null);
            }
        }
        catch (e) {
            setError(e.message || "Unable to load module registry");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        reload();
    }, []);
    const selectModule = (item) => {
        setSelected(item);
        setMessage(null);
        setImpact(null);
        setForm({
            global_mode: item.global_mode || "AVAILABLE",
            default_tenant_enabled: item.default_tenant_enabled ?? true,
            allow_tenant_toggle: item.allow_tenant_toggle ?? true,
            restriction_reason: item.restriction_reason || "",
        });
    };
    const save = async () => {
        if (!selected?.feature_id)
            return;
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/platform/features/${selected.feature_id}/policy`, {
                global_mode: form.global_mode,
                default_tenant_enabled: form.default_tenant_enabled,
                allow_tenant_toggle: form.allow_tenant_toggle,
                restriction_reason: form.restriction_reason || null,
                version: selected.policy_version,
            });
            setMessage("Module policy saved.");
            await reload(selected.id);
        }
        catch (e) {
            setError(e.message || "Unable to save module policy");
        }
        finally {
            setSaving(false);
        }
    };
    const checkImpact = async () => {
        if (!selected?.feature_id)
            return;
        setError(null);
        try {
            const data = await api.get(`/platform/features/${selected.feature_id}/impact`);
            setImpact(data);
        }
        catch (e) {
            setError(e.message || "Unable to load feature impact");
        }
    };
    const activeCount = useMemo(() => modules.filter((item) => item.status === "ACTIVE" && item.global_mode !== "DISABLED").length, [modules]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: "Modules and Features" }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: "Platform ceilings for feature availability, tenant defaults and delegation." })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), message && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: message })), _jsxs("div", { className: "grid gap-3 sm:grid-cols-3", children: [_jsx(Card, { children: _jsxs(CardContent, { className: "p-4", children: [_jsx("p", { className: "text-xs uppercase tracking-wide text-gray-500", children: "Modules" }), _jsx("p", { className: "mt-1 text-2xl font-semibold", children: modules.length })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "p-4", children: [_jsx("p", { className: "text-xs uppercase tracking-wide text-gray-500", children: "Active" }), _jsx("p", { className: "mt-1 text-2xl font-semibold", children: activeCount })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "p-4", children: [_jsx("p", { className: "text-xs uppercase tracking-wide text-gray-500", children: "Forced on" }), _jsx("p", { className: "mt-1 text-2xl font-semibold", children: modules.filter((item) => item.global_mode === "FORCED_ON").length })] }) })] }), _jsxs("div", { className: "grid gap-6 lg:grid-cols-[1.4fr_1fr]", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Registry" }) }), _jsx(CardContent, { className: "space-y-2", children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading..." })) : (modules.map((item) => (_jsxs("button", { type: "button", onClick: () => selectModule(item), className: `flex w-full items-center justify-between rounded-lg border px-4 py-3 text-left transition-colors ${selected?.id === item.id
                                        ? "border-blue-300 bg-blue-50"
                                        : "border-gray-200 hover:bg-gray-50"}`, children: [_jsxs("div", { className: "min-w-0", children: [_jsx("p", { className: "truncate text-sm font-medium text-gray-900", children: item.name }), _jsxs("p", { className: "truncate text-xs text-gray-500", children: [item.code, " \u00B7 ", item.category || "general", " \u00B7 ", item.feature_count, " ", "capability", item.feature_count === 1 ? "" : "ies"] })] }), _jsx(Badge, { variant: item.global_mode === "DISABLED"
                                                ? "destructive"
                                                : item.global_mode === "FORCED_ON"
                                                    ? "default"
                                                    : "secondary", children: MODE_LABELS[item.global_mode || ""] || "No policy" })] }, item.id)))) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: selected ? selected.name : "Select a module" }) }), _jsx(CardContent, { className: "space-y-4", children: !selected ? (_jsx("p", { className: "text-sm text-gray-500", children: "Choose a module to configure policy." })) : (_jsxs(_Fragment, { children: [_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "global-mode", children: "Global mode" }), _jsxs("select", { id: "global-mode", value: form.global_mode, onChange: (event) => setForm((current) => ({
                                                        ...current,
                                                        global_mode: event.target.value,
                                                    })), className: "h-9 w-full rounded-md border border-gray-300 bg-white px-3 text-sm", children: [_jsx("option", { value: "AVAILABLE", children: "Available" }), _jsx("option", { value: "FORCED_ON", children: "Forced on" }), _jsx("option", { value: "DISABLED", children: "Disabled" })] }), _jsx("p", { className: "text-xs text-gray-500", children: "Forced-on features ignore tenant disable. Disabled features are hidden and blocked for every tenant." })] }), _jsxs("label", { className: "flex items-start gap-3 rounded-md border border-gray-200 p-3", children: [_jsx("input", { type: "checkbox", checked: form.default_tenant_enabled, onChange: (event) => setForm((current) => ({
                                                        ...current,
                                                        default_tenant_enabled: event.target.checked,
                                                    })), className: "mt-0.5 h-4 w-4" }), _jsxs("span", { children: [_jsx("span", { className: "block text-sm font-medium text-gray-900", children: "Enabled for new tenants" }), _jsx("span", { className: "block text-xs text-gray-500", children: "New institutions inherit this default until they configure the feature." })] })] }), _jsxs("label", { className: "flex items-start gap-3 rounded-md border border-gray-200 p-3", children: [_jsx("input", { type: "checkbox", checked: form.allow_tenant_toggle, onChange: (event) => setForm((current) => ({
                                                        ...current,
                                                        allow_tenant_toggle: event.target.checked,
                                                    })), className: "mt-0.5 h-4 w-4" }), _jsxs("span", { children: [_jsx("span", { className: "block text-sm font-medium text-gray-900", children: "Allow tenant toggling" }), _jsx("span", { className: "block text-xs text-gray-500", children: "When disabled, institutions cannot turn this feature on or off." })] })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "restriction-reason", children: "Restriction reason" }), _jsx(Input, { id: "restriction-reason", value: form.restriction_reason, onChange: (event) => setForm((current) => ({
                                                        ...current,
                                                        restriction_reason: event.target.value,
                                                    })), placeholder: "Shown to institution administrators when restricted" })] }), impact && (_jsxs("div", { className: "rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800", children: [_jsx("p", { className: "font-medium", children: "Impact preview" }), _jsxs("p", { className: "mt-1", children: [impact.tenant_enabled_count, " tenant configuration(s) enabled \u00B7", " ", impact.children.length, " child feature(s) \u00B7", " ", impact.dependants.length, " dependant(s)"] }), impact.blocks_disable && (_jsx("p", { className: "mt-1 font-medium", children: "This feature cannot be disabled while dependants are registered." }))] })), _jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsx(Button, { type: "button", onClick: save, disabled: saving, children: saving ? "Saving..." : "Save policy" }), _jsx(Button, { type: "button", variant: "outline", onClick: checkImpact, children: "Check impact" })] })] })) })] })] })] }));
}
