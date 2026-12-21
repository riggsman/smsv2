import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { PageHead } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";

const STATUS_NEXT = { DRAFT: ["publish"], PUBLISHED: ["close", "return"], CLOSED: ["return"] };
const ACTION_LABEL = { publish: "Publish to students", close: "Close submissions", return: "Return grades" };
const field = { height: 34, border: "1px solid #d1d5db", borderRadius: 6, padding: "0 8px", fontSize: 13 };
const when = (value) => (value ? new Date(value).toLocaleString() : "—");

/** Teacher view: set work for classes they teach, see submissions, grade and return. */
export function TeacherAssignmentsPanel({ assignments: teaching = [], classes = [], subjects = [], streams = [] }) {
    const [year, setYear] = useState("");
    const [items, setItems] = useState([]);
    const [open, setOpen] = useState(null);
    const [roster, setRoster] = useState(null);
    const [marks, setMarks] = useState({});
    const [form, setForm] = useState({ placement: "", term: "2", title: "", instructions: "", due_at: "", max_mark: "20", allow_late: false, counts_in_report: true });
    const [file, setFile] = useState(null);
    const [busy, setBusy] = useState(false);
    const [note, setNote] = useState(null);

    const name = (list, id) => list.find((x) => x.id === id)?.name || `#${id}`;
    const placements = useMemo(() => teaching
        .filter((a) => !year || a.academic_year === year)
        .map((a) => ({ key: `${a.class_id}:${a.stream_id}:${a.subject_id}`, label: `${name(classes, a.class_id)} ${name(streams, a.stream_id)} · ${name(subjects, a.subject_id)}`, ...a })), [teaching, classes, streams, subjects, year]);

    const load = useCallback(async () => {
        try {
            setItems((await api.get("/assignments")) || []);
        }
        catch (e) {
            setNote({ bad: true, text: e.message });
        }
    }, []);
    useEffect(() => { load(); readInstitutionAcademicYear().then(setYear); }, [load]);

    const showRoster = async (item) => {
        setOpen(item);
        const data = await api.get(`/assignments/${item.id}/submissions`);
        setRoster(data.students);
        setMarks(Object.fromEntries(data.students.map((s) => [s.student_id, { mark: s.mark ?? "", comment: s.comment ?? "" }])));
    };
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
    const create = async (event) => {
        event.preventDefault();
        const place = placements.find((p) => p.key === form.placement);
        if (!place)
            return;
        const created = await run(() => api.post("/assignments", {
            academic_year: place.academic_year, term: Number(form.term), class_id: place.class_id, stream_id: place.stream_id,
            subject_id: place.subject_id, title: form.title.trim(), instructions: form.instructions.trim() || null,
            due_at: new Date(form.due_at).toISOString(), max_mark: Number(form.max_mark), allow_late: form.allow_late,
            counts_in_report: form.counts_in_report,
        }), "Assignment saved as a draft. Publish it when ready.");
        if (created && file) {
            const body = new FormData();
            body.append("file", file);
            await run(() => api.upload(`/assignments/${created.id}/attachment`, body), "Assignment saved with its attachment.");
        }
        if (created)
            setForm({ ...form, title: "", instructions: "" });
    };
    const act = (item, action) => run(() => api.post(`/assignments/${item.id}/${action}`, {}), (result) => (
        action === "return" && result?.report_card?.ca
            ? `Grades returned. Report card: ${result.report_card.ca}.`
            : `Assignment ${action === "publish" ? "published" : action === "close" ? "closed" : "returned"}.`));
    const saveMark = (studentId) => run(
        () => api.put(`/assignments/${open.id}/grades/${studentId}`, { mark: Number(marks[studentId].mark), comment: marks[studentId].comment || null }),
        "Mark saved.").then(() => showRoster(open));

    return (
        <div className={styles.section}>
            <PageHead eyebrow="Teaching" title="Assignments" subtitle="Set work for your classes, follow submissions, grade and return. Returned marks can count as continuous assessment on the report card." />
            {note && <p className={styles.note} style={{ color: note.bad ? "#b91c1c" : "#15803d" }}>{note.text}</p>}
            <div className={styles.card}>
                <h3 style={{ margin: "0 0 10px" }}>New assignment</h3>
                <form onSubmit={create} style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 10 }}>
                    <select required style={field} value={form.placement} onChange={(e) => setForm({ ...form, placement: e.target.value })}>
                        <option value="">Class and subject…</option>
                        {placements.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
                    </select>
                    <select style={field} value={form.term} onChange={(e) => setForm({ ...form, term: e.target.value })}>
                        {[1, 2, 3].map((t) => <option key={t} value={t}>Term {t}</option>)}
                    </select>
                    <input required minLength={3} style={field} placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
                    <input required type="datetime-local" style={field} value={form.due_at} onChange={(e) => setForm({ ...form, due_at: e.target.value })} />
                    <input type="number" min="1" style={field} placeholder="Marked out of" value={form.max_mark} onChange={(e) => setForm({ ...form, max_mark: e.target.value })} />
                    <input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                    <textarea style={{ ...field, height: 60, gridColumn: "1 / -1", padding: 8 }} placeholder="Instructions" value={form.instructions} onChange={(e) => setForm({ ...form, instructions: e.target.value })} />
                    <label style={{ fontSize: 13 }}><input type="checkbox" checked={form.allow_late} onChange={(e) => setForm({ ...form, allow_late: e.target.checked })} /> Accept late work</label>
                    <label style={{ fontSize: 13 }}><input type="checkbox" checked={form.counts_in_report} onChange={(e) => setForm({ ...form, counts_in_report: e.target.checked })} /> Counts on the report card (CA)</label>
                    <button type="submit" className={styles.btn} disabled={busy}>Save draft</button>
                </form>
            </div>
            <div className={styles.card}>
                <table className={styles.table}>
                    <thead><tr><th>Title</th><th>Class · subject</th><th>Term</th><th>Due</th><th>Handed in</th><th>Status</th><th /></tr></thead>
                    <tbody>
                        {items.length === 0 && <tr><td colSpan={7}>No assignments yet.</td></tr>}
                        {items.map((item) => (
                            <tr key={item.id}>
                                <td><button type="button" className={styles.btnGhost} onClick={() => showRoster(item)}>{item.title}</button></td>
                                <td>{item.class_name} · {item.subject_name}</td>
                                <td>{item.term}</td>
                                <td>{when(item.due_at)}</td>
                                <td>{item.submissions}</td>
                                <td>{item.status.toLowerCase()}</td>
                                <td>{(STATUS_NEXT[item.status] || []).map((a) => <button key={a} type="button" className={styles.btnGhost} disabled={busy} onClick={() => act(item, a)}>{ACTION_LABEL[a]}</button>)}</td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            {open && roster && (
                <div className={styles.card}>
                    <h3 style={{ margin: "0 0 10px" }}>{open.title}: students (marked out of {open.max_mark})</h3>
                    <table className={styles.table}>
                        <thead><tr><th>Student</th><th>Status</th><th>Versions</th><th>Mark</th><th>Comment</th><th /></tr></thead>
                        <tbody>
                            {roster.map((s) => (
                                <tr key={s.student_id}>
                                    <td>{s.student_name}</td>
                                    <td>{s.status.toLowerCase()}</td>
                                    <td>{s.versions.map((v) => (
                                        <div key={v.id}>
                                            v{v.version} {when(v.submitted_at)}{v.is_late ? " (late)" : ""}{v.text ? `: ${v.text.slice(0, 60)}` : ""}
                                            {v.has_file && <button type="button" className={styles.btnGhost} onClick={() => api.download(`/assignments/submissions/${v.id}/file`, `submission-v${v.version}`)}>file</button>}
                                        </div>
                                    ))}</td>
                                    <td><input type="number" min="0" max={open.max_mark} style={{ ...field, width: 70 }} disabled={open.status === "DRAFT"} value={marks[s.student_id]?.mark ?? ""} onChange={(e) => setMarks({ ...marks, [s.student_id]: { ...marks[s.student_id], mark: e.target.value } })} /></td>
                                    <td><input style={field} disabled={open.status === "DRAFT"} value={marks[s.student_id]?.comment ?? ""} onChange={(e) => setMarks({ ...marks, [s.student_id]: { ...marks[s.student_id], comment: e.target.value } })} /></td>
                                    <td><button type="button" className={styles.btnGhost} disabled={busy || open.status === "DRAFT" || marks[s.student_id]?.mark === ""} onClick={() => saveMark(s.student_id)}>Save</button></td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
}
