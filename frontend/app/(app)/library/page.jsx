import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const TABS = [["circulation", "Lend & return"], ["catalogue", "Catalogue"], ["overdue", "Overdue"], ["reservations", "Reservations"], ["settings", "Settings"]];
const day = (value) => (value ? new Date(value).toLocaleDateString() : "—");
const money = (value) => `${new Intl.NumberFormat("fr-FR").format(value || 0)} XAF`;

/** Library desk: lend and take back by barcode, catalogue and copies, overdue list with fines,
 *  reservations, barcode labels and the school's library rules. */
export default function LibraryPage() {
    const [tab, setTab] = useState("circulation");
    const [titles, setTitles] = useState([]);
    const [loans, setLoans] = useState([]);
    const [reservations, setReservations] = useState([]);
    const [students, setStudents] = useState([]);
    const [settings, setSettings] = useState(null);
    const [query, setQuery] = useState("");
    const [lend, setLend] = useState({ barcode: "", student_id: "" });
    const [giveBack, setGiveBack] = useState("");
    const [newTitle, setNewTitle] = useState({ title: "", authors: "", isbn: "", category: "", copies: "1", shelf: "" });
    const [busy, setBusy] = useState(false);
    const [note, setNote] = useState(null);

    const load = useCallback(async () => {
        try {
            const [t, l, r, s] = await Promise.all([
                api.get(`/library/titles${query ? `?q=${encodeURIComponent(query)}` : ""}`),
                api.get("/library/loans?status=ON_LOAN"),
                api.get("/library/reservations"),
                api.get("/library/settings"),
            ]);
            setTitles(t || []);
            setLoans(l || []);
            setReservations(r || []);
            setSettings(s);
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "Unable to load the library" });
        }
    }, [query]);
    useEffect(() => { load(); }, [load]);
    useEffect(() => { api.get("/admission/students").then((rows) => setStudents(rows || [])).catch(() => setStudents([])); }, []);

    const run = async (action, text) => {
        setBusy(true);
        setNote(null);
        try {
            const result = await action();
            setNote({ text: typeof text === "function" ? text(result) : text });
            await load();
            return result;
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "The action failed" });
            return null;
        }
        finally {
            setBusy(false);
        }
    };
    const doLend = (event) => {
        event.preventDefault();
        run(() => api.post("/library/loans", { barcode: lend.barcode.trim(), student_id: Number(lend.student_id) }),
            (loan) => `${loan.title} lent to ${loan.borrower}, due ${day(loan.due_at)}.`).then((ok) => ok && setLend({ barcode: "", student_id: lend.student_id }));
    };
    const doReturn = (event) => {
        event.preventDefault();
        run(() => api.post("/library/loans/return", { barcode: giveBack.trim() }), (loan) => {
            let text = `${loan.title} returned.`;
            if (loan.fine_amount)
                text += ` ${loan.overdue_days || ""} Late: fine ${money(loan.fine_amount)}${loan.fine_on_invoice ? " added to the student's invoice" : " (no invoice to charge)"}.`;
            if (loan.held_for_reservation)
                text += " Keep it aside: a reader reserved this title.";
            return text;
        }).then((ok) => ok && setGiveBack(""));
    };
    const addTitle = async (event) => {
        event.preventDefault();
        const created = await run(() => api.post("/library/titles", {
            title: newTitle.title.trim(), authors: newTitle.authors || null, isbn: newTitle.isbn || null, category: newTitle.category || null,
        }), "Title added.");
        if (created && Number(newTitle.copies) > 0)
            await run(() => api.post(`/library/titles/${created.id}/copies`, { count: Number(newTitle.copies), shelf: newTitle.shelf || null }),
                (r) => `Title added with copies ${r.barcodes.join(", ")}.`);
        if (created)
            setNewTitle({ title: "", authors: "", isbn: "", category: "", copies: "1", shelf: "" });
    };
    const overdue = loans.filter((l) => l.overdue_days > 0);

    return (
        <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                    <h1 className="text-2xl font-semibold text-gray-900">Library</h1>
                    <p className="text-sm text-gray-500">{loans.length} book(s) out · {overdue.length} overdue · {reservations.filter((r) => r.status === "WAITING").length} waiting reservation(s)</p>
                </div>
                <Button variant="outline" onClick={() => api.open("/library/labels.pdf")}>Print barcode labels</Button>
            </div>
            <div className="flex flex-wrap gap-2">
                {TABS.map(([key, label]) => <Button key={key} size="sm" variant={tab === key ? "default" : "outline"} onClick={() => setTab(key)}>{label}</Button>)}
            </div>
            {note && <p className={`rounded-md border px-3 py-2 text-sm ${note.bad ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>{note.text}</p>}

            {tab === "circulation" && (
                <div className="grid gap-6 lg:grid-cols-2">
                    <Card>
                        <CardHeader><CardTitle className="text-base">Lend a book</CardTitle></CardHeader>
                        <CardContent>
                            <form onSubmit={doLend} className="space-y-3">
                                <Input required autoFocus value={lend.barcode} onChange={(e) => setLend({ ...lend, barcode: e.target.value })} placeholder="Scan or type the copy barcode" />
                                <select required value={lend.student_id} onChange={(e) => setLend({ ...lend, student_id: e.target.value })} className="h-10 w-full rounded-md border px-3 text-sm">
                                    <option value="">Student…</option>
                                    {students.map((s) => <option key={s.id} value={s.id}>{s.name}{s.class_name ? ` · ${s.class_name}` : ""}</option>)}
                                </select>
                                <Button type="submit" disabled={busy}>Lend</Button>
                            </form>
                        </CardContent>
                    </Card>
                    <Card>
                        <CardHeader><CardTitle className="text-base">Take a book back</CardTitle></CardHeader>
                        <CardContent>
                            <form onSubmit={doReturn} className="space-y-3">
                                <Input required value={giveBack} onChange={(e) => setGiveBack(e.target.value)} placeholder="Scan or type the copy barcode" />
                                <p className="text-xs text-gray-500">A late return adds {money(settings?.fine_per_day)} per day to the student's fee invoice.</p>
                                <Button type="submit" disabled={busy}>Return</Button>
                            </form>
                        </CardContent>
                    </Card>
                    <Card className="lg:col-span-2">
                        <CardHeader><CardTitle className="text-base">Books out</CardTitle></CardHeader>
                        <CardContent className="overflow-x-auto">
                            <table className="w-full min-w-[640px] text-left text-sm">
                                <thead className="border-b text-xs uppercase text-gray-500"><tr><th className="py-2">Barcode</th><th>Title</th><th>Reader</th><th>Due</th><th>Status</th><th /></tr></thead>
                                <tbody>
                                    {loans.length === 0 && <tr><td colSpan={6} className="py-4 text-center text-gray-500">No books are out.</td></tr>}
                                    {loans.map((l) => (
                                        <tr key={l.id} className="border-b last:border-0">
                                            <td className="py-2 font-mono text-xs">{l.barcode}</td><td>{l.title}</td><td>{l.borrower}</td><td>{day(l.due_at)}</td>
                                            <td>{l.overdue_days > 0 ? <Badge className="bg-red-100 text-red-700">{l.overdue_days} day(s) late</Badge> : "on time"}</td>
                                            <td><Button size="sm" variant="outline" disabled={busy || l.overdue_days > 0} onClick={() => run(() => api.post(`/library/loans/${l.id}/renew`, {}), (r) => `Renewed until ${day(r.due_at)}.`)}>Renew</Button></td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </CardContent>
                    </Card>
                </div>
            )}

            {tab === "catalogue" && (
                <div className="space-y-6">
                    <Card>
                        <CardHeader><CardTitle className="text-base">Add a title</CardTitle></CardHeader>
                        <CardContent>
                            <form onSubmit={addTitle} className="grid gap-3 md:grid-cols-3">
                                <Input required value={newTitle.title} onChange={(e) => setNewTitle({ ...newTitle, title: e.target.value })} placeholder="Title" />
                                <Input value={newTitle.authors} onChange={(e) => setNewTitle({ ...newTitle, authors: e.target.value })} placeholder="Author(s)" />
                                <Input value={newTitle.isbn} onChange={(e) => setNewTitle({ ...newTitle, isbn: e.target.value })} placeholder="ISBN" />
                                <Input value={newTitle.category} onChange={(e) => setNewTitle({ ...newTitle, category: e.target.value })} placeholder="Category" />
                                <Input type="number" min="0" value={newTitle.copies} onChange={(e) => setNewTitle({ ...newTitle, copies: e.target.value })} placeholder="Copies" />
                                <Input value={newTitle.shelf} onChange={(e) => setNewTitle({ ...newTitle, shelf: e.target.value })} placeholder="Shelf" />
                                <Button type="submit" disabled={busy}>Add</Button>
                            </form>
                        </CardContent>
                    </Card>
                    <Card>
                        <CardHeader className="flex-row items-center justify-between gap-3">
                            <CardTitle className="text-base">Catalogue</CardTitle>
                            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search title, author or ISBN" className="max-w-xs" />
                        </CardHeader>
                        <CardContent className="overflow-x-auto">
                            <table className="w-full min-w-[640px] text-left text-sm">
                                <thead className="border-b text-xs uppercase text-gray-500"><tr><th className="py-2">Title</th><th>Author</th><th>Category</th><th>Copies</th><th>On shelf</th><th>Waiting</th><th /></tr></thead>
                                <tbody>
                                    {titles.map((t) => (
                                        <tr key={t.id} className="border-b last:border-0">
                                            <td className="py-2">{t.title}</td><td>{t.authors || "—"}</td><td>{t.category || "—"}</td>
                                            <td>{t.copies}</td><td>{t.available}</td><td>{t.waiting}</td>
                                            <td className="space-x-1 text-right">
                                                <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => api.post(`/library/titles/${t.id}/copies`, { count: 1 }), (r) => `Copy ${r.barcodes[0]} added.`)}>+ copy</Button>
                                                <Button size="sm" variant="outline" onClick={() => api.open(`/library/labels.pdf?title_id=${t.id}`)}>Labels</Button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </CardContent>
                    </Card>
                </div>
            )}

            {tab === "overdue" && (
                <Card>
                    <CardHeader><CardTitle className="text-base">Overdue books</CardTitle></CardHeader>
                    <CardContent className="overflow-x-auto">
                        <table className="w-full min-w-[560px] text-left text-sm">
                            <thead className="border-b text-xs uppercase text-gray-500"><tr><th className="py-2">Reader</th><th>Title</th><th>Due</th><th>Days late</th><th>Fine so far</th></tr></thead>
                            <tbody>
                                {overdue.length === 0 && <tr><td colSpan={5} className="py-4 text-center text-gray-500">Nothing is overdue.</td></tr>}
                                {overdue.map((l) => (
                                    <tr key={l.id} className="border-b last:border-0">
                                        <td className="py-2">{l.borrower}</td><td>{l.title}</td><td>{day(l.due_at)}</td><td>{l.overdue_days}</td>
                                        <td>{l.student_id ? money(l.overdue_days * (settings?.fine_per_day || 0)) : "—"}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </CardContent>
                </Card>
            )}

            {tab === "reservations" && (
                <Card>
                    <CardHeader><CardTitle className="text-base">Reservations</CardTitle></CardHeader>
                    <CardContent className="overflow-x-auto">
                        <table className="w-full min-w-[560px] text-left text-sm">
                            <thead className="border-b text-xs uppercase text-gray-500"><tr><th className="py-2">Reader</th><th>Title</th><th>Since</th><th>Status</th><th /></tr></thead>
                            <tbody>
                                {reservations.length === 0 && <tr><td colSpan={5} className="py-4 text-center text-gray-500">No reservations.</td></tr>}
                                {reservations.map((r) => (
                                    <tr key={r.id} className="border-b last:border-0">
                                        <td className="py-2">{r.reader || "Staff"}</td><td>{r.title}</td><td>{day(r.created_at)}</td>
                                        <td>{r.status === "READY" ? <Badge className="bg-green-100 text-green-700">copy held</Badge> : r.status.toLowerCase()}</td>
                                        <td>{["WAITING", "READY"].includes(r.status) && <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => api.post(`/library/reservations/${r.id}/cancel`, {}), "Reservation cancelled.")}>Cancel</Button>}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </CardContent>
                </Card>
            )}

            {tab === "settings" && settings && (
                <Card>
                    <CardHeader><CardTitle className="text-base">Library rules</CardTitle></CardHeader>
                    <CardContent>
                        <form className="grid gap-3 md:grid-cols-3" onSubmit={(e) => { e.preventDefault(); run(() => api.put("/library/settings", Object.fromEntries(Object.entries(settings).map(([k, v]) => [k, Number(v)]))), "Library rules saved."); }}>
                            {[["loan_days_student", "Loan days (students)"], ["loan_days_staff", "Loan days (staff)"], ["max_loans_student", "Books at once (students)"],
                              ["max_loans_staff", "Books at once (staff)"], ["max_renewals", "Renewals allowed"], ["fine_per_day", "Fine per late day (XAF, 0 = none)"],
                              ["reservation_hold_days", "Days a reserved copy is held"]].map(([key, label]) => (
                                <label key={key} className="text-sm">{label}
                                    <Input type="number" min="0" value={settings[key]} onChange={(e) => setSettings({ ...settings, [key]: e.target.value })} />
                                </label>
                            ))}
                            <Button type="submit" disabled={busy}>Save rules</Button>
                        </form>
                    </CardContent>
                </Card>
            )}
        </div>
    );
}
