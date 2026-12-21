import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MemberBranchesCard } from "@/components/branches/member-branches";
const SCOPE_TYPES = [
    "TENANT",
    "FACULTY",
    "DEPARTMENT",
    "CLASS",
    "COURSE",
    "SELF",
    "LINKED",
    "ASSIGNED",
];
export default function InstitutionMembershipsPage() {
    const { user } = useAuthStore();
    const isFrench = user?.language !== "EN";
    const [members, setMembers] = useState([]);
    const [identifier, setIdentifier] = useState("");
    const [isPrimary, setIsPrimary] = useState(false);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [roleMember, setRoleMember] = useState(null);
    const [memberRoles, setMemberRoles] = useState([]);
    const [memberRoleIds, setMemberRoleIds] = useState([]);
    const [loadingRoles, setLoadingRoles] = useState(false);
    const [savingRoles, setSavingRoles] = useState(false);
    const [permissions, setPermissions] = useState([]);
    const [overrides, setOverrides] = useState([]);
    const [scopes, setScopes] = useState([]);
    const [loadingAccess, setLoadingAccess] = useState(false);
    const [savingOverrides, setSavingOverrides] = useState(false);
    const [savingScopes, setSavingScopes] = useState(false);
    const loadMembers = async () => {
        setLoading(true);
        setError(null);
        try {
            setMembers(await api.get("/institution/memberships"));
        }
        catch (e) {
            setError(e.message || "Unable to load members");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        loadMembers();
    }, []);
    const addMember = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            await api.post("/institution/memberships", {
                identifier,
                is_primary: isPrimary,
            });
            setIdentifier("");
            setIsPrimary(false);
            setMessage(tx("common.member-added"));
            await loadMembers();
        }
        catch (e) {
            setError(e.message || "Unable to add member");
        }
        finally {
            setSaving(false);
        }
    };
    const setPrimary = async (member) => {
        setError(null);
        try {
            await api.patch(`/institution/memberships/${member.id}`, { is_primary: true });
            setMembers((current) => current.map((entry) => entry.user_id === member.user_id
                ? { ...entry, is_primary: entry.id === member.id }
                : entry));
        }
        catch (e) {
            setError(e.message || "Unable to update member");
        }
    };
    const deactivate = async (member) => {
        setError(null);
        try {
            await api.delete(`/institution/memberships/${member.id}`);
            setMembers((current) => current.map((entry) => entry.id === member.id ? { ...entry, status: "INACTIVE", is_primary: false } : entry));
            if (roleMember?.id === member.id) {
                setRoleMember(null);
                setMemberRoles([]);
                setMemberRoleIds([]);
            }
        }
        catch (e) {
            setError(e.message || "Unable to deactivate member");
        }
    };
    const openRoles = async (member) => {
        setRoleMember(member);
        setLoadingRoles(true);
        setLoadingAccess(true);
        setError(null);
        setMessage(null);
        try {
            const [rolesData, overridesData, scopesData, permissionData] = await Promise.all([
                api.get(`/institution/memberships/${member.id}/roles`),
                api.get(`/institution/memberships/${member.id}/overrides`),
                api.get(`/institution/memberships/${member.id}/scopes`),
                api.get("/institution/permissions"),
            ]);
            setMemberRoles(rolesData.roles);
            setMemberRoleIds(rolesData.roles.filter((role) => role.assigned).map((role) => role.id));
            setPermissions(permissionData);
            setOverrides(overridesData.overrides.map((override) => ({
                permission_id: override.permission_id,
                effect: override.effect,
                reason: override.reason ?? "",
                expires_at: override.expires_at
                    ? override.expires_at.slice(0, 16)
                    : "",
            })));
            setScopes(scopesData.scopes.map((scope) => ({
                permission_id: scope.permission_id,
                scope_type: scope.scope_type,
                scope_id: scope.scope_id ?? "",
            })));
        }
        catch (e) {
            setError(e.message || "Unable to load member roles");
        }
        finally {
            setLoadingRoles(false);
            setLoadingAccess(false);
        }
    };
    const toggleRole = (roleId) => {
        setMemberRoleIds((current) => current.includes(roleId)
            ? current.filter((id) => id !== roleId)
            : [...current, roleId]);
    };
    const saveRoles = async () => {
        if (!roleMember)
            return;
        if (memberRoleIds.length === 0) {
            setError(tx("validation.at-least-one-role-must-remain-assigned"));
            return;
        }
        setSavingRoles(true);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/institution/memberships/${roleMember.id}/roles`, {
                role_ids: memberRoleIds,
            });
            setMessage(tx("roles.roles-updated"));
            await openRoles(roleMember);
        }
        catch (e) {
            setError(e.message || "Unable to update member roles");
        }
        finally {
            setSavingRoles(false);
        }
    };
    const addOverride = () => {
        const permissionId = permissions[0]?.id;
        if (!permissionId)
            return;
        setOverrides((current) => [
            ...current,
            {
                permission_id: permissionId,
                effect: "ALLOW",
                reason: "",
                expires_at: "",
            },
        ]);
    };
    const updateOverride = (index, patch) => {
        setOverrides((current) => current.map((entry, entryIndex) => entryIndex === index ? { ...entry, ...patch } : entry));
    };
    const removeOverride = (index) => {
        setOverrides((current) => current.filter((_, entryIndex) => entryIndex !== index));
    };
    const saveOverrides = async () => {
        if (!roleMember)
            return;
        setSavingOverrides(true);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/institution/memberships/${roleMember.id}/overrides`, {
                overrides: overrides.map((entry) => ({
                    permission_id: entry.permission_id,
                    effect: entry.effect,
                    reason: entry.reason.trim() || null,
                    expires_at: entry.expires_at
                        ? new Date(entry.expires_at).toISOString()
                        : null,
                })),
            });
            setMessage(tx("common.overrides-saved"));
            await openRoles(roleMember);
        }
        catch (e) {
            setError(e.message || "Unable to save overrides");
        }
        finally {
            setSavingOverrides(false);
        }
    };
    const addScope = () => {
        const permissionId = permissions[0]?.id;
        if (!permissionId)
            return;
        setScopes((current) => [
            ...current,
            { permission_id: permissionId, scope_type: "TENANT", scope_id: "" },
        ]);
    };
    const updateScope = (index, patch) => {
        setScopes((current) => current.map((entry, entryIndex) => entryIndex === index ? { ...entry, ...patch } : entry));
    };
    const removeScope = (index) => {
        setScopes((current) => current.filter((_, entryIndex) => entryIndex !== index));
    };
    const saveScopes = async () => {
        if (!roleMember)
            return;
        const missing = scopes.find((entry) => ["FACULTY", "DEPARTMENT", "CLASS", "COURSE"].includes(entry.scope_type) && !entry.scope_id.trim());
        if (missing) {
            setError(isFrench
                ? `Identifiant requis pour la portée ${missing.scope_type}.`
                : `Scope ID is required for ${missing.scope_type}.`);
            return;
        }
        setSavingScopes(true);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/institution/memberships/${roleMember.id}/scopes`, {
                scopes: scopes.map((entry) => ({
                    permission_id: entry.permission_id,
                    scope_type: entry.scope_type,
                    scope_id: entry.scope_id.trim() || null,
                })),
            });
            setMessage(tx("common.scopes-saved"));
            await openRoles(roleMember);
        }
        catch (e) {
            setError(e.message || "Unable to save scopes");
        }
        finally {
            setSavingScopes(false);
        }
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.institution-members") }), _jsx("p", { className: "text-gray-600", children: tx("common.associate-existing-users-with-this-institution") })] }), error && _jsx("p", { className: "text-sm text-red-600", children: error }), message && _jsx("p", { className: "text-sm text-green-600", children: message }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("platform.add-a-member") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: addMember, className: "flex flex-col gap-4 sm:flex-row sm:items-end", children: [_jsxs("div", { className: "flex-1 space-y-2", children: [_jsx(Label, { htmlFor: "identifier", children: tx("common.email-or-phone") }), _jsx(Input, { id: "identifier", value: identifier, onChange: (event) => setIdentifier(event.target.value), placeholder: "user@example.com", required: true })] }), _jsxs("label", { className: "flex items-center gap-2 pb-2 text-sm text-gray-600", children: [_jsx("input", { type: "checkbox", checked: isPrimary, onChange: (event) => setIsPrimary(event.target.checked) }), tx("common.primary-institution")] }), _jsx(Button, { type: "submit", disabled: saving, children: saving
                                        ? tx("common.adding")
                                        : tx("common.add") })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("common.current-members") }) }), _jsx(CardContent, { children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : members.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.no-members-yet") })) : (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-left text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2", children: tx("common.user") }), _jsx("th", { className: "px-3 py-2", children: tx("common.role") }), _jsx("th", { className: "px-3 py-2", children: tx("common.status") }), _jsx("th", { className: "px-3 py-2 text-right", children: tx("common.actions") })] }) }), _jsx("tbody", { children: members.map((member) => (_jsxs("tr", { className: "border-b last:border-0", children: [_jsxs("td", { className: "px-3 py-3", children: [_jsxs("div", { className: "font-medium text-gray-900", children: [member.user_name, member.is_primary && (_jsx(Badge, { variant: "outline", className: "ml-2", children: tx("common.primary") }))] }), _jsx("div", { className: "text-xs text-gray-500", children: member.user_email || member.user_phone || `#${member.user_id}` })] }), _jsx("td", { className: "px-3 py-3", children: member.user_role.replace(/_/g, " ") }), _jsx("td", { className: "px-3 py-3", children: _jsx(Badge, { variant: member.status === "ACTIVE" ? "default" : "secondary", children: member.status }) }), _jsx("td", { className: "px-3 py-3", children: _jsxs("div", { className: "flex justify-end gap-2", children: [member.status === "ACTIVE" && (_jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => openRoles(member), children: tx("common.roles") })), member.status === "ACTIVE" && !member.is_primary && (_jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => setPrimary(member), children: tx("common.set-primary") })), member.status === "ACTIVE" && (_jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => deactivate(member), children: tx("common.deactivate") }))] }) })] }, member.id))) })] }) })) })] }), roleMember && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsxs(CardTitle, { className: "text-base", children: [tx("roles.roles-for"), " ", roleMember.user_name] }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => setRoleMember(null), children: tx("common.close") })] }) }), _jsx(CardContent, { className: "space-y-3", children: loadingRoles ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : (_jsxs(_Fragment, { children: [_jsx("p", { className: "text-xs text-gray-500", children: tx("roles.multiple-roles-can-be-combined-system-roles-are-shared-and") }), _jsx("div", { className: "grid gap-2 md:grid-cols-2", children: memberRoles.map((role) => (_jsxs("label", { className: "flex items-start gap-3 rounded-md border border-gray-200 px-3 py-2", children: [_jsx("input", { type: "checkbox", checked: memberRoleIds.includes(role.id), onChange: () => toggleRole(role.id), className: "mt-0.5 h-4 w-4" }), _jsxs("span", { className: "min-w-0", children: [_jsx("span", { className: "block text-sm font-medium text-gray-900", children: role.name }), _jsxs("span", { className: "block text-xs text-gray-500", children: [role.code, " \u00B7", " ", role.is_system
                                                                ? tx("common.system")
                                                                : tx("common.custom")] })] })] }, role.id))) }), _jsx(Button, { type: "button", onClick: saveRoles, disabled: savingRoles || memberRoleIds.length === 0, children: savingRoles
                                        ? tx("common.saving")
                                        : tx("roles.save-roles") }), loadingAccess ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : (_jsxs("div", { className: "space-y-6 border-t pt-4", children: [_jsxs("div", { className: "space-y-3", children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsxs("div", { children: [_jsx("p", { className: "text-sm font-semibold text-gray-900", children: tx("common.overrides") }), _jsx("p", { className: "text-xs text-gray-500", children: tx("roles.an-allow-override-adds-access-allowed-by-platform-and-institution") })] }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: addOverride, disabled: permissions.length === 0, children: tx("common.add") })] }), overrides.length === 0 ? (_jsx("p", { className: "text-xs text-gray-500", children: tx("common.no-overrides-configured") })) : (_jsx("div", { className: "space-y-2", children: overrides.map((entry, index) => (_jsxs("div", { className: "grid gap-2 rounded-md border border-gray-200 p-2 md:grid-cols-[1.4fr_0.7fr_1fr_1fr_auto]", children: [_jsx("select", { value: entry.permission_id, onChange: (event) => updateOverride(index, {
                                                                    permission_id: Number(event.target.value),
                                                                }), className: "h-9 rounded-md border border-input bg-white px-2 text-xs", children: permissions.map((permission) => (_jsxs("option", { value: permission.id, children: [permission.code, permission.blocked_reason ? " (blocked)" : ""] }, permission.id))) }), _jsxs("select", { value: entry.effect, onChange: (event) => updateOverride(index, {
                                                                    effect: event.target.value,
                                                                }), className: "h-9 rounded-md border border-input bg-white px-2 text-xs", children: [_jsx("option", { value: "ALLOW", children: "ALLOW" }), _jsx("option", { value: "DENY", children: "DENY" })] }), _jsx(Input, { value: entry.reason, onChange: (event) => updateOverride(index, {
                                                                    reason: event.target.value,
                                                                }), placeholder: tx("common.reason-2") }), _jsx(Input, { type: "datetime-local", value: entry.expires_at, onChange: (event) => updateOverride(index, {
                                                                    expires_at: event.target.value,
                                                                }) }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => removeOverride(index), children: tx("common.remove") })] }, `${entry.permission_id}-${index}`))) })), _jsx(Button, { type: "button", onClick: saveOverrides, disabled: savingOverrides, children: savingOverrides
                                                        ? tx("common.saving")
                                                        : tx("common.save-overrides") })] }), _jsxs("div", { className: "space-y-3", children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsxs("div", { children: [_jsx("p", { className: "text-sm font-semibold text-gray-900", children: tx("roles.scopes") }), _jsx("p", { className: "text-xs text-gray-500", children: tx("roles.limit-a-permission-to-a-faculty-department-class-or-course") })] }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: addScope, disabled: permissions.length === 0, children: tx("common.add") })] }), scopes.length === 0 ? (_jsx("p", { className: "text-xs text-gray-500", children: tx("roles.no-scopes-configured") })) : (_jsx("div", { className: "space-y-2", children: scopes.map((entry, index) => {
                                                        const idRequired = [
                                                            "FACULTY",
                                                            "DEPARTMENT",
                                                            "CLASS",
                                                            "COURSE",
                                                        ].includes(entry.scope_type);
                                                        return (_jsxs("div", { className: "grid gap-2 rounded-md border border-gray-200 p-2 md:grid-cols-[1.4fr_0.8fr_1fr_auto]", children: [_jsx("select", { value: entry.permission_id, onChange: (event) => updateScope(index, {
                                                                        permission_id: Number(event.target.value),
                                                                    }), className: "h-9 rounded-md border border-input bg-white px-2 text-xs", children: permissions.map((permission) => (_jsxs("option", { value: permission.id, children: [permission.code, permission.scope_supported
                                                                                ? ""
                                                                                : " (unscoped)"] }, permission.id))) }), _jsx("select", { value: entry.scope_type, onChange: (event) => {
                                                                        const scopeType = event.target
                                                                            .value;
                                                                        updateScope(index, {
                                                                            scope_type: scopeType,
                                                                            scope_id: [
                                                                                "TENANT",
                                                                                "SELF",
                                                                                "LINKED",
                                                                                "ASSIGNED",
                                                                            ].includes(scopeType)
                                                                                ? ""
                                                                                : entry.scope_id,
                                                                        });
                                                                    }, className: "h-9 rounded-md border border-input bg-white px-2 text-xs", children: SCOPE_TYPES.map((scopeType) => (_jsx("option", { value: scopeType, children: scopeType }, scopeType))) }), _jsx(Input, { value: entry.scope_id, onChange: (event) => updateScope(index, {
                                                                        scope_id: event.target.value,
                                                                    }), disabled: !idRequired, placeholder: idRequired
                                                                        ? tx("common.scope-id")
                                                                        : tx("common.not-required") }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => removeScope(index), children: tx("common.remove") })] }, `${entry.permission_id}-${entry.scope_type}-${index}`));
                                                    }) })), _jsx(Button, { type: "button", onClick: saveScopes, disabled: savingScopes, children: savingScopes
                                                        ? tx("common.saving")
                                                        : tx("roles.save-scopes") })] })] }))] })) })] })), _jsx(MemberBranchesCard, { member: roleMember })] }));
}
