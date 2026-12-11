import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { tx } from "@/lib/i18n/translate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function ClassFormsPage() {
    const [forms, setForms] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [saving, setSaving] = useState(false);
    const [editingId, setEditingId] = useState(null);
    const [cycle, setCycle] = useState("");
    const [name, setName] = useState("");
    const [description, setDescription] = useState("");
    const [sortOrder, setSortOrder] = useState(0);

    const loadForms = async () => {
        setLoading(true);
        setError(null);
        try {
            setForms(await api.get("/platform/class-forms"));
        }
        catch (e) {
            setError(e.message || "Unable to load class forms");
        }
        finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        loadForms();
    }, []);

    const resetForm = () => {
        setEditingId(null);
        setCycle("");
        setName("");
        setDescription("");
        setSortOrder(0);
    };

    const submitForm = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        try {
            const body = {
                cycle,
                name,
                description: description || null,
                sort_order: Number(sortOrder) || 0,
            };
            if (editingId) {
                await api.patch(`/platform/class-forms/${editingId}`, body);
            }
            else {
                await api.post("/platform/class-forms", body);
            }
            resetForm();
            await loadForms();
        }
        catch (e) {
            setError(e.message || (editingId ? "Unable to update class form" : "Unable to create class form"));
        }
        finally {
            setSaving(false);
        }
    };

    const beginEdit = (item) => {
        setEditingId(item.id);
        setCycle(item.cycle);
        setName(item.name);
        setDescription(item.description || "");
        setSortOrder(item.sort_order || 0);
    };

    const toggleStatus = async (item) => {
        setError(null);
        try {
            const updated = await api.patch(`/platform/class-forms/${item.id}`, {
                status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE",
            });
            setForms((current) => current.map((entry) => (entry.id === item.id ? updated : entry)));
        }
        catch (e) {
            setError(e.message || "Unable to update class form");
        }
    };

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold">{tx("platform.class-forms")}</h1>
                <p className="text-gray-600">{tx("platform.define-the-forms-schools-can-create-for-each-cycle")}</p>
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
                <Card>
                    <CardHeader>
                        <CardTitle className="text-base">
                            {editingId ? tx("common.edit-form") : tx("common.new-form")}
                        </CardTitle>
                    </CardHeader>
                    <CardContent>
                        <form onSubmit={submitForm} className="space-y-4">
                            <div className="space-y-2">
                                <Label htmlFor="form-cycle">{tx("common.cycle")}</Label>
                                <Input
                                    id="form-cycle"
                                    value={cycle}
                                    onChange={(event) => setCycle(event.target.value)}
                                    placeholder="1st Cycle"
                                    required
                                    maxLength={50}
                                />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="form-name">{tx("common.name")}</Label>
                                <Input
                                    id="form-name"
                                    value={name}
                                    onChange={(event) => setName(event.target.value)}
                                    placeholder="Form 1"
                                    required
                                    maxLength={50}
                                />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="form-order">{tx("common.order")}</Label>
                                <Input
                                    id="form-order"
                                    type="number"
                                    min={0}
                                    value={sortOrder}
                                    onChange={(event) => setSortOrder(event.target.value)}
                                />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="form-description">{tx("common.description")}</Label>
                                <textarea
                                    id="form-description"
                                    value={description}
                                    onChange={(event) => setDescription(event.target.value)}
                                    rows={3}
                                    className="flex w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                                />
                            </div>
                            <div className="flex gap-2">
                                <Button type="submit" disabled={saving} className="flex-1">
                                    {saving ? tx("common.saving") : editingId ? tx("common.save") : tx("common.add-form")}
                                </Button>
                                {editingId && (
                                    <Button type="button" variant="outline" onClick={resetForm}>
                                        {tx("common.cancel")}
                                    </Button>
                                )}
                            </div>
                        </form>
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader>
                        <CardTitle className="text-base">{tx("platform.configured-forms")}</CardTitle>
                    </CardHeader>
                    <CardContent>
                        {loading ? (
                            <p className="text-sm text-gray-500">{tx("common.loading")}</p>
                        ) : forms.length === 0 ? (
                            <p className="text-sm text-gray-500">{tx("platform.no-class-forms-configured")}</p>
                        ) : (
                            <div className="space-y-3">
                                {forms.map((item) => (
                                    <div key={item.id} className="flex flex-col gap-3 rounded-lg border p-4 sm:flex-row sm:items-center sm:justify-between">
                                        <div className="min-w-0">
                                            <div className="flex items-center gap-2">
                                                <span className="font-medium text-gray-900">{item.name}</span>
                                                <Badge variant="outline">{item.cycle}</Badge>
                                                <Badge variant={item.status === "ACTIVE" ? "default" : "secondary"}>{item.status}</Badge>
                                            </div>
                                            {item.description && <p className="mt-1 text-sm text-gray-500">{item.description}</p>}
                                        </div>
                                        <div className="flex gap-2">
                                            <Button type="button" variant="outline" size="sm" onClick={() => beginEdit(item)}>
                                                {tx("common.edit")}
                                            </Button>
                                            <Button type="button" variant="outline" size="sm" onClick={() => toggleStatus(item)}>
                                                {item.status === "ACTIVE" ? tx("common.deactivate") : tx("common.activate")}
                                            </Button>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
