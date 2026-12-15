import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { exampleNumber } from "@/components/numbering/numbering-settings";

function useFeedback() {
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const feedback = (
        <>
            {error && <p className="text-sm text-red-600">{error}</p>}
            {message && <p className="text-sm text-green-600">{message}</p>}
        </>
    );
    return { setError, setMessage, feedback };
}

/** Platform admin view of one institution's admission numbering; the code is editable. */
export function InstitutionNumberingCard({ schoolId }) {
    const { tr } = useI18n();
    const [summary, setSummary] = useState(null);
    const [code, setCode] = useState("");
    const [busy, setBusy] = useState(false);
    const { setError, setMessage, feedback } = useFeedback();

    const load = async () => {
        try {
            const data = await api.get(`/platform/numbering/schools/${schoolId}`);
            setSummary(data);
            setCode(data.institution_code);
        }
        catch (e) {
            setError(e.message || tr("Unable to load admission number settings"));
        }
    };
    useEffect(() => {
        if (schoolId)
            load();
    }, [schoolId]);

    const save = async (event) => {
        event.preventDefault();
        setBusy(true);
        setError(null);
        setMessage(null);
        try {
            await api.put(`/platform/numbering/schools/${schoolId}/institution-code`, { code: code.trim().toUpperCase() });
            setMessage(tr("Institution code saved. Numbers already issued keep their old code."));
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to save"));
        }
        finally {
            setBusy(false);
        }
    };

    return (
        <Card>
            <CardHeader><CardTitle className="text-base">{tr("Admission numbers")}</CardTitle></CardHeader>
            <CardContent className="space-y-4">
                {feedback}
                {summary && (
                    <>
                        <form onSubmit={save} className="grid gap-3 md:grid-cols-[1fr_auto] md:items-end">
                            <div className="space-y-1">
                                <Label htmlFor="institution-code">{tr("Institution code")}</Label>
                                <Input
                                    id="institution-code"
                                    value={code}
                                    maxLength={6}
                                    className="font-mono uppercase"
                                    onChange={(e) => setCode(e.target.value.replace(/[^A-Za-z]/g, "").toUpperCase())}
                                />
                                <p className="text-xs text-gray-500">{tr("1 to 6 letters, unique across the platform.")}</p>
                            </div>
                            <Button type="submit" disabled={busy || !code || code === summary.institution_code}>{tr("Save")}</Button>
                        </form>
                        <p className="text-sm text-gray-600">
                            {tr("Example")}: <span className="font-mono font-semibold">{exampleNumber(summary)}</span>
                        </p>
                        <div className="flex flex-wrap gap-2 text-sm">
                            <span className="text-gray-500">{tr("Branches")}:</span>
                            {summary.branches.length ? summary.branches.map((row) => (
                                <Badge key={row.id} variant="outline">{row.code} · {row.name}</Badge>
                            )) : <span>—</span>}
                        </div>
                        {summary.is_university && (
                            <div className="flex flex-wrap gap-2 text-sm">
                                <span className="text-gray-500">{tr("Schools and faculties")}:</span>
                                {summary.units.length ? summary.units.map((row) => (
                                    <Badge key={row.id} variant="outline">{row.code} · {tr(row.name)}</Badge>
                                )) : <span>—</span>}
                            </div>
                        )}
                    </>
                )}
            </CardContent>
        </Card>
    );
}

/** The system list of university schools/faculties and the platform year codes. */
export function PlatformNumberingCard() {
    const { tr } = useI18n();
    const [units, setUnits] = useState([]);
    const [years, setYears] = useState([]);
    const [drafts, setDrafts] = useState({});
    const [name, setName] = useState("");
    const [unitCode, setUnitCode] = useState("");
    const [busy, setBusy] = useState(false);
    const { setError, setMessage, feedback } = useFeedback();

    const load = async () => {
        try {
            const [unitRows, yearRows] = await Promise.all([
                api.get("/platform/numbering/units"),
                api.get("/platform/numbering/academic-years"),
            ]);
            setUnits(unitRows);
            setYears(yearRows);
            setDrafts(Object.fromEntries(yearRows.map((row) => [row.id, row.year_code || ""])));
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
    const addUnit = (event) => {
        event.preventDefault();
        run(async () => {
            await api.post("/platform/numbering/units", { name: name.trim(), code: unitCode.trim() || null });
            setName("");
            setUnitCode("");
        }, tr("School or faculty added"));
    };

    return (
        <Card>
            <CardHeader><CardTitle className="text-base">{tr("Admission numbers")}</CardTitle></CardHeader>
            <CardContent className="space-y-6">
                {feedback}
                <div className="space-y-3">
                    <h3 className="text-sm font-semibold">{tr("Year codes")}</h3>
                    {years.length === 0 ? <p className="text-sm text-gray-500">{tr("No platform academic years yet.")}</p> : (
                        <div className="space-y-2">
                            {years.map((row) => (
                                <div key={row.id} className="flex items-center gap-3 text-sm">
                                    <span className="w-28">{row.academic_year}</span>
                                    <Input
                                        className="w-20 font-mono"
                                        maxLength={2}
                                        value={drafts[row.id] ?? ""}
                                        onChange={(e) => setDrafts((current) => ({ ...current, [row.id]: e.target.value.replace(/\D/g, "") }))}
                                    />
                                    <Button
                                        type="button"
                                        size="sm"
                                        variant="outline"
                                        disabled={busy || (drafts[row.id] || "").length !== 2 || drafts[row.id] === row.year_code}
                                        onClick={() => run(() => api.put(`/platform/numbering/academic-years/${row.id}/code`, { year_code: drafts[row.id] }), tr("Year code saved"))}
                                    >
                                        {tr("Save")}
                                    </Button>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
                <div className="space-y-3">
                    <h3 className="text-sm font-semibold">{tr("University schools and faculties (system list)")}</h3>
                    <div className="divide-y rounded-md border">
                        {units.map((row) => (
                            <div key={row.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                                <div className="flex items-center gap-3">
                                    <Badge variant="outline" className="font-mono">{row.code}</Badge>
                                    <span className={row.is_active ? "" : "text-gray-400 line-through"}>{tr(row.name)}</span>
                                </div>
                                <Button
                                    type="button"
                                    size="sm"
                                    variant="outline"
                                    disabled={busy}
                                    onClick={() => run(() => api.patch(`/platform/numbering/units/${row.id}`, { is_active: !row.is_active }), tr("School or faculty updated"))}
                                >
                                    {row.is_active ? tr("Deactivate") : tr("Activate")}
                                </Button>
                            </div>
                        ))}
                    </div>
                    <form onSubmit={addUnit} className="grid gap-3 md:grid-cols-[2fr_1fr_auto] md:items-end">
                        <div className="space-y-1">
                            <Label htmlFor="system-unit-name">{tr("Name")}</Label>
                            <Input id="system-unit-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Veterinary Medicine" />
                        </div>
                        <div className="space-y-1">
                            <Label htmlFor="system-unit-code">{tr("Code (optional)")}</Label>
                            <Input
                                id="system-unit-code"
                                className="font-mono uppercase"
                                maxLength={4}
                                value={unitCode}
                                onChange={(e) => setUnitCode(e.target.value.replace(/[^A-Za-z]/g, "").toUpperCase())}
                                placeholder="VET"
                            />
                        </div>
                        <Button type="submit" disabled={busy || name.trim().length < 2}>{tr("Add")}</Button>
                    </form>
                </div>
            </CardContent>
        </Card>
    );
}
