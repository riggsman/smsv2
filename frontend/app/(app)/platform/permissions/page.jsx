import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
export default function PlatformPermissionsPage() {
    const [permissions, setPermissions] = useState([]);
    const [drafts, setDrafts] = useState({});
    const [query, setQuery] = useState("");
    const [loading, setLoading] = useState(true);
    const [savingId, setSavingId] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const load = async () => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/platform/permissions");
            setPermissions(data.permissions);
            setDrafts(Object.fromEntries(data.permissions.map((permission) => [
                permission.id,
                {
                    allowed: permission.platform_default_allowed ?? true,
                    delegable: permission.tenant_delegable ?? true,
                    reason: permission.restriction_reason ?? "",
                },
            ])));
        }
        catch (e) {
            setError(e.message || "Unable to load permission catalogue");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        load();
    }, []);
    const updateDraft = (id, patch) => {
        setDrafts((current) => ({
            ...current,
            [id]: { ...current[id], ...patch },
        }));
    };
    const save = async (permission) => {
        const draft = drafts[permission.id];
        if (!draft)
            return;
        setSavingId(permission.id);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/platform/permissions/${permission.id}/policy`, {
                platform_default_allowed: draft.allowed,
                tenant_delegable: draft.delegable,
                restriction_reason: draft.reason.trim() || null,
            });
            setMessage("Permission ceiling saved.");
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to save permission ceiling");
        }
        finally {
            setSavingId(null);
        }
    };
    const filtered = useMemo(() => {
        const needle = query.trim().toLowerCase();
        if (!needle)
            return permissions;
        return permissions.filter((permission) => [
            permission.code,
            permission.module_code,
            permission.description,
            permission.action,
            permission.resource,
        ]
            .filter(Boolean)
            .some((value) => value.toLowerCase().includes(needle)));
    }, [permissions, query]);
    const grouped = useMemo(() => {
        const map = new Map();
        for (const permission of filtered) {
            const list = map.get(permission.module_code) || [];
            list.push(permission);
            map.set(permission.module_code, list);
        }
        return Array.from(map.entries());
    }, [filtered]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: "Permission catalogue" }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: "Set platform ceilings and decide which permissions institutions may delegate to their own roles." })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), message && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: message })), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-3", children: [_jsx(CardTitle, { children: "Catalogue" }), _jsx(Input, { value: query, onChange: (event) => setQuery(event.target.value), placeholder: "Search permissions...", className: "w-full sm:w-64" })] }) }), _jsx(CardContent, { className: "space-y-5", children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading..." })) : grouped.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: "No permissions found." })) : (grouped.map(([moduleCode, items]) => (_jsxs("div", { children: [_jsx("p", { className: "mb-2 text-xs font-semibold uppercase tracking-wide text-gray-500", children: moduleCode }), _jsx("div", { className: "space-y-2", children: items.map((permission) => {
                                        const draft = drafts[permission.id] ?? {
                                            allowed: permission.platform_default_allowed ?? true,
                                            delegable: permission.tenant_delegable ?? true,
                                            reason: permission.restriction_reason ?? "",
                                        };
                                        return (_jsxs("div", { className: "rounded-md border border-gray-200 px-3 py-2", children: [_jsxs("div", { className: "flex flex-wrap items-start justify-between gap-2", children: [_jsxs("div", { className: "min-w-0", children: [_jsx("p", { className: "text-sm font-medium text-gray-900", children: permission.code }), _jsx("p", { className: "text-xs text-gray-500", children: permission.description ||
                                                                        `${permission.action} ${permission.resource}` })] }), _jsxs("div", { className: "flex flex-wrap items-center gap-3 text-xs text-gray-600", children: [_jsx(Badge, { variant: permission.status === "ACTIVE"
                                                                        ? "secondary"
                                                                        : "outline", children: permission.status }), permission.scope_supported && (_jsx(Badge, { variant: "outline", children: "Scoped" })), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", checked: draft.allowed, onChange: (event) => updateDraft(permission.id, {
                                                                                allowed: event.target.checked,
                                                                            }), className: "h-4 w-4" }), "Default allowed"] }), _jsxs("label", { className: "flex items-center gap-2", children: [_jsx("input", { type: "checkbox", checked: draft.delegable, onChange: (event) => updateDraft(permission.id, {
                                                                                delegable: event.target.checked,
                                                                            }), className: "h-4 w-4" }), "Tenant delegable"] })] })] }), _jsxs("div", { className: "mt-2 flex flex-col gap-2 sm:flex-row sm:items-center", children: [_jsx(Input, { value: draft.reason, onChange: (event) => updateDraft(permission.id, {
                                                                reason: event.target.value,
                                                            }), placeholder: "Restriction reason (optional)", className: "flex-1" }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => save(permission), disabled: savingId === permission.id, children: savingId === permission.id
                                                                ? "Saving..."
                                                                : "Save" })] })] }, permission.id));
                                    }) })] }, moduleCode)))) })] })] }));
}
