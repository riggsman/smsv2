import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const SELECT = "flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500";

/** TS + K + 26 + ENG + 0001, as the backend builds it. */
export function exampleNumber(summary, branch, unit) {
    if (!summary)
        return "";
    const year = summary.current_year_code || "26";
    return `${summary.institution_code}${branch?.code || ""}${year}${summary.is_university ? unit?.code || "ENG" : ""}0001`;
}

function CodeList({ rows, empty, canEdit, onToggle, busy }) {
    const { tr } = useI18n();
    if (!rows.length)
        return <p className="text-sm text-gray-500">{empty}</p>;
    return (
        <div className="divide-y rounded-md border">
            {rows.map((row) => (
                <div key={row.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                    <div className="flex items-center gap-3">
                        <Badge variant="outline" className="font-mono">{row.code}</Badge>
                        <span className={row.is_active ? "" : "text-gray-400 line-through"}>{row.name}</span>
                        {row.city ? <span className="text-gray-500">· {row.city}</span> : null}
                    </div>
                    {canEdit ? (
                        <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => onToggle(row)}>
                            {row.is_active ? tr("Deactivate") : tr("Activate")}
                        </Button>
                    ) : (
                        <Badge variant={row.is_active ? "default" : "secondary"}>{row.is_active ? tr("Active") : tr("Inactive")}</Badge>
                    )}
                </div>
            ))}
        </div>
    );
}

/**
 * Admission number settings of the signed-in user's institution:
 * institution code, year codes, branches and (universities) schools/faculties.
 */
