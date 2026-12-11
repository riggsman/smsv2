import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
const REASON_LABELS = {
    PERMISSION_INACTIVE: "Permission inactive",
    PLATFORM_CEILING: "Above platform ceiling",
};
export default function PlatformRolesPage() {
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
    const [newDescription, setNewDescription] = useState("");
    const [editName, setEditName] = useState("");
    const [editDescription, setEditDescription] = useState("");
    const [editStatus, setEditStatus] = useState("ACTIVE");
    const loadPermissions = async (role) => {
        setLoadingPermissions(true);
        setError(null);
        try {
            const data = await api.get(`/platform/roles/${role.id}/permissions`);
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
    const loadRoles = async (keepId) => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/platform/roles");
            setRoles(data.roles);
            const next = data.roles.find((role) => role.id === keepId) ||
                (selected ? data.roles.find((role) => role.id === selected.id) : null) ||
                data.roles[0] ||
                null;
            setSelected(next || null);
            if (next) {
                setEditName(next.name);
                setEditDescription(next.description || "");
                setEditStatus(next.status);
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
    useEffect(() => {
        loadRoles();
    }, []);
    const selectRole = async (role) => {
        setSelected(role);
        setEditName(role.name);
        setEditDescription(role.description || "");
        setEditStatus(role.status);
        setMessage(null);
        await loadPermissions(role);
    };
    const createRole = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const data = await api.post("/platform/roles", {
                code: newCode.trim().toUpperCase(),
                name: newName.trim(),
                description: newDescription.trim() || null,
            });
            setNewCode("");
            setNewName("");
            setNewDescription("");
            setMessage("Platform role created.");
            await loadRoles(data.id);
        }
        catch (e) {
            setError(e.message || "Unable to create role");
        }
        finally {
            setSaving(false);
        }
    };
    const saveRole = async () => {
        if (!selected)
            return;
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            await api.patch(`/platform/roles/${selected.id}`, {
                name: editName.trim(),
                description: editDescription.trim() || null,
                status: editStatus,
            });
            setMessage("Role updated.");
            await loadRoles(selected.id);
        }
        catch (e) {
            setError(e.message || "Unable to update role");
        }
        finally {
            setSaving(false);
        }
    };
    const togglePermission = (permission) => {
        if (permission.blocked_reason)
            return;
        setSelectedIds((current) => current.includes(permission.id)
            ? current.filter((id) => id !== permission.id)
            : [...current, permission.id]);
    };
    const savePermissions = async () => {
        if (!selected)
            return;
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const allowed = new Set(permissions
                .filter((permission) => !permission.blocked_reason)
                .map((permission) => permission.id));
            await api.put(`/platform/roles/${selected.id}/permissions`, {
                permission_ids: selectedIds.filter((id) => allowed.has(id)),
            });
            setMessage("Role permissions saved.");
            await loadRoles(selected.id);
        }
        catch (e) {
            setError(e.message || "Unable to save permissions");
        }
        finally {
            setSaving(false);
        }
    };
    const blockedCount = permissions.filter((item) => item.blocked_reason).length;
    const grouped = useMemo(() => {
        const map = new Map();
        for (const permission of permissions) {
            const list = map.get(permission.module_code) || [];
            list.push(permission);
            map.set(permission.module_code, list);
        }
        return Array.from(map.entries());
    }, [permissions]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: "Platform roles" }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: "Manage global roles and their permission grants. Grants cannot exceed the platform ceiling." })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), message && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: message })), _jsxs("div", { className: "grid gap-6 lg:grid-cols-[1fr_1.6fr]", children: [_jsxs("div", { className: "space-y-4", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Create a platform role" }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: createRole, className: "space-y-3", children: [_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "platform-role-code", children: "Code" }), _jsx(Input, { id: "platform-role-code", value: newCode, onChange: (event) => setNewCode(event.target.value), placeholder: "CUSTOM_PLATFORM_ROLE", required: true })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "platform-role-name", children: "Name" }), _jsx(Input, { id: "platform-role-name", value: newName, onChange: (event) => setNewName(event.target.value), required: true })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "platform-role-description", children: "Description" }), _jsx(Input, { id: "platform-role-description", value: newDescription, onChange: (event) => setNewDescription(event.target.value) })] }), _jsx(Button, { type: "submit", disabled: saving ||
                                                        newCode.trim().length < 3 ||
                                                        newName.trim().length < 2, children: "Create" })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: "Roles" }) }), _jsx(CardContent, { className: "space-y-2", children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading..." })) : (roles.map((role) => (_jsxs("button", { type: "button", onClick: () => selectRole(role), className: `flex w-full items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left transition-colors ${selected?.id === role.id
                                                ? "border-blue-300 bg-blue-50"
                                                : "border-gray-200 hover:bg-gray-50"}`, children: [_jsxs("span", { className: "min-w-0", children: [_jsx("span", { className: "block truncate text-sm font-medium text-gray-900", children: role.name }), _jsxs("span", { className: "block truncate text-xs text-gray-500", children: [role.code, " - ", role.permission_count, " permission", role.permission_count === 1 ? "" : "s"] })] }), _jsx(Badge, { variant: role.status === "ACTIVE" ? "secondary" : "outline", children: role.status })] }, role.id)))) })] })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsx(CardTitle, { children: selected ? selected.name : "Select a role" }), selected && (_jsx(Badge, { variant: "outline", children: selected.code }))] }) }), _jsx(CardContent, { className: "space-y-4", children: !selected ? (_jsx("p", { className: "text-sm text-gray-500", children: "Choose a role." })) : (_jsxs(_Fragment, { children: [_jsxs("div", { className: "grid gap-3 sm:grid-cols-2", children: [_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "platform-edit-name", children: "Name" }), _jsx(Input, { id: "platform-edit-name", value: editName, onChange: (event) => setEditName(event.target.value) })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "platform-edit-status", children: "Status" }), _jsxs("select", { id: "platform-edit-status", value: editStatus, onChange: (event) => setEditStatus(event.target.value), className: "h-10 w-full rounded-md border border-gray-300 bg-white px-3 text-sm", children: [_jsx("option", { value: "ACTIVE", children: "ACTIVE" }), _jsx("option", { value: "INACTIVE", children: "INACTIVE" })] })] }), _jsxs("div", { className: "space-y-1 sm:col-span-2", children: [_jsx(Label, { htmlFor: "platform-edit-description", children: "Description" }), _jsx(Input, { id: "platform-edit-description", value: editDescription, onChange: (event) => setEditDescription(event.target.value) })] })] }), _jsx(Button, { type: "button", variant: "outline", onClick: saveRole, disabled: saving || editName.trim().length < 2, children: "Save role details" }), _jsxs("div", { className: "flex flex-wrap gap-3 text-xs text-gray-500", children: [_jsxs("span", { children: [selectedIds.length, " selected - ", permissions.length, " registered"] }), blockedCount > 0 && (_jsxs("span", { children: [blockedCount, " blocked by platform ceiling"] }))] }), loadingPermissions ? (_jsx("p", { className: "text-sm text-gray-500", children: "Loading permissions..." })) : (_jsx("div", { className: "max-h-[420px] space-y-4 overflow-y-auto pr-1", children: grouped.map(([moduleCode, items]) => (_jsxs("div", { children: [_jsx("p", { className: "mb-2 text-xs font-semibold uppercase tracking-wide text-gray-500", children: moduleCode }), _jsx("div", { className: "space-y-1", children: items.map((permission) => {
                                                            const checked = selectedIds.includes(permission.id);
                                                            return (_jsxs("label", { className: `flex items-start gap-3 rounded-md border px-3 py-2 ${permission.blocked_reason
                                                                    ? "border-gray-100 bg-gray-50 opacity-70"
                                                                    : "border-gray-200"}`, children: [_jsx("input", { type: "checkbox", checked: checked, disabled: Boolean(permission.blocked_reason) || saving, onChange: () => togglePermission(permission), className: "mt-0.5 h-4 w-4" }), _jsxs("span", { className: "min-w-0 flex-1", children: [_jsx("span", { className: "block text-sm font-medium text-gray-900", children: permission.code }), _jsx("span", { className: "block text-xs text-gray-500", children: permission.description ||
                                                                                    permission.feature_code ||
                                                                                    "" }), permission.blocked_reason && (_jsx("span", { className: "mt-1 block text-xs text-amber-700", children: REASON_LABELS[permission.blocked_reason] ||
                                                                                    permission.blocked_reason }))] })] }, permission.id));
                                                        }) })] }, moduleCode))) })), _jsx(Button, { type: "button", onClick: savePermissions, disabled: saving, children: saving ? "Saving..." : "Save permissions" })] })) })] })] })] }));
}
