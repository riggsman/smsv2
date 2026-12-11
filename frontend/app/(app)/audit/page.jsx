import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, Search, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
const formatDateTime = (value) => value ? new Date(value).toLocaleString("fr-FR") : "-";
function actionClass(action) {
    if (["DELETE", "REVERSAL"].includes(action)) {
        return "bg-red-100 text-red-700 border-red-200";
    }
    if (["CREATE", "PAYMENT", "PROMOTION"].includes(action)) {
        return "bg-green-100 text-green-700 border-green-200";
    }
    if (["UPDATE", "GRADE_CHANGE"].includes(action)) {
        return "bg-yellow-100 text-yellow-700 border-yellow-200";
    }
    return "bg-blue-100 text-blue-700 border-blue-200";
}
export default function AuditPage() {
    const [logs, setLogs] = useState([]);
    const [query, setQuery] = useState("");
    const [actionFilter, setActionFilter] = useState("ALL");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/audit/logs?limit=200");
            setLogs(data || []);
        }
        catch (e) {
            setError(e.message || "Impossible de charger le journal d'audit");
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => {
        load();
    }, [load]);
    const actions = useMemo(() => Array.from(new Set(logs.map((log) => log.action))).sort(), [logs]);
    const filtered = useMemo(() => {
        const term = query.trim().toLowerCase();
        return logs.filter((log) => {
            if (actionFilter !== "ALL" && log.action !== actionFilter)
                return false;
            if (!term)
                return true;
            return [log.entity, log.entity_id, log.user_id, log.ip, log.action]
                .filter((value) => value !== null && value !== undefined)
                .some((value) => String(value).toLowerCase().includes(term));
        });
    }, [actionFilter, logs, query]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: "Audit" }), _jsx("p", { className: "text-sm text-gray-500", children: "Journal des actions sensibles effectu\u00E9es dans votre \u00E9tablissement." })] }), _jsxs(Button, { variant: "outline", size: "sm", onClick: load, disabled: loading, children: [_jsx(RefreshCw, { className: "mr-2 h-4 w-4" }), "Actualiser"] })] }), error && (_jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) })), _jsxs(Card, { children: [_jsxs(CardHeader, { className: "gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsxs(CardTitle, { className: "flex items-center gap-2 text-base", children: [_jsx(ShieldAlert, { className: "h-4 w-4 text-gray-500" }), "Journal d'audit"] }), _jsxs("div", { className: "flex flex-col gap-2 sm:flex-row sm:items-center", children: [_jsxs("div", { className: "relative", children: [_jsx(Search, { className: "pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" }), _jsx(Input, { value: query, onChange: (event) => setQuery(event.target.value), placeholder: "Rechercher une entit\u00E9, un utilisateur, une IP", className: "pl-8 sm:w-72" })] }), _jsxs("select", { value: actionFilter, onChange: (event) => setActionFilter(event.target.value), className: "h-10 rounded-md border border-input bg-background px-3 text-sm", children: [_jsx("option", { value: "ALL", children: "Toutes les actions" }), actions.map((action) => (_jsx("option", { value: action, children: action }, action)))] })] })] }), _jsx(CardContent, { children: _jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full min-w-[760px] text-left text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2", children: "Date" }), _jsx("th", { className: "px-3 py-2", children: "Action" }), _jsx("th", { className: "px-3 py-2", children: "Entit\u00E9" }), _jsx("th", { className: "px-3 py-2", children: "R\u00E9f\u00E9rence" }), _jsx("th", { className: "px-3 py-2", children: "Utilisateur" }), _jsx("th", { className: "px-3 py-2", children: "IP" })] }) }), _jsxs("tbody", { children: [filtered.map((log) => (_jsxs("tr", { className: "border-b last:border-0 hover:bg-gray-50", children: [_jsx("td", { className: "whitespace-nowrap px-3 py-3 text-gray-600", children: formatDateTime(log.at) }), _jsx("td", { className: "px-3 py-3", children: _jsx(Badge, { className: actionClass(log.action), children: log.action }) }), _jsx("td", { className: "px-3 py-3 font-medium text-gray-900", children: log.entity }), _jsx("td", { className: "px-3 py-3 text-gray-600", children: log.entity_id || "-" }), _jsx("td", { className: "px-3 py-3 text-gray-600", children: log.user_id !== null ? `#${log.user_id}` : "-" }), _jsx("td", { className: "px-3 py-3 text-gray-600", children: log.ip || "-" })] }, log.id))), !loading && filtered.length === 0 && (_jsx("tr", { children: _jsx("td", { colSpan: 6, className: "px-3 py-8 text-center text-gray-500", children: "Aucun \u00E9v\u00E9nement d'audit trouv\u00E9." }) })), loading && (_jsx("tr", { children: _jsx("td", { colSpan: 6, className: "px-3 py-8 text-center text-gray-500", children: "Chargement..." }) }))] })] }) }) })] })] }));
}
