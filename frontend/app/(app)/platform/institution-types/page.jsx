import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
export default function InstitutionTypesPage() {
    const [types, setTypes] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [saving, setSaving] = useState(false);
    const [editingId, setEditingId] = useState(null);
    const [code, setCode] = useState("");
    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const loadTypes = async () => {
        setLoading(true);
        setError(null);
        try {
            setTypes(await api.get("/platform/institution-types"));
        }
        catch (e) {
            setError(e.message || "Unable to load institution types");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        loadTypes();
    }, []);
    const resetForm = () => {
        setEditingId(null);
        setCode("");
        setName("");
        setDescription("");
    };
    const submitType = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        try {
            if (editingId) {
                await api.patch(`/platform/institution-types/${editingId}`, { name, description: description || null });
            }
            else {
                await api.post("/platform/institution-types", {
                    code,
                    name,
                    description: description || null,
                });
            }
            resetForm();
            await loadTypes();
        }
        catch (e) {
            setError(e.message ||
                (editingId
                    ? "Unable to update institution type"
                    : "Unable to create institution type"));
        }
        finally {
            setSaving(false);
        }
    };
    const beginEdit = (item) => {
        setEditingId(item.id);
        setCode(item.code);
        setName(item.name);
        setDescription(item.description || "");
    };
    const toggleStatus = async (item) => {
        setError(null);
        try {
            const updated = await api.patch(`/platform/institution-types/${item.id}`, { status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE" });
            setTypes((current) => current.map((entry) => (entry.id === item.id ? updated : entry)));
        }
        catch (e) {
            setError(e.message || "Unable to update institution type");
        }
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("platform.institution-types") }), _jsx("p", { className: "text-gray-600", children: tx("platform.define-the-institution-categories-available-across-the-platform") })] }), error && _jsx("p", { className: "text-sm text-red-600", children: error }), _jsxs("div", { className: "grid gap-6 lg:grid-cols-[360px_1fr]", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: editingId
                                        ? tx("common.edit-type")
                                        : tx("common.new-type") }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: submitType, className: "space-y-4", children: [_jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "type-code", children: tx("common.code") }), _jsx(Input, { id: "type-code", value: code, onChange: (event) => setCode(event.target.value), placeholder: "SECONDARY", disabled: editingId !== null, required: true })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "type-name", children: tx("common.name") }), _jsx(Input, { id: "type-name", value: name, onChange: (event) => setName(event.target.value), required: true })] }), _jsxs("div", { className: "space-y-2", children: [_jsx(Label, { htmlFor: "type-description", children: tx("common.description") }), _jsx("textarea", { id: "type-description", value: description, onChange: (event) => setDescription(event.target.value), rows: 3, className: "flex w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500" })] }), _jsxs("div", { className: "flex gap-2", children: [_jsx(Button, { type: "submit", disabled: saving, className: "flex-1", children: saving
                                                        ? tx("common.saving")
                                                        : editingId
                                                            ? tx("common.save")
                                                            : tx("common.add-type") }), editingId && (_jsx(Button, { type: "button", variant: "outline", onClick: resetForm, children: tx("common.cancel") }))] })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("platform.configured-types") }) }), _jsx(CardContent, { children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : types.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("platform.no-institution-types-configured") })) : (_jsx("div", { className: "space-y-3", children: types.map((item) => (_jsxs("div", { className: "flex flex-col gap-3 rounded-lg border p-4 sm:flex-row sm:items-center sm:justify-between", children: [_jsxs("div", { className: "min-w-0", children: [_jsxs("div", { className: "flex items-center gap-2", children: [_jsx("span", { className: "font-medium text-gray-900", children: item.name }), _jsx(Badge, { variant: "outline", children: item.code }), _jsx(Badge, { variant: item.status === "ACTIVE" ? "default" : "secondary", children: item.status })] }), item.description && (_jsx("p", { className: "mt-1 text-sm text-gray-500", children: item.description }))] }), _jsxs("div", { className: "flex gap-2", children: [_jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => beginEdit(item), children: tx("common.edit") }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => toggleStatus(item), children: item.status === "ACTIVE"
                                                            ? tx("common.deactivate")
                                                            : tx("common.activate") })] })] }, item.id))) })) })] })] })] }));
}
