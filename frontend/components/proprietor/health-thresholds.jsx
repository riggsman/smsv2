import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { applyHealthThresholds } from "./analytics";
import { Card, CardHead } from "./ui";

const FIELDS = [
    ["passGood", "Academic result is good from (pass rate %)"],
    ["passWatch", "Academic result to monitor from (pass rate %)"],
    ["collectionGood", "Fee collection is good from (%)"],
    ["collectionWatch", "Fee collection to monitor from (%)"],
    ["capacityAlert", "Class capacity alert at (% full)"],
    ["subjectAlert", "Subject alert under (pass rate %)"],
    ["subjectSample", "Scores needed before a subject is judged"],
    ["studentsPerTeacherGood", "Students per teacher that is good (at most)"],
    ["studentsPerTeacherWatch", "Students per teacher to monitor (at most)"],
    ["spendIncreaseAlert", "Monthly purchase rise that raises an alert (%)"],
];

/** The school's health thresholds: stored on the server, used by every owner page. */
export function HealthThresholdsCard() {
    const [state, setState] = useState(null);
    const [values, setValues] = useState({});
    const [busy, setBusy] = useState(false);
    const [note, setNote] = useState(null);

    const take = (body) => {
        setState(body);
        setValues(body.thresholds);
        applyHealthThresholds(body.thresholds);
    };
    useEffect(() => {
        api.get("/institution/health/thresholds").then(take).catch((e) => setNote({ tone: "bad", text: e.message }));
    }, []);

    const save = async (reset) => {
        setBusy(true);
        setNote(null);
        try {
            const body = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, Number(v)]));
            take(await api.put(`/institution/health/thresholds${reset ? "?reset=true" : ""}`, body));
            setNote({ tone: "good", text: reset ? "Default thresholds restored." : "Thresholds saved. Health and alerts use them now." });
        }
        catch (e) {
            setNote({ tone: "bad", text: e.message || "Unable to save thresholds" });
        }
        finally {
            setBusy(false);
        }
    };

    return (
        <Card>
            <CardHead title="Health thresholds" subtitle={state?.customised ? "This school's own limits" : "Default limits; change them to suit the school"} />
            {note && <p style={{ color: note.tone === "good" ? "#15803d" : "#b91c1c", fontSize: 13, margin: "4px 0 10px" }}>{note.text}</p>}
            {state && (
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 10 }}>
                    {FIELDS.map(([key, label]) => (
                        <label key={key} style={{ fontSize: 13, display: "grid", gap: 4 }}>
                            {label}
                            <input
                                type="number"
                                min="0"
                                step="any"
                                disabled={!state.can_edit || busy}
                                value={values[key] ?? ""}
                                onChange={(event) => setValues({ ...values, [key]: event.target.value })}
                                style={{ height: 34, border: "1px solid #d1d5db", borderRadius: 6, padding: "0 8px" }}
                            />
                            <span style={{ color: "#6b7280", fontSize: 11 }}>Default {state.defaults[key]}</span>
                        </label>
                    ))}
                </div>
            )}
            {state?.can_edit && (
                <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
                    <button type="button" disabled={busy} onClick={() => save(false)} style={{ height: 34, padding: "0 14px", borderRadius: 6, background: "#1d4ed8", color: "white", border: 0 }}>Save thresholds</button>
                    {state.customised && <button type="button" disabled={busy} onClick={() => save(true)} style={{ height: 34, padding: "0 14px", borderRadius: 6, border: "1px solid #d1d5db", background: "white" }}>Use defaults</button>}
                </div>
            )}
        </Card>
    );
}
