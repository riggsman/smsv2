import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { confirmDialog } from "@/lib/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const KINDS = ["SCHOLARSHIP", "DISCOUNT", "WAIVER", "EXEMPTION", "LIBRARY_FINE"];
const FEE_TYPES = ["", "TUITION", "REGISTRATION", "PTA", "UNIFORM", "EXAM", "OTHER"];
const money = (value) => `${new Intl.NumberFormat("fr-FR").format(value || 0)} XAF`;
const tone = {
    APPROVED: "bg-green-100 text-green-700 border-green-200",
    PENDING: "bg-yellow-100 text-yellow-700 border-yellow-200",
    REJECTED: "bg-gray-100 text-gray-600 border-gray-200",
    REVOKED: "bg-gray-100 text-gray-600 border-gray-200",
};
const EMPTY = { student_id: "", kind: "SCHOLARSHIP", fee_type: "", mode: "PERCENT", value: "", reason: "", reference: "", approve: false };

/** Discounts, scholarships, waivers, exemptions and library fines on student invoices. */
export function AdjustmentsPanel({ invoices, studentNames, onChanged }) {
    const [rows, setRows] = useState([]);
    const [form, setForm] = useState(EMPTY);
    const [note, setNote] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const load = useCallback(async () => {
        try {
            setRows((await api.get("/fees/adjustments")) || []);
        }
        catch (e) {
            setError(e.message || "Unable to load adjustments");
        }
    }, []);
    useEffect(() => { load(); }, [load]);

    const students = useMemo(() => {
        const ids = [...new Set(invoices.map((invoice) => invoice.student_id).filter(Boolean))];
        return ids.map((id) => ({ id, name: studentNames[id] || `#${id}` })).sort((a, b) => a.name.localeCompare(b.name));
    }, [invoices, studentNames]);

    const run = async (action, success) => {
        setBusy(true);
        setError(null);
        setMessage(null);
        try {
            await action();
            setMessage(success);
            await load();
            onChanged?.();
        }
        catch (e) {
            setError(e.message || "The action failed");
        }
        finally {
            setBusy(false);
        }
    };

    const submit = (event) => {
        event.preventDefault();
        run(() => api.post("/fees/adjustments", {
            student_id: Number(form.student_id),
            kind: form.kind,
            fee_type: form.fee_type || null,
            mode: form.mode,
            value: Number(form.value),
            reason: form.reason.trim(),
            reference: form.reference.trim() || null,
            approve: form.approve,
        }).then(() => setForm(EMPTY)), form.approve ? "Adjustment approved and applied to the invoice." : "Adjustment requested; it waits for approval.");
    };

    const decide = async (row, action) => {
        if (action !== "approve" && !note.trim()) {
            setError("Enter a reason in the field above the list before rejecting or revoking.");
            return;
        }
        if (action === "revoke") {
            const ok = await confirmDialog({
                title: "Revoke this adjustment?",
                message: `The invoice goes back up by ${money(row.amount)}.`,
                tone: "warning",
                confirmLabel: "Revoke",
                cancelLabel: "Cancel",
            });
            if (!ok)
                return;
        }
        run(() => api.post(`/fees/adjustments/${row.id}/${action}`, { note: note.trim() || null }), `Adjustment ${action === "approve" ? "approved" : action === "reject" ? "rejected" : "revoked"}.`);
    };

    const set = (key) => (event) => setForm({ ...form, [key]: event.target.type === "checkbox" ? event.target.checked : event.target.value });

    return (
        <Card>
            <CardHeader>
                <CardTitle className="text-base">Discounts, scholarships and fines</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
                {error && <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
                {message && <p className="rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</p>}
                <form onSubmit={submit} className="grid gap-3 md:grid-cols-4">
                    <select required value={form.student_id} onChange={set("student_id")} className="h-10 rounded-md border px-3 text-sm">
                        <option value="">Student…</option>
                        {students.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </select>
                    <select value={form.kind} onChange={set("kind")} className="h-10 rounded-md border px-3 text-sm">
                        {KINDS.map((k) => <option key={k} value={k}>{k.replace("_", " ").toLowerCase()}</option>)}
                    </select>
                    <select value={form.fee_type} onChange={set("fee_type")} className="h-10 rounded-md border px-3 text-sm">
                        {FEE_TYPES.map((f) => <option key={f || "all"} value={f}>{f ? f.toLowerCase() : "whole invoice"}</option>)}
                    </select>
                    <div className="flex gap-2">
                        <select value={form.mode} onChange={set("mode")} className="h-10 rounded-md border px-2 text-sm">
                            <option value="PERCENT">%</option>
                            <option value="AMOUNT">XAF</option>
                        </select>
                        <Input required type="number" min="1" step="any" value={form.value} onChange={set("value")} placeholder="Value" />
                    </div>
                    <Input required minLength={3} value={form.reason} onChange={set("reason")} placeholder="Reason (e.g. Academic merit scholarship)" className="md:col-span-2" />
                    <Input value={form.reference} onChange={set("reference")} placeholder="Reference (optional)" />
                    <div className="flex items-center justify-between gap-2">
                        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.approve} onChange={set("approve")} /> Approve now</label>
                        <Button type="submit" size="sm" disabled={busy}>Save</Button>
                    </div>
                </form>
                <Input value={note} onChange={(event) => setNote(event.target.value)} placeholder="Reason for rejecting or revoking" />
                <div className="overflow-x-auto">
                    <table className="w-full min-w-[720px] text-left text-sm">
                        <thead className="border-b text-xs uppercase text-gray-500">
                            <tr>
                                <th className="px-3 py-2">Student</th>
                                <th className="px-3 py-2">Kind</th>
                                <th className="px-3 py-2">Applies to</th>
                                <th className="px-3 py-2 text-right">Amount</th>
                                <th className="px-3 py-2">Reason</th>
                                <th className="px-3 py-2">Status</th>
                                <th className="px-3 py-2" />
                            </tr>
                        </thead>
                        <tbody>
                            {rows.length === 0 && (
                                <tr><td colSpan={7} className="px-3 py-6 text-center text-gray-500">No adjustments yet.</td></tr>
                            )}
                            {rows.map((row) => (
                                <tr key={row.id} className="border-b last:border-0">
                                    <td className="px-3 py-2">{studentNames[row.student_id] || `#${row.student_id}`}</td>
                                    <td className="px-3 py-2">{row.kind.replace("_", " ").toLowerCase()}{row.mode === "PERCENT" ? ` ${row.value}%` : ""}</td>
                                    <td className="px-3 py-2">{row.fee_type ? row.fee_type.toLowerCase() : "whole invoice"}</td>
                                    <td className={`px-3 py-2 text-right ${row.direction === "CHARGE" ? "text-red-600" : "text-green-700"}`}>
                                        {row.direction === "CHARGE" ? "+" : "−"}{money(row.amount)}
                                    </td>
                                    <td className="px-3 py-2">{row.reason}{row.reference ? ` (${row.reference})` : ""}</td>
                                    <td className="px-3 py-2"><Badge className={tone[row.status]}>{row.status.toLowerCase()}</Badge></td>
                                    <td className="space-x-1 px-3 py-2 text-right">
                                        {row.status === "PENDING" && (
                                            <>
                                                <Button size="sm" variant="outline" disabled={busy} onClick={() => decide(row, "approve")}>Approve</Button>
                                                <Button size="sm" variant="outline" disabled={busy} onClick={() => decide(row, "reject")}>Reject</Button>
                                            </>
                                        )}
                                        {row.status === "APPROVED" && (
                                            <Button size="sm" variant="outline" disabled={busy} onClick={() => decide(row, "revoke")}>Revoke</Button>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </CardContent>
        </Card>
    );
}
