import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { PageHead } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";

const TONE = { PENDING: "#1d4ed8", SUBMITTED: "#15803d", OVERDUE: "#b91c1c", REVIEWED: "#7c3aed", GRADED: "#15803d" };
const LABEL = { PENDING: "Pending", SUBMITTED: "Submitted", OVERDUE: "Overdue", REVIEWED: "Being reviewed", GRADED: "Graded" };
const when = (value) => (value ? new Date(value).toLocaleString() : "—");

/** Students hand work in; parents (studentId of the selected child) follow it read-only. */
export function StudentAssignmentsPanel({ studentId, canSubmit }) {
    const [items, setItems] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [drafts, setDrafts] = useState({});
    const [busy, setBusy] = useState(false);

    const load = useCallback(async () => {
        try {
            setItems((await api.get(`/assignments/mine${studentId ? `?student_id=${studentId}` : ""}`)) || []);
        }
        catch (e) {
            setError(e.message || "Unable to load assignments");
            setItems([]);
        }
    }, [studentId]);
    useEffect(() => { load(); }, [load]);

    const submit = async (item) => {
        const draft = drafts[item.id] || {};
        if (!draft.text?.trim() && !draft.file) {
            setError("Add an answer or attach a file.");
            return;
        }
        setBusy(true);
        setError(null);
        setMessage(null);
        try {
            const body = new FormData();
            if (draft.text?.trim())
                body.append("text", draft.text.trim());
            if (draft.file)
                body.append("file", draft.file);
            const result = await api.upload(`/assignments/${item.id}/submissions`, body);
            setMessage(`Handed in (version ${result.version})${result.is_late ? ", marked late" : ""}.`);
            setDrafts({ ...drafts, [item.id]: {} });
            await load();
        }
        catch (e) {
            setError(e.message || "The work could not be handed in");
        }
        finally {
            setBusy(false);
        }
    };

    return (
        <div className={styles.section}>
            <PageHead eyebrow="Academics" title="Assignments" subtitle="Work set by your teachers. Marks appear once the teacher returns the assignment." />
            {error && <p className={styles.note} style={{ color: "#b91c1c" }}>{error}</p>}
            {message && <p className={styles.note} style={{ color: "#15803d" }}>{message}</p>}
            {items === null && <p className={styles.note}>Loading…</p>}
            {items && items.length === 0 && <div className={styles.card}><p>No assignments available at the moment.</p></div>}
            {items && items.map((item) => (
                <div key={item.id} className={styles.card}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
                        <strong>{item.title}</strong>
                        <span style={{ color: TONE[item.my_status], fontWeight: 600 }}>{LABEL[item.my_status] || item.my_status}</span>
                    </div>
                    <p style={{ margin: "4px 0", color: "#4b5563", fontSize: 13 }}>{item.subject_name} · Term {item.term} · due {when(item.due_at)} · out of {item.max_mark}</p>
                    {item.instructions && <p style={{ whiteSpace: "pre-wrap", fontSize: 14 }}>{item.instructions}</p>}
                    {item.has_attachment && <button type="button" className={styles.btnGhost} onClick={() => api.download(`/assignments/${item.id}/attachment`, "assignment")}>Download the attachment</button>}
                    {item.versions > 0 && <p style={{ fontSize: 13 }}>Handed in {item.versions} time(s), last {when(item.last_submitted_at)}{item.last_is_late ? " (late)" : ""}.</p>}
                    {item.mark != null && <p style={{ fontSize: 14 }}><b>Mark: {item.mark}/{item.max_mark}</b>{item.comment ? ` · ${item.comment}` : ""}</p>}
                    {canSubmit && item.status === "PUBLISHED" && (item.versions === 0 || item.allow_resubmission) && (
                        <div style={{ display: "grid", gap: 6, marginTop: 8 }}>
                            <textarea rows={3} placeholder="Your answer" value={drafts[item.id]?.text || ""} onChange={(e) => setDrafts({ ...drafts, [item.id]: { ...drafts[item.id], text: e.target.value } })} style={{ border: "1px solid #d1d5db", borderRadius: 6, padding: 8 }} />
                            <input type="file" onChange={(e) => setDrafts({ ...drafts, [item.id]: { ...drafts[item.id], file: e.target.files?.[0] } })} />
                            <button type="button" className={styles.btn} disabled={busy} onClick={() => submit(item)}>{item.versions ? "Hand in a new version" : "Hand in"}</button>
                        </div>
                    )}
                </div>
            ))}
        </div>
    );
}
