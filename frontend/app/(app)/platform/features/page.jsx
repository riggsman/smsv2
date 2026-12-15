import { useEffect, useMemo, useState } from "react";
import { Building2, Globe } from "lucide-react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { usePlatformScope } from "@/lib/platform-scope";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import PlatformModulesPage from "@/app/(app)/platform/modules/page.jsx";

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

function describeChange(row, tr) {
    const value = row.new_value || {};
    if (row.action === "PLATFORM_TENANT_FEATURE_UPDATE")
        return `${value.feature}: ${value.enabled ? tr("On") : tr("Off")}`;
    const parts = Object.entries(value)
        .filter(([key]) => key !== "by_platform")
        .map(([key, item]) => `${key}: ${typeof item === "object" ? JSON.stringify(item) : item}`);
    return parts.join(", ");
}

function TenantFeatures({ tenant }) {
    const { tr } = useI18n();
    const [features, setFeatures] = useState([]);
    const [history, setHistory] = useState([]);
    const [reason, setReason] = useState("");
    const [query, setQuery] = useState("");
    const [busyId, setBusyId] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const load = async () => {
        try {
            const [data, log] = await Promise.all([
                api.get("/platform/scope/features"),
                api.get("/platform/scope/history?limit=20"),
            ]);
            setFeatures(data.features || []);
            setHistory(log || []);
        }
        catch (e) {
            setError(e.message || tr("Unable to load features"));
        }
    };
    useEffect(() => {
        setFeatures([]);
        setHistory([]);
        setMessage(null);
        load();
    }, [tenant.school_id]);

    const toggle = async (feature) => {
        setBusyId(feature.id);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/platform/scope/features/${feature.id}`, { enabled: !feature.enabled, reason: reason.trim() || null });
            setMessage(`${feature.name}: ${!feature.enabled ? tr("On") : tr("Off")} — ${tenant.name}`);
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to save"));
        }
        finally {
            setBusyId(null);
        }
    };

    const groups = useMemo(() => {
        const text = query.trim().toLowerCase();
        const map = new Map();
        for (const feature of features) {
            if (text && !`${feature.name} ${feature.code} ${feature.module_name || ""}`.toLowerCase().includes(text))
                continue;
            const key = feature.module_name || tr("Other");
            if (!map.has(key))
                map.set(key, []);
            map.get(key).push(feature);
        }
        return [...map.entries()];
    }, [features, query]);

    return (
        <div className="space-y-6">
            <div className="flex items-start gap-3">
                <Building2 className="mt-1 h-6 w-6 text-amber-600" />
                <div>
                    <h1 className="text-2xl font-bold">{tr("Features")} · {tenant.name}</h1>
                    <p className="text-gray-600">{tr("What you switch here affects this institution only and is recorded against it.")}</p>
                </div>
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
            {message && <p className="text-sm text-green-600">{message}</p>}
            <div className="grid gap-3 md:grid-cols-2">
                <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={tr("Search features")} />
                <Input value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} placeholder={tr("Reason for the change (optional, saved in the log)")} />
            </div>
            {groups.map(([moduleName, rows]) => (
                <Card key={moduleName}>
                    <CardHeader><CardTitle className="text-base">{tr(moduleName)}</CardTitle></CardHeader>
                    <CardContent className="divide-y p-0">
                        {rows.map((feature) => {
                            const locked = feature.enabled ? !feature.can_disable : !feature.can_enable;
                            return (
                                <div key={feature.id} className="flex flex-wrap items-center justify-between gap-3 px-6 py-3">
                                    <div className="min-w-0">
                                        <div className="flex items-center gap-2">
                                            <span className="font-medium">{tr(feature.name)}</span>
                                            <Badge variant={feature.enabled ? "default" : "secondary"}>{feature.enabled ? tr("On") : tr("Off")}</Badge>
                                            {feature.global_mode === "FORCED_ON" && <Badge variant="outline">{tr("Forced on by the platform")}</Badge>}
                                            {feature.global_mode === "DISABLED" && <Badge variant="outline">{tr("Disabled on the platform")}</Badge>}
                                        </div>
                                        <p className="text-xs text-gray-500">
                                            {feature.code}
                                            {feature.depends_on?.length ? ` · ${tr("Needs")}: ${feature.depends_on.join(", ")}` : ""}
                                        </p>
                                    </div>
                                    <Button
                                        type="button"
                                        size="sm"
                                        variant={feature.enabled ? "outline" : "default"}
                                        disabled={locked || busyId === feature.id}
                                        onClick={() => toggle(feature)}
                                    >
                                        {busyId === feature.id ? "…" : feature.enabled ? tr("Turn off") : tr("Turn on")}
                                    </Button>
                                </div>
                            );
                        })}
                    </CardContent>
                </Card>
            ))}
            <Card>
                <CardHeader><CardTitle className="text-base">{tr("Recent changes for this institution")}</CardTitle></CardHeader>
                <CardContent>
                    {history.length === 0 ? <p className="text-sm text-gray-500">{tr("No changes yet.")}</p> : (
                        <ul className="divide-y text-sm">
                            {history.map((row) => (
                                <li key={row.id} className="flex flex-wrap items-baseline justify-between gap-2 py-2">
                                    <span>
                                        <span className="font-medium">{tr(ACTION_LABELS[row.action] || row.action)}</span>
                                        {describeChange(row, tr) ? <span className="text-gray-600"> · {describeChange(row, tr)}</span> : null}
                                        {row.reason ? <span className="text-gray-500"> · “{row.reason}”</span> : null}
                                    </span>
                                    <span className="text-xs text-gray-500">
                                        {row.actor_name || "—"} · {row.created_at ? new Date(row.created_at).toLocaleString() : ""}
                                    </span>
                                </li>
                            ))}
                        </ul>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}

export default function PlatformFeaturesPage() {
    const { tr } = useI18n();
    const tenant = usePlatformScope((state) => state.tenant);
    if (tenant)
        return <TenantFeatures tenant={tenant} />;
    return (
        <div className="space-y-4">
            <div className="flex items-start gap-3 rounded-md border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-900">
                <Globe className="mt-0.5 h-5 w-5" />
                <span>
                    {tr("You are working platform-wide: the policies below apply to every institution.")}{" "}
                    {tr("To switch features for one institution, select it in the top bar.")}
                </span>
            </div>
            <PlatformModulesPage />
        </div>
    );
}
