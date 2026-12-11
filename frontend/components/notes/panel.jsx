"use client";

import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { PageHead } from "@/components/proprietor/ui";
import styles from "@/components/proprietor/proprietor.module.css";

function formatSize(bytes) {
    if (!bytes)
        return "";
    if (bytes < 1024)
        return `${bytes} B`;
    if (bytes < 1024 * 1024)
        return `${Math.round(bytes / 1024)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function NotesPanel({ audience, assignments = [], classes = [], subjects = [], streams = [] }) {
    const [notes, setNotes] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [saving, setSaving] = useState(false);
    const [title, setTitle] = useState("");
    const [placement, setPlacement] = useState("");
    const [file, setFile] = useState(null);

    const className = (id) => classes.find((item) => item.id === id)?.name || `Class ${id}`;
    const subjectName = (id) => subjects.find((item) => item.id === id)?.name || `Subject ${id}`;
    const streamName = (id) => streams.find((item) => item.id === id)?.name || "";

    const options = useMemo(() => assignments.map((item) => {
        const stream = streamName(item.stream_id);
        const label = [className(item.class_id), stream, subjectName(item.subject_id), item.academic_year]
            .filter(Boolean)
            .join(" · ");
        return {
            value: `${item.class_id}|${item.stream_id}|${item.subject_id}|${item.academic_year}`,
            label,
        };
    }), [assignments, classes, subjects, streams]);

    const load = async () => {
        setLoading(true);
        setError(null);
        try {
            const data = await api.get("/notes");
            setNotes(data.notes || []);
        }
        catch (e) {
            setError(e.message || "Unable to load class notes");
        }
        finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        load();
    }, []);

    const upload = async (event) => {
        event.preventDefault();
        if (!file || !placement || !title.trim()) {
            setError("Choose a class, enter a title, and attach a file.");
            return;
        }
        const [classId, streamId, subjectId, academicYear] = placement.split("|");
        const body = new FormData();
        body.append("title", title.trim());
        body.append("class_id", classId);
        body.append("stream_id", streamId);
        body.append("subject_id", subjectId);
        body.append("academic_year", academicYear);
        body.append("file", file);
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            await api.upload("/notes", body);
            setTitle("");
            setPlacement("");
            setFile(null);
            setMessage("Note uploaded. Students in that class can download it.");
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to upload the note");
        }
        finally {
            setSaving(false);
        }
    };

    const download = async (note) => {
        setError(null);
        try {
            await api.download(`/notes/${note.id}/file`, note.filename || "note");
        }
        catch (e) {
            setError(e.message || "Unable to download the note");
        }
    };

    return (
        <>
            <PageHead
                eyebrow="CLASS NOTES"
                title={audience === "teacher" ? "Class notes" : "Notes from your teachers"}
                subtitle={audience === "teacher"
                    ? "Upload a file for a class you teach. Students in that class can download it."
                    : "Files your teachers have shared with your class."}
            />
            {error ? <p className={styles.note}>{error}</p> : null}
            {message ? <p className={styles.note}>{message}</p> : null}
            {audience === "teacher" ? (
                <form className={styles.card} onSubmit={upload}>
                    <div className={styles.cardHead}>
                        <h2 className={styles.cardTitle}>Upload a note</h2>
                    </div>
                    {options.length === 0 ? (
                        <p className={styles.empty}>No class is assigned to this account, so a note cannot be uploaded.</p>
                    ) : (
                        <div className={styles.filterGroup}>
                            <label className={styles.field}>
                                <span>Class</span>
                                <select className={styles.select} value={placement} onChange={(event) => setPlacement(event.target.value)}>
                                    <option value="">Select a class</option>
                                    {options.map((option) => (
                                        <option key={option.value} value={option.value}>{option.label}</option>
                                    ))}
                                </select>
                            </label>
                            <label className={styles.field}>
                                <span>Title</span>
                                <input className={styles.search} value={title} onChange={(event) => setTitle(event.target.value)} placeholder="Lesson title" />
                            </label>
                            <label className={styles.field}>
                                <span>File</span>
                                <input className={styles.search} type="file" accept=".pdf,.doc,.docx,.ppt,.pptx,.txt,.png,.jpg,.jpeg" onChange={(event) => setFile(event.target.files?.[0] || null)} />
                            </label>
                            <button className={styles.btn} type="submit" disabled={saving}>{saving ? "Uploading…" : "Upload"}</button>
                        </div>
                    )}
                </form>
            ) : null}
            <div className={styles.card}>
                <div className={styles.cardHead}>
                    <h2 className={styles.cardTitle}>{audience === "teacher" ? "Notes you have uploaded" : "Available notes"}</h2>
                </div>
                {loading ? <p className={styles.empty}>Loading notes…</p> : notes.length === 0 ? (
                    <p className={styles.empty}>{audience === "teacher" ? "No notes uploaded yet." : "No notes have been shared with your class."}</p>
                ) : (
                    <table>
                        <thead>
                            <tr>
                                <th>Title</th>
                                <th>Class</th>
                                <th>Subject</th>
                                <th>File</th>
                                <th></th>
                            </tr>
                        </thead>
                        <tbody>
                            {notes.map((note) => (
                                <tr key={note.id}>
                                    <td>{note.title}</td>
                                    <td>{[note.class_name, note.stream_name].filter(Boolean).join(" ")}</td>
                                    <td>{note.subject_name}</td>
                                    <td>{note.filename} {formatSize(note.size_bytes)}</td>
                                    <td>
                                        <button className={styles.btnGhost} type="button" onClick={() => download(note)}>Download</button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>
        </>
    );
}
