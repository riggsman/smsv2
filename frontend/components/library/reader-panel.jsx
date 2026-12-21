import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { PageHead } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";

const day = (value) => (value ? new Date(value).toLocaleDateString() : "—");
const money = (value) => `${new Intl.NumberFormat("fr-FR").format(value || 0)} XAF`;

/** A student's (or a parent's selected child's) library: books out, fines and reservations,
 *  and a catalogue search where students can reserve titles with no copy on the shelf. */
export function LibraryReaderPanel({ studentId, canReserve }) {
    const [mine, setMine] = useState(null);
    const [titles, setTitles] = useState([]);
    const [query, setQuery] = useState("");
    const [note, setNote] = useState(null);

    const load = useCallback(async () => {
        try {
            setMine(await api.get(`/library/me${studentId ? `?student_id=${studentId}` : ""}`));
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "Unable to load the library" });
        }
    }, [studentId]);
    useEffect(() => { load(); }, [load]);
    useEffect(() => {
        if (!canReserve)
            return;
        api.get(`/library/titles${query ? `?q=${encodeURIComponent(query)}` : ""}`).then((rows) => setTitles(rows || [])).catch(() => setTitles([]));
    }, [query, canReserve]);

    const reserve = async (title) => {
        setNote(null);
        try {
            const r = await api.post("/library/reservations", { title_id: title.id });
            setNote({ text: `Reserved "${r.title}". You are number ${r.position} in the queue.` });
            await load();
        }
        catch (e) {
            setNote({ bad: true, text: e.message });
        }
    };
    const current = (mine?.loans || []).filter((l) => l.status === "ON_LOAN");
    const past = (mine?.loans || []).filter((l) => l.status !== "ON_LOAN");

    return (
        <div className={styles.section}>
            <PageHead eyebrow="School life" title="Library" subtitle={mine ? `Books are lent for ${mine.settings.loan_days_student} days. A late return costs ${money(mine.settings.fine_per_day)} per day, added to the school fees.` : ""} />
            {note && <p className={styles.note} style={{ color: note.bad ? "#b91c1c" : "#15803d" }}>{note.text}</p>}
            <div className={styles.card}>
                <h3 style={{ margin: "0 0 8px" }}>Books out</h3>
                {current.length === 0 ? <p>No books borrowed.</p> : (
                    <table className={styles.table}>
                        <thead><tr><th>Title</th><th>Borrowed</th><th>Due</th><th>Status</th></tr></thead>
                        <tbody>{current.map((l) => (
                            <tr key={l.id}><td>{l.title}</td><td>{day(l.issued_at)}</td><td>{day(l.due_at)}</td>
                                <td style={{ color: l.overdue_days ? "#b91c1c" : undefined }}>{l.overdue_days ? `${l.overdue_days} day(s) late (${money(l.overdue_days * mine.settings.fine_per_day)} so far)` : "on time"}</td></tr>
                        ))}</tbody>
                    </table>
                )}
            </div>
            {(mine?.reservations || []).length > 0 && (
                <div className={styles.card}>
                    <h3 style={{ margin: "0 0 8px" }}>Reservations</h3>
                    {mine.reservations.map((r) => <p key={r.id}>{r.title}: {r.status === "READY" ? "a copy is waiting for you at the library desk" : "waiting for a copy"}</p>)}
                </div>
            )}
            {past.some((l) => l.fine_amount) && (
                <div className={styles.card}>
                    <h3 style={{ margin: "0 0 8px" }}>Fines</h3>
                    {past.filter((l) => l.fine_amount).map((l) => <p key={l.id}>{l.title}: {money(l.fine_amount)} (returned {day(l.returned_at)})</p>)}
                </div>
            )}
            {canReserve && (
                <div className={styles.card}>
                    <h3 style={{ margin: "0 0 8px" }}>Catalogue</h3>
                    <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search a title or author" style={{ height: 34, border: "1px solid #d1d5db", borderRadius: 6, padding: "0 8px", width: "100%", maxWidth: 360 }} />
                    <table className={styles.table}>
                        <thead><tr><th>Title</th><th>Author</th><th>On the shelf</th><th /></tr></thead>
                        <tbody>{titles.map((t) => (
                            <tr key={t.id}><td>{t.title}</td><td>{t.authors || "—"}</td><td>{t.available}</td>
                                <td>{t.available === 0 && <button type="button" className={styles.btnGhost} onClick={() => reserve(t)}>Reserve</button>}</td></tr>
                        ))}</tbody>
                    </table>
                </div>
            )}
        </div>
    );
}
