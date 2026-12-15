import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { usePlatformScope, enterTenantScope, exitTenantScope } from "@/lib/platform-scope";
import { useI18n } from "@/components/providers/i18n-provider";

// Platform administrators only switch the timetable feature on or off for an
// institution. Lessons are scheduled by the institution's own staff.
const FEATURE = "timetable";

export default function PlatformTimetablesPage() {
    const [institutions, setInstitutions] = useState([]);
    const [features, setFeatures] = useState({});
    const [savingId, setSavingId] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const tenant = usePlatformScope((state) => state.tenant);
    const { tr } = useI18n();

    useEffect(() => {
        api.get("/platform/institutions")
            .then(async (rows) => {
            const list = rows || [];
            setInstitutions(list);
            const entries = await Promise.all(list.map((institution) => api
                .get(`/platform/institutions/${institution.id}/features/${FEATURE}`)
                .then((feature) => [institution.id, feature])
                .catch(() => [institution.id, null])));
            setFeatures(Object.fromEntries(entries));
        })
            .catch((caught) => setError(caught.message || "Unable to load institutions"));
    }, []);

    const setEnabled = async (institution, enabled) => {
        setSavingId(institution.id);
        setError(null);
        setMessage(null);
        try {
            const updated = await api.put(`/platform/institutions/${institution.id}/features/${FEATURE}`, { enabled });
            setFeatures((current) => ({ ...current, [institution.id]: updated }));
            setMessage(enabled ? "Timetable activated." : "Timetable deactivated.");
        }
        catch (caught) {
            setError(caught.message || "Unable to update the timetable");
        }
        finally {
            setSavingId(null);
        }
    };

    const control = (institution) => {
        const feature = features[institution.id];
        if (feature === undefined)
            return _jsx("span", { className: "text-sm text-gray-500", children: "Loading…" });
        if (feature === null)
            return _jsx("span", { className: "text-sm text-gray-500", children: "Unavailable" });
        const locked = feature.global_mode === "DISABLED" || feature.global_mode === "FORCED_ON";
        // Changes for an institution are made only while working in its scope.
        if (!tenant || String(tenant.school_id) !== String(institution.id)) {
            return _jsxs("div", { className: "flex items-center gap-3", children: [
                _jsx("span", { className: feature.enabled ? "text-sm font-medium text-green-700" : "text-sm font-medium text-gray-500", children: feature.enabled ? "Active" : "Inactive" }),
                _jsx(Button, { type: "button", variant: "outline", onClick: async () => {
                    try {
                        if (tenant)
                            await exitTenantScope();
                        await enterTenantScope(institution.id);
                    }
                    catch (caught) {
                        setError(caught.message);
                    }
                }, children: tr("Work in this institution") }),
            ] });
        }
        return _jsxs("div", { className: "flex items-center gap-3", children: [
            _jsx("span", { className: feature.enabled ? "text-sm font-medium text-green-700" : "text-sm font-medium text-gray-500", children: feature.enabled ? "Active" : "Inactive" }),
            _jsx(Button, { type: "button", variant: feature.enabled ? "outline" : "default", disabled: locked || savingId === institution.id, onClick: () => setEnabled(institution, !feature.enabled), children: savingId === institution.id ? "Saving…" : feature.enabled ? "Deactivate" : "Activate" }),
        ] });
    };

    return (_jsxs("div", { className: "space-y-6", children: [
        _jsxs("div", { children: [
            _jsx("h1", { className: "text-2xl font-bold", children: "Timetables" }),
            _jsx("p", { className: "text-gray-600", children: "Activate or deactivate the timetable for each institution. Lessons are scheduled by the institution." }),
        ] }),
        error ? _jsx("p", { className: "text-sm text-red-600", children: error }) : null,
        message ? _jsx("p", { className: "text-sm text-green-600", children: message }) : null,
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Institutions" }) }),
            _jsx(CardContent, { children: institutions.length === 0
                ? _jsx("p", { className: "text-sm text-gray-500", children: "No institutions yet." })
                : _jsx("ul", { className: "divide-y", children: institutions.map((institution) => _jsxs("li", { className: "flex flex-wrap items-center justify-between gap-3 py-3", children: [
                    _jsxs("div", { children: [
                        _jsx("div", { className: "font-medium", children: institution.name }),
                        _jsx("div", { className: "text-sm text-gray-500", children: institution.status }),
                    ] }),
                    control(institution),
                ] }, institution.id)) }) }),
        ] }),
    ] }));
}
