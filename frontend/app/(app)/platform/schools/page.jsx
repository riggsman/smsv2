import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useI18n } from "@/components/providers/i18n-provider";
import { enterTenantScope, exitTenantScope, usePlatformScope } from "@/lib/platform-scope";
export default function PlatformSchoolsPage() {
    const [institutions, setInstitutions] = useState([]);
    const [types, setTypes] = useState([]);
    const [query, setQuery] = useState("");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [updatingId, setUpdatingId] = useState(null);
    const { tr } = useI18n();
    // Changes to an institution are made only while working in its scope.
    const tenant = usePlatformScope((state) => state.tenant);
    const inScope = (institution) => Boolean(tenant) && String(tenant.school_id) === String(institution.id);
    const workIn = async (institution) => {
        setUpdatingId(institution.id);
        setError(null);
        try {
            if (tenant)
                await exitTenantScope();
            await enterTenantScope(institution.id);
        }
        catch (e) {
            setError(e.message || "Unable to change the scope");
        }
        finally {
            setUpdatingId(null);
        }
    };
    const loadInstitutions = async () => {
        setLoading(true);
        setError(null);
        try {
            const [institutionData, typeData] = await Promise.all([
                api.get("/platform/institutions"),
                api.get("/platform/institution-types"),
            ]);
            setInstitutions(institutionData);
            setTypes(typeData.filter((item) => item.status === "ACTIVE"));
        }
        catch (e) {
            setError(e.message || "Unable to load institutions");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        loadInstitutions();
    }, []);
    const filtered = useMemo(() => {
        const term = query.trim().toLowerCase();
        if (!term)
            return institutions;
        return institutions.filter((institution) => institution.name.toLowerCase().includes(term) ||
            String(institution.id).includes(term) ||
            institution.section.toLowerCase().includes(term) ||
            (institution.code || "").toLowerCase().includes(term) ||
            (institution.institution_type_code || "").toLowerCase().includes(term));
    }, [query, institutions]);
    const toggleStatus = async (institution) => {
        setUpdatingId(institution.id);
        setError(null);
        try {
            const action = institution.status === "ACTIVE" ? "deactivate" : "activate";
            await api.patch(`/schools/${institution.id}/${action}`);
            setInstitutions((current) => current.map((item) => item.id === institution.id
                ? {
                    ...item,
                    status: institution.status === "ACTIVE" ? "INACTIVE" : "ACTIVE",
                }
                : item));
        }
        catch (e) {
            setError(e.message || "Unable to update institution");
        }
        finally {
            setUpdatingId(null);
        }
    };
    const updateType = async (institution, typeId) => {
        setUpdatingId(institution.id);
        setError(null);
        try {
            const updated = await api.patch(`/platform/institutions/${institution.id}`, { institution_type_id: typeId ? Number(typeId) : null });
            setInstitutions((current) => current.map((item) => (item.id === institution.id ? updated : item)));
        }
        catch (e) {
            setError(e.message || "Unable to update institution type");
        }
        finally {
            setUpdatingId(null);
        }
    };
    const activeCount = institutions.filter((institution) => institution.status === "ACTIVE").length;
    const totalMembers = institutions.reduce((total, institution) => total + institution.membership_count, 0);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("platform.platform-institutions") }), _jsx("p", { className: "text-gray-600", children: tx("platform.manage-institutions-without-accessing-internal-academic-data") })] }), _jsxs("div", { className: "grid grid-cols-1 gap-4 sm:grid-cols-3", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-sm font-medium", children: "Total" }) }), _jsx(CardContent, { children: _jsx("div", { className: "text-2xl font-bold", children: institutions.length }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-sm font-medium", children: tx("common.active-4") }) }), _jsx(CardContent, { children: _jsx("div", { className: "text-2xl font-bold", children: activeCount }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-sm font-medium", children: tx("common.members") }) }), _jsx(CardContent, { children: _jsx("div", { className: "text-2xl font-bold", children: totalMembers }) })] })] }), _jsxs(Card, { children: [_jsxs(CardHeader, { className: "flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsx(CardTitle, { className: "text-base", children: tx("common.institutions") }), _jsx(Input, { value: query, onChange: (event) => setQuery(event.target.value), placeholder: tx("platform.search-institutions"), className: "sm:max-w-xs" })] }), _jsxs(CardContent, { children: [error && _jsx("p", { className: "mb-4 text-sm text-red-600", children: error }), loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : filtered.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("platform.no-institutions-found") })) : (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-left text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2", children: tx("common.institution") }), _jsx("th", { className: "px-3 py-2", children: tx("common.type") }), _jsx("th", { className: "px-3 py-2", children: tx("common.section") }), _jsx("th", { className: "px-3 py-2", children: tx("common.members") }), _jsx("th", { className: "px-3 py-2", children: tx("common.status") }), _jsx("th", { className: "px-3 py-2 text-right", children: tx("subscription.action") })] }) }), _jsx("tbody", { children: filtered.map((institution) => (_jsxs("tr", { className: "border-b last:border-0", children: [_jsxs("td", { className: "px-3 py-3", children: [_jsx(Link, { href: `/platform/schools/${institution.id}`, className: "font-medium text-blue-600 hover:text-blue-500", children: institution.name }), _jsx("span", { className: "ml-2 text-xs text-gray-500", children: institution.code || `#${institution.id}` })] }), _jsx("td", { className: "px-3 py-3", children: _jsxs("select", { value: institution.institution_type_id || "", disabled: updatingId === institution.id || !inScope(institution), title: inScope(institution) ? undefined : tr("Select this institution to make changes; they will be recorded against it."), onChange: (event) => updateType(institution, event.target.value), className: "h-9 rounded-md border border-gray-300 bg-white px-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500", children: [_jsx("option", { value: "", children: tx("common.not-set") }), types.map((type) => (_jsx("option", { value: type.id, children: type.name }, type.id)))] }) }), _jsx("td", { className: "px-3 py-3", children: institution.section }), _jsx("td", { className: "px-3 py-3", children: institution.membership_count }), _jsx("td", { className: "px-3 py-3", children: _jsx(Badge, { variant: institution.status === "ACTIVE" ? "default" : "secondary", children: institution.status }) }), _jsx("td", { className: "px-3 py-3 text-right", children: inScope(institution) ? _jsx(Button, { type: "button", variant: "outline", size: "sm", disabled: updatingId === institution.id, onClick: () => toggleStatus(institution), children: institution.status === "ACTIVE"
                                                                ? tx("common.deactivate")
                                                                : tx("common.activate") }) : _jsx(Button, { type: "button", variant: "outline", size: "sm", disabled: updatingId === institution.id, onClick: () => workIn(institution), children: tr("Work in this institution") }) })] }, institution.id))) })] }) }))] })] })] }));
}
