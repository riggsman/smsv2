import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
const REASON_LABELS = {
    PLATFORM_DISABLED: "Disabled by platform",
    PLATFORM_ONLY: "Platform only",
    TENANT_DISABLED: "Disabled for this institution",
    PARENT_DISABLED: "Parent feature disabled",
    DEPENDENCY_UNAVAILABLE: "Dependency unavailable",
    FEATURE_INACTIVE: "Feature inactive",
    MODULE_INACTIVE: "Module inactive",
    PLATFORM_POLICY_MISSING: "Platform policy missing",
    UNRESOLVED_DEPENDENCY: "Dependency could not be resolved",
};
export default function InstitutionFeaturesPage() {
    const { user } = useAuthStore();
    const [features, setFeatures] = useState([]);
    const [loading, setLoading] = useState(true);
    const [savingId, setSavingId] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const load = async () => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/institution/features");
            setFeatures(data.features);
        }
        catch (e) {
            setError(e.message || "Unable to load institution features");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        load();
    }, []);
    const toggle = async (feature) => {
        setSavingId(feature.id);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/institution/features/${feature.id}`, {
                enabled: !feature.enabled,
            });
            setMessage(`${feature.name} ${feature.enabled ? "disabled" : "enabled"}.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to update feature");
        }
        finally {
            setSavingId(null);
        }
    };
    const modules = useMemo(() => features.filter((item) => item.enabled && item.global_mode && item.global_mode !== "DISABLED"), [features]);
    const enabledModules = modules.filter((item) => item.enabled);
    const canConfigure = user?.role === "SCHOOL_ADMIN" || user?.role === "PRINCIPAL";
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: "Features" }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: "Capabilities that are enabled for this institution and available on the platform. Anything that is off, or not granted by the platform, is not listed." })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), message && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: message })), _jsxs("div", { className: "grid gap-3 sm:grid-cols-3", children: [_jsx(Card, { children: _jsxs(CardContent, { className: "p-4", children: [_jsx("p", { className: "text-xs uppercase tracking-wide text-gray-500", children: "Enabled" }), _jsx("p", { className: "mt-1 text-2xl font-semibold", children: modules.length })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "p-4", children: [_jsx("p", { className: "text-xs uppercase tracking-wide text-gray-500", children: "Platform controlled" }), _jsx("p", { className: "mt-1 text-2xl font-semibold", children: modules.filter((item) => !item.allow_tenant_toggle).length })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "p-4", children: [_jsx("p", { className: "text-xs uppercase tracking-wide text-gray-500", children: "Forced on" }), _jsx("p", { className: "mt-1 text-2xl font-semibold", children: modules.filter((item) => item.global_mode === "FORCED_ON").length })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Enabled capabilities" }) }), _jsx(CardContent, { className: "grid gap-3 md:grid-cols-2", children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading..." })) : modules.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: "No capabilities are enabled for this institution." })) : (modules.map((feature) => {
                            const locked = !canConfigure ||
                                feature.global_mode !== "AVAILABLE" ||
                                !feature.allow_tenant_toggle;
                            const disabled = locked || savingId === feature.id;
                            return (_jsxs("div", { className: "rounded-lg border border-gray-200 p-4", children: [_jsxs("div", { className: "flex items-start justify-between gap-3", children: [_jsxs("div", { className: "min-w-0", children: [_jsx("p", { className: "truncate text-sm font-medium text-gray-900", children: feature.name }), _jsx("p", { className: "truncate text-xs text-gray-500", children: feature.code })] }), _jsxs("label", { className: "flex shrink-0 items-center gap-2 text-xs", children: [_jsx("input", { type: "checkbox", checked: feature.enabled, disabled: disabled, onChange: () => toggle(feature), className: "h-4 w-4" }), _jsx("span", { children: feature.enabled ? "On" : "Off" })] })] }), _jsxs("div", { className: "mt-3 flex flex-wrap items-center gap-2", children: [_jsx(Badge, { variant: feature.global_mode === "DISABLED"
                                                    ? "destructive"
                                                    : feature.global_mode === "FORCED_ON"
                                                        ? "default"
                                                        : "secondary", children: feature.global_mode === "FORCED_ON"
                                                    ? "Forced on"
                                                    : feature.global_mode === "DISABLED"
                                                        ? "Platform disabled"
                                                        : "Platform available" }), !feature.enabled && feature.reason && (_jsx(Badge, { variant: "outline", children: REASON_LABELS[feature.reason] || feature.reason })), feature.global_mode === "AVAILABLE" &&
                                                !feature.allow_tenant_toggle && (_jsx(Badge, { variant: "outline", children: "Tenant toggle locked" }))] }), feature.restriction_reason && (_jsx("p", { className: "mt-2 text-xs text-gray-500", children: feature.restriction_reason }))] }, feature.id));
                        })) })] })] }));
}
