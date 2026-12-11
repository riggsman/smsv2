import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
export default function PlatformAuthorizationPage() {
    const [institutions, setInstitutions] = useState([]);
    const [selectedSchool, setSelectedSchool] = useState(null);
    const [memberships, setMemberships] = useState([]);
    const [selectedMembership, setSelectedMembership] = useState(null);
    const [authorization, setAuthorization] = useState(null);
    const [overrides, setOverrides] = useState([]);
    const [scopes, setScopes] = useState([]);
    const [query, setQuery] = useState("");
    const [loading, setLoading] = useState(true);
    const [loadingAccess, setLoadingAccess] = useState(false);
    const [error, setError] = useState(null);
    useEffect(() => {
        const load = async () => {
            setLoading(true);
            setError(null);
            try {
                const data = await api.get("/platform/institutions");
                setInstitutions(data);
                if (data.length > 0) {
                    setSelectedSchool(data[0].id);
                }
            }
            catch (e) {
                setError(e.message || "Unable to load institutions");
            }
            finally {
                setLoading(false);
            }
        };
        load();
    }, []);
    useEffect(() => {
        if (selectedSchool === null)
            return;
        const load = async () => {
            setMemberships([]);
            setSelectedMembership(null);
            setAuthorization(null);
            setError(null);
            try {
                const data = await api.get(`/platform/institutions/${selectedSchool}/memberships`);
                setMemberships(data);
                if (data.length > 0) {
                    setSelectedMembership(data[0].id);
                }
            }
            catch (e) {
                setError(e.message || "Unable to load memberships");
            }
        };
        load();
    }, [selectedSchool]);
    useEffect(() => {
        if (selectedMembership === null)
            return;
        const load = async () => {
            setLoadingAccess(true);
            setAuthorization(null);
            setOverrides([]);
            setScopes([]);
            setError(null);
            try {
                const [auth, overrideData, scopeData] = await Promise.all([
                    api.get(`/platform/memberships/${selectedMembership}/authorization`),
                    api.get(`/platform/memberships/${selectedMembership}/overrides`),
                    api.get(`/platform/memberships/${selectedMembership}/scopes`),
                ]);
                setAuthorization(auth);
                setOverrides(overrideData.overrides);
                setScopes(scopeData.scopes);
            }
            catch (e) {
                setError(e.message || "Unable to load effective access");
            }
            finally {
                setLoadingAccess(false);
            }
        };
        load();
    }, [selectedMembership]);
    const permissionRows = useMemo(() => {
        if (!authorization)
            return [];
        const needle = query.trim().toLowerCase();
        return Object.entries(authorization.permissions)
            .map(([code, result]) => ({ code, ...result }))
            .filter((row) => !needle || row.code.toLowerCase().includes(needle))
            .sort((a, b) => Number(b.allowed) - Number(a.allowed) || a.code.localeCompare(b.code));
    }, [authorization, query]);
    const allowedCount = authorization
        ? Object.values(authorization.permissions).filter((item) => item.allowed)
            .length
        : 0;
    const deniedCount = authorization
        ? Object.values(authorization.permissions).filter((item) => !item.allowed)
            .length
        : 0;
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: "Authorization inspector" }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: "Inspect effective modules, features, permission grants, overrides, scopes and denial reasons for an institution membership." })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), _jsxs("div", { className: "grid gap-4 md:grid-cols-2", children: [_jsxs("div", { className: "space-y-1", children: [_jsx("label", { className: "text-xs font-medium text-gray-600", htmlFor: "school", children: "Institution" }), _jsx("select", { id: "school", value: selectedSchool ?? "", onChange: (event) => setSelectedSchool(Number(event.target.value)), className: "h-10 w-full rounded-md border border-gray-300 bg-white px-3 text-sm", disabled: loading, children: institutions.map((institution) => (_jsxs("option", { value: institution.id, children: [institution.name, institution.code ? ` (${institution.code})` : ""] }, institution.id))) })] }), _jsxs("div", { className: "space-y-1", children: [_jsx("label", { className: "text-xs font-medium text-gray-600", htmlFor: "membership", children: "Membership" }), _jsx("select", { id: "membership", value: selectedMembership ?? "", onChange: (event) => setSelectedMembership(Number(event.target.value)), className: "h-10 w-full rounded-md border border-gray-300 bg-white px-3 text-sm", disabled: memberships.length === 0, children: memberships.map((membership) => (_jsxs("option", { value: membership.id, children: [membership.user_name, " - ", membership.user_role, membership.is_primary ? " (primary)" : ""] }, membership.id))) })] })] }), loadingAccess ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading effective access..." })) : authorization ? (_jsxs(_Fragment, { children: [_jsxs("div", { className: "grid gap-4 sm:grid-cols-2 lg:grid-cols-4", children: [_jsx(Card, { children: _jsxs(CardContent, { className: "pt-4", children: [_jsx("p", { className: "text-xs text-gray-500", children: "Authorization version" }), _jsx("p", { className: "text-2xl font-semibold", children: authorization.authorization_version })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "pt-4", children: [_jsx("p", { className: "text-xs text-gray-500", children: "Modules" }), _jsx("p", { className: "text-2xl font-semibold", children: authorization.modules.length })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "pt-4", children: [_jsx("p", { className: "text-xs text-gray-500", children: "Allowed permissions" }), _jsx("p", { className: "text-2xl font-semibold", children: allowedCount })] }) }), _jsx(Card, { children: _jsxs(CardContent, { className: "pt-4", children: [_jsx("p", { className: "text-xs text-gray-500", children: "Denied permissions" }), _jsx("p", { className: "text-2xl font-semibold", children: deniedCount })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Roles, modules and features" }) }), _jsxs(CardContent, { className: "space-y-4", children: [_jsxs("div", { children: [_jsx("p", { className: "mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500", children: "Roles" }), _jsx("div", { className: "flex flex-wrap gap-2", children: authorization.roles.length === 0 ? (_jsx("span", { className: "text-sm text-gray-500", children: "No roles" })) : (authorization.roles.map((role) => (_jsx(Badge, { variant: "secondary", children: role }, role)))) })] }), _jsxs("div", { children: [_jsx("p", { className: "mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500", children: "Modules" }), _jsx("div", { className: "flex flex-wrap gap-2", children: authorization.modules.map((code) => (_jsx(Badge, { variant: "outline", children: code }, code))) })] }), _jsxs("div", { children: [_jsx("p", { className: "mb-1 text-xs font-semibold uppercase tracking-wide text-gray-500", children: "Enabled features" }), _jsx("div", { className: "flex flex-wrap gap-2", children: authorization.features.map((code) => (_jsx(Badge, { variant: "secondary", children: code }, code))) })] })] })] }), _jsxs("div", { className: "grid gap-6 lg:grid-cols-[1.6fr_1fr]", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsx(CardTitle, { children: "Permission decisions" }), _jsx(Input, { value: query, onChange: (event) => setQuery(event.target.value), placeholder: "Filter permissions...", className: "w-full sm:w-56" })] }) }), _jsx(CardContent, { children: _jsx("div", { className: "max-h-[520px] overflow-y-auto", children: _jsxs("table", { className: "w-full text-left text-sm", children: [_jsx("thead", { className: "sticky top-0 bg-white text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "py-2", children: "Permission" }), _jsx("th", { className: "py-2", children: "Decision" }), _jsx("th", { className: "py-2", children: "Reason / scopes" })] }) }), _jsx("tbody", { children: permissionRows.map((row) => (_jsxs("tr", { className: "border-t border-gray-100", children: [_jsx("td", { className: "py-2 pr-2 font-medium text-gray-900", children: row.code }), _jsx("td", { className: "py-2 pr-2", children: _jsx(Badge, { variant: row.allowed ? "secondary" : "outline", children: row.allowed ? "ALLOW" : "DENY" }) }), _jsxs("td", { className: "py-2 text-xs text-gray-500", children: [row.reason || "-", row.scopes.length > 0
                                                                            ? ` | ${row.scopes.join(", ")}`
                                                                            : ""] })] }, row.code))) })] }) }) })] }), _jsxs("div", { className: "space-y-4", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Overrides" }) }), _jsx(CardContent, { children: overrides.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: "No overrides." })) : (_jsx("div", { className: "space-y-2", children: overrides.map((override) => (_jsxs("div", { className: "rounded-md border border-gray-200 px-3 py-2", children: [_jsxs("div", { className: "flex items-center justify-between gap-2", children: [_jsx("span", { className: "text-sm font-medium text-gray-900", children: override.permission_code }), _jsx(Badge, { variant: override.effect === "ALLOW"
                                                                            ? "secondary"
                                                                            : "outline", children: override.effect })] }), _jsxs("p", { className: "text-xs text-gray-500", children: [override.reason || "No reason", override.expires_at
                                                                        ? ` | expires ${override.expires_at}`
                                                                        : ""] })] }, `${override.permission_id}-${override.effect}`))) })) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Resource scopes" }) }), _jsx(CardContent, { children: scopes.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: "No scopes." })) : (_jsx("div", { className: "space-y-2", children: scopes.map((scope, index) => (_jsxs("div", { className: "rounded-md border border-gray-200 px-3 py-2 text-sm", children: [_jsx("span", { className: "font-medium text-gray-900", children: scope.permission_code || "All permissions" }), _jsxs("span", { className: "ml-2 text-xs text-gray-500", children: [scope.scope_type, scope.scope_id ? `: ${scope.scope_id}` : ""] })] }, `${scope.scope_type}-${scope.scope_id}-${index}`))) })) })] })] })] })] })) : (_jsx("p", { className: "text-sm text-gray-500", children: "Select an institution and membership to inspect access." }))] }));
}