export function NumberingSettings({ canEdit }) {
    const { tr } = useI18n();
    const [summary, setSummary] = useState(null);
    const [catalog, setCatalog] = useState([]);
    const [branchName, setBranchName] = useState("");
    const [branchCity, setBranchCity] = useState("");
    const [catalogId, setCatalogId] = useState("");
    const [customUnit, setCustomUnit] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const load = async () => {
        try {
            const data = await api.get("/institution/numbering");
            setSummary(data);
            if (data.is_university)
                setCatalog(await api.get("/institution/numbering/units/catalog"));
        }
        catch (e) {
            setError(e.message || tr("Unable to load admission number settings"));
        }
    };
    useEffect(() => {
        load();
    }, []);

    const run = async (action, done) => {
        setBusy(true);
        setError(null);
        setMessage(null);
        try {
            await action();
            setMessage(done);
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to save"));
        }
        finally {
            setBusy(false);
        }
    };

    const addBranch = (event) => {
        event.preventDefault();
        if (!branchName.trim())
            return;
        run(async () => {
            await api.post("/institution/numbering/branches", { name: branchName.trim(), city: branchCity.trim() || null });
            setBranchName("");
            setBranchCity("");
        }, tr("Branch added"));
    };
    const toggleBranch = (row) => run(
        () => api.patch(`/institution/numbering/branches/${row.id}`, { is_active: !row.is_active }),
        tr("Branch updated"),
    );
    const addUnit = (event) => {
        event.preventDefault();
        const body = catalogId ? { catalog_id: Number(catalogId) } : customUnit.trim() ? { name: customUnit.trim() } : null;
        if (!body)
            return;
        run(async () => {
            await api.post("/institution/numbering/units", body);
            setCatalogId("");
            setCustomUnit("");
        }, tr("School or faculty added"));
    };
    const toggleUnit = (row) => run(
        () => api.patch(`/institution/numbering/units/${row.id}`, { is_active: !row.is_active }),
        tr("School or faculty updated"),
    );

    if (!summary) {
        return (
            <Card>
                <CardHeader><CardTitle className="text-base">{tr("Admission numbers")}</CardTitle></CardHeader>
                <CardContent>{error ? <p className="text-sm text-red-600">{error}</p> : <p className="text-sm text-gray-500">{tr("Loading...")}</p>}</CardContent>
            </Card>
        );
    }
    const firstBranch = summary.branches.find((row) => row.is_active);
    const firstUnit = summary.units.find((row) => row.is_active);
    return (
        <Card>
            <CardHeader>
                <CardTitle className="text-base">{tr("Admission numbers")}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
                {error && <p className="text-sm text-red-600">{error}</p>}
                {message && <p className="text-sm text-green-600">{message}</p>}

                <div className="grid gap-4 md:grid-cols-3">
                    <div className="rounded-md border p-3">
                        <p className="text-xs uppercase text-gray-500">{tr("Institution code")}</p>
                        <p className="font-mono text-xl font-semibold">{summary.institution_code}</p>
                        <p className="text-xs text-gray-500">{tr("Set by the platform administrator.")}</p>
                    </div>
                    <div className="rounded-md border p-3">
                        <p className="text-xs uppercase text-gray-500">{tr("Current academic year")}</p>
                        <p className="text-xl font-semibold">
                            {summary.current_academic_year || "—"}
                            {summary.current_year_code ? <span className="ml-2 font-mono text-base text-gray-600">({summary.current_year_code})</span> : null}
                        </p>
                    </div>
                    <div className="rounded-md border p-3">
                        <p className="text-xs uppercase text-gray-500">{tr("Example")}</p>
                        <p className="font-mono text-xl font-semibold">{exampleNumber(summary)}</p>
                        {firstBranch || (summary.is_university && firstUnit) ? (
                            <p className="font-mono text-sm text-gray-600">{exampleNumber(summary, firstBranch, firstUnit)}</p>
                        ) : null}
                    </div>
                </div>
                <p className="text-sm text-gray-600">
                    {summary.is_university
                        ? tr("Format: institution code, branch code (if any), year code, school or faculty code, then a 4-digit serial.")
                        : tr("Format: institution code, branch code (if any), year code, then a 4-digit serial.")}
                    {" "}
                    {tr("Each branch, year and school or faculty has its own serial, starting at 0001.")}
                </p>

                {summary.years.length > 0 && (
                    <div className="space-y-2">
                        <h3 className="text-sm font-semibold">{tr("Year codes")}</h3>
                        <div className="flex flex-wrap gap-2">
                            {summary.years.map((year) => (
                                <Badge key={year.academic_year} variant="outline">
                                    {year.academic_year} → <span className="ml-1 font-mono">{year.year_code || "—"}</span>
                                </Badge>
                            ))}
                        </div>
                    </div>
                )}

                <div className="space-y-3">
                    <h3 className="text-sm font-semibold">{tr("Branches")}</h3>
                    <CodeList
                        rows={summary.branches}
                        empty={tr("No branches. Numbers have no branch code.")}
                        canEdit={canEdit}
                        busy={busy}
                        onToggle={toggleBranch}
                    />
                    {canEdit && (
                        <form onSubmit={addBranch} className="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
                            <div className="space-y-1">
                                <Label htmlFor="branch-name">{tr("Branch name")}</Label>
                                <Input id="branch-name" value={branchName} onChange={(e) => setBranchName(e.target.value)} placeholder="Kumba" />
                            </div>
                            <div className="space-y-1">
                                <Label htmlFor="branch-city">{tr("City")}</Label>
                                <Input id="branch-city" value={branchCity} onChange={(e) => setBranchCity(e.target.value)} />
                            </div>
                            <Button type="submit" disabled={busy || !branchName.trim()}>{tr("Add branch")}</Button>
                        </form>
                    )}
                    {canEdit && <p className="text-xs text-gray-500">{tr("The code is generated from the name and never changes, so issued numbers keep their meaning.")}</p>}
                </div>

                {summary.is_university && (
                    <div className="space-y-3">
                        <h3 className="text-sm font-semibold">{tr("Schools and faculties")}</h3>
                        <CodeList
                            rows={summary.units}
                            empty={tr("No schools or faculties yet. Add one before admitting students.")}
                            canEdit={canEdit}
                            busy={busy}
                            onToggle={toggleUnit}
                        />
                        {canEdit && (
                            <form onSubmit={addUnit} className="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
                                <div className="space-y-1">
                                    <Label htmlFor="unit-catalog">{tr("From the system list")}</Label>
                                    <select id="unit-catalog" className={SELECT} value={catalogId} onChange={(e) => { setCatalogId(e.target.value); setCustomUnit(""); }}>
                                        <option value="">—</option>
                                        {catalog.filter((row) => !row.added).map((row) => (
                                            <option key={row.id} value={row.id}>{row.code} · {tr(row.name)}</option>
                                        ))}
                                    </select>
                                </div>
                                <div className="space-y-1">
                                    <Label htmlFor="unit-custom">{tr("Or a name not in the list")}</Label>
                                    <Input id="unit-custom" value={customUnit} disabled={Boolean(catalogId)} onChange={(e) => setCustomUnit(e.target.value)} placeholder="Health Sciences" />
                                </div>
                                <Button type="submit" disabled={busy || (!catalogId && !customUnit.trim())}>{tr("Add")}</Button>
                            </form>
                        )}
                    </div>
                )}
            </CardContent>
        </Card>
    );
}
