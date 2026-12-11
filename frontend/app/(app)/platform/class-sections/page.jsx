import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { tx } from "@/lib/i18n/translate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function ClassSectionsPage() {
    const [sections, setSections] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [saving, setSaving] = useState(false);
    const [editingId, setEditingId] = useState(null);
    const [code, setCode] = useState("");
    const [name, setName] = useState("");
    const [description, setDescription] = useState("");

    const loadSections = async () => {
        setLoading(true);
        setError(null);
        try {
            setSections(await api.get("/platform/class-sections"));
        }
        catch (e) {
            setError(e.message || "Unable to load class sections");
        }
        finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        loadSections();
    }, []);

    const resetForm = () => {
        setEditingId(null);
        setCode("");
        setName("");
        setDescription("");
    };

    const submitSection = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        try {
            if (editingId) {
                await api.patch(`/platform/class-sections/${editingId}`, {
                    name,
                    description: description || null,
                });
            }
            else {
                await api.post("/platform/class-sections", {
                    code,
                    name,
                    description: description || null,
                });
            }
            resetForm();
            await loadSections();
        }
        catch (e) {
            setError(e.message || (editingId ? "Unable to update class section" : "Unable to create class section"));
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
            const updated = await api.patch(`/platform/class-sections/${item.id}`, {
                status: item.status === "ACTIVE" ? "INACTIVE" : "ACTIVE",
            });
            setSections((current) => current.map((entry) => (entry.id === item.id ? updated : entry)));
        }
        catch (e) {
            setError(e.message || "Unable to update class section");
        }
    };

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold">{tx("platform.class-sections")}</h1>
                <p className="text-gray-600">{tx("platform.define-the-language-sections-schools-can-assign-to-classes")}</p>
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
                <Card>
                    <CardHeader>
                        <CardTitle className="text-base">
                            {editingId ? tx("common.edit-section") : tx("common.new-section")}
                        </CardTitle>
                    </CardHeader>
                    <CardContent>
                        <form onSubmit={submitSection} className="space-y-4">
                            <div className="space-y-2">
                                <Label htmlFor="section-code">{tx("common.code")}</Label>
                                <Input
                                    id="section-code"
                                    value={code}
                                    onChange={(event) => setCode(event.target.value)}
                                    placeholder="FR"
                                    disabled={editingId !== null}
                                    required
                                    maxLength={20}
                                />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="section-name">{tx("common.name")}</Label>
                                <Input
                                    id="section-name"
                                    value={name}
                                    onChange={(event) => setName(event.target.value)}
                                    required
                                />
                            </div>
                            <div className="space-y-2">
                                <Label htmlFor="section-description">{tx("common.description")}</Label>
                                <textarea
                                    id="section-description"
                                    value={description}
                                    onChange={(event) => setDescription(event.target.value)}
                                    rows={3}
                                    className="flex w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                                />
                            </div>
                            <div className="flex gap-2">
                                <Button type="submit" disabled={saving} className="flex-1">
                                    {saving ? tx("common.saving") : editingId ? tx("common.save") : tx("common.add-section")}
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
                        <CardTitle className="text-base">{tx("platform.configured-sections")}</CardTitle>
                    </CardHeader>
                    <CardContent>
                        {loading ? (
                            <p className="text-sm text-gray-500">{tx("common.loading")}</p>
                        ) : sections.length === 0 ? (
                            <p className="text-sm text-gray-500">{tx("platform.no-class-sections-configured")}</p>
                        ) : (
                            <div className="space-y-3">
                                {sections.map((item) => (
                                    <div key={item.id} className="flex flex-col gap-3 rounded-lg border p-4 sm:flex-row sm:items-center sm:justify-between">
                                        <div className="min-w-0">
                                            <div className="flex items-center gap-2">
                                                <span className="font-medium text-gray-900">{item.name}</span>
                                                <Badge variant="outline">{item.code}</Badge>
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
