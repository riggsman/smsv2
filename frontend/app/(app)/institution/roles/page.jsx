import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { confirmDialog } from "@/lib/dialog";
// Shared system roles can be changed for this institution only (permissions_editable);
// custom roles belong to the institution outright.
const canEditPermissions = (role) => Boolean(role && (role.permissions_editable ?? role.editable));
const REASON_LABELS = {
    FEATURE_UNAVAILABLE: "Feature unavailable",
    PLATFORM_CEILING: "Platform ceiling",
    TENANT_POLICY_RESTRICTED: "Institution policy restricted",
    PERMISSION_INACTIVE: "Permission inactive",
};
export default function InstitutionRolesPage() {
    const [roles, setRoles] = useState([]);
    const [selected, setSelected] = useState(null);
    const [permissions, setPermissions] = useState([]);
    const [selectedIds, setSelectedIds] = useState([]);
    const [loading, setLoading] = useState(true);
    const [loadingPermissions, setLoadingPermissions] = useState(false);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [newCode, setNewCode] = useState("");
    const [newName, setNewName] = useState("");
    const loadRoles = async (keepId) => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/institution/roles");
            setRoles(data.roles);
            const next = data.roles.find((role) => role.id === keepId) ||
                selected ||
                data.roles[0] ||
                null;
            setSelected(next);
            if (next) {
                await loadPermissions(next);
            }
        }
        catch (e) {
            setError(e.message || "Unable to load roles");
        }
        finally {
            setLoading(false);
        }
    };
    const loadPermissions = async (role) => {
        setLoadingPermissions(true);
        setError(null);
        try {
            const data = await api.get(`/institution/roles/${role.id}/permissions`);
            setPermissions(data.permissions);
            setSelectedIds(data.permissions.filter((item) => item.assigned).map((item) => item.id));
        }
        catch (e) {
            setError(e.message || "Unable to load role permissions");
        }
        finally {
            setLoadingPermissions(false);
        }
    };
    useEffect(() => {
        loadRoles();
    }, []);
    const selectRole = async (role) => {
        setSelected(role);
        setMessage(null);
        await loadPermissions(role);
    };
    const togglePermission = (permission) => {
        const checked = selectedIds.includes(permission.id);
        // A permission that cannot be delegated may still be removed, never added.
        if (!canEditPermissions(selected) || (!permission.available && !checked))
            return;
        setSelectedIds((current) => current.includes(permission.id)
            ? current.filter((id) => id !== permission.id)
            : [...current, permission.id]);
    };
    const resetToDefault = async () => {
        if (!selected?.shared)
            return;
        const confirmed = await confirmDialog({
            title: tx("roles.reset-to-system-default"),
            message: tx("roles.reset-confirm"),
            tone: "warning",
            confirmLabel: tx("roles.reset-to-system-default"),
            cancelLabel: tx("common.cancel"),
        });
        if (!confirmed)
            return;
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            await api.post(`/institution/roles/${selected.id}/permissions/reset`, {});
            setMessage(tx("roles.permissions-reset"));
            await loadRoles(selected.id);
        }
        catch (e) {
            setError(e.message || "Unable to reset permissions");
        }
        finally {
            setSaving(false);
        }
    };
    const save = async () => {
        if (!canEditPermissions(selected))
            return;
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/institution/roles/${selected.id}/permissions`, {
                permission_ids: selectedIds,
            });
            setMessage(tx("roles.permissions-saved"));
            await loadRoles(selected.id);
        }
        catch (e) {
            setError(e.message || "Unable to save permissions");
        }
        finally {
            setSaving(false);
        }
    };
    const createRole = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const data = await api.post("/institution/roles", {
                code: newCode.trim().toUpperCase(),
                name: newName.trim(),
            });
            setNewCode("");
            setNewName("");
            setMessage(tx("roles.role-created"));
            await loadRoles(data.role.id);
        }
        catch (e) {
            setError(e.message || "Unable to create role");
        }
        finally {
            setSaving(false);
        }
    };
    const grouped = useMemo(() => {
        const map = new Map();
        for (const permission of permissions) {
            const list = map.get(permission.module_code) || [];
            list.push(permission);
            map.set(permission.module_code, list);
        }
        return Array.from(map.entries());
    }, [permissions]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: tx("common.roles-and-permissions") }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: tx("roles.system-roles-are-shared-and-read-only-create-institution-specific") })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), message && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: message })), _jsxs("div", { className: "grid gap-6 lg:grid-cols-[1fr_1.6fr]", children: [_jsxs("div", { className: "space-y-4", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("roles.create-a-role") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: createRole, className: "space-y-3", children: [_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "role-code", children: "Code" }), _jsx(Input, { id: "role-code", value: newCode, onChange: (event) => setNewCode(event.target.value), placeholder: "CUSTOM_ROLE", required: true })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "role-name", children: tx("common.name") }), _jsx(Input, { id: "role-name", value: newName, onChange: (event) => setNewName(event.target.value), placeholder: tx("roles.role-name"), required: true })] }), _jsx(Button, { type: "submit", disabled: saving || newCode.trim().length < 3 || newName.trim().length < 2, children: tx("common.create") })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.roles") }) }), _jsx(CardContent, { className: "space-y-2", children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading..." })) : (roles.map((role) => (_jsxs("button", { type: "button", onClick: () => selectRole(role), className: `flex w-full items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left transition-colors ${selected?.id === role.id
                                                ? "border-blue-300 bg-blue-50"
                                                : "border-gray-200 hover:bg-gray-50"}`, children: [_jsxs("span", { className: "min-w-0", children: [_jsx("span", { className: "block truncate text-sm font-medium text-gray-900", children: role.name }), _jsxs("span", { className: "block truncate text-xs text-gray-500", children: [role.code, " \u00B7 ", role.permission_count, " permission", role.permission_count === 1 ? "" : "s"] })] }), _jsx(Badge, { variant: role.editable || role.customised ? "default" : "secondary", children: role.editable ? "Custom" : role.customised ? tx("roles.customised") : "System" })] }, role.id)))) })] })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsx(CardTitle, { children: selected ? selected.name : "Select a role" }), selected && (_jsx(Badge, { variant: canEditPermissions(selected) ? "default" : "secondary", children: canEditPermissions(selected)
                                                ? (selected.shared ? (selected.customised ? tx("roles.customised") : "System") : tx("common.editable"))
                                                : tx("common.read-only-2") }))] }) }), _jsx(CardContent, { className: "space-y-4", children: loadingPermissions ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading permissions..." })) : !selected ? (_jsx("p", { className: "text-sm text-gray-500", children: "Choose a role." })) : (_jsxs(_Fragment, { children: [selected.shared && (_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800", children: [_jsx("span", { children: tx("roles.shared-system-role-create-a-custom-role-to-modify-permissions") }), selected.customised && (_jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: resetToDefault, disabled: saving, children: tx("roles.reset-to-system-default") }))] })), _jsx("div", { className: "flex flex-wrap gap-3 text-xs text-gray-500", children: _jsxs("span", { children: [selectedIds.length, " selected \u00B7 ", permissions.length, " registered"] }) }), _jsx("div", { className: "max-h-[520px] space-y-4 overflow-y-auto pr-1", children: grouped.map(([moduleCode, items]) => (_jsxs("div", { children: [_jsx("p", { className: "mb-2 text-xs font-semibold uppercase tracking-wide text-gray-500", children: moduleCode }), _jsx("div", { className: "space-y-1", children: items.map((permission) => {
                                                            const checked = selectedIds.includes(permission.id);
                                                            const disabled = !canEditPermissions(selected) ||
                                                                (!permission.available && !checked) ||
                                                                saving;
                                                            return (_jsxs("label", { className: `flex items-start gap-3 rounded-md border px-3 py-2 ${permission.available
                                                                    ? "border-gray-200"
                                                                    : "border-gray-100 bg-gray-50 opacity-70"}`, children: [_jsx("input", { type: "checkbox", checked: checked, disabled: disabled, onChange: () => togglePermission(permission), className: "mt-0.5 h-4 w-4" }), _jsxs("span", { className: "min-w-0 flex-1", children: [_jsx("span", { className: "block text-sm font-medium text-gray-900", children: permission.code }), _jsx("span", { className: "block text-xs text-gray-500", children: permission.description ||
                                                                                    `${permission.action} ${permission.resource}` }), !permission.available && permission.reason && (_jsx("span", { className: "mt-1 block text-xs text-amber-700", children: REASON_LABELS[permission.reason] || permission.reason })), selected.shared && permission.customised && (_jsxs("span", { className: "mt-1 inline-block rounded bg-blue-50 px-1.5 py-0.5 text-[11px] font-medium text-blue-700", children: [tx("roles.changed-here"), " \u00B7 ", tx("roles.system-default"), ": ", permission.default ? "\u2713" : "\u2715"] }))] })] }, permission.id));
                                                        }) })] }, moduleCode))) }), canEditPermissions(selected) && (_jsx(Button, { type: "button", onClick: save, disabled: saving, children: saving
                                                ? tx("common.saving")
                                                : tx("common.save-permissions") }))] })) })] })] })] }));
}
