import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { useAuthStore } from "@/lib/store/auth";
import { confirmDialog } from "@/lib/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const COLUMNS = [
    ["SUBMITTED", "Submitted"],
    ["UNDER_REVIEW", "Under review"],
    ["AWAITING_DOCUMENTS", "Awaiting documents"],
    ["AWAITING_PAYMENT", "Awaiting payment"],
    ["APPROVED", "Approved"],
];
const CLOSED = [["CONVERTED", "Converted"], ["REJECTED", "Rejected"], ["WITHDRAWN", "Withdrawn"]];
const NEXT = {
    DRAFT: ["SUBMITTED", "WITHDRAWN"],
    SUBMITTED: ["UNDER_REVIEW", "REJECTED", "WITHDRAWN"],
    UNDER_REVIEW: ["AWAITING_DOCUMENTS", "AWAITING_PAYMENT", "APPROVED", "REJECTED"],
    AWAITING_DOCUMENTS: ["UNDER_REVIEW", "REJECTED", "WITHDRAWN"],
    AWAITING_PAYMENT: ["UNDER_REVIEW", "APPROVED", "REJECTED"],
    APPROVED: ["REJECTED"],
};
const NEEDS_REASON = new Set(["REJECTED", "AWAITING_DOCUMENTS", "AWAITING_PAYMENT"]);
const label = (status) => status.replaceAll("_", " ").toLowerCase();
const EMPTY = { applicant_name: "", gender: "", dob: "", class_id: "", guardian_name: "", guardian_phone: "", guardian_email: "", guardian_relationship: "GUARDIAN", previous_school: "" };

export default function ApplicationsPage() {
    const role = useAuthStore((state) => state.user?.role);
    const canConvert = ["SCHOOL_ADMIN", "PRINCIPAL"].includes(role);
    const [year, setYear] = useState("");
    const [items, setItems] = useState([]);
    const [classes, setClasses] = useState([]);
    const [selected, setSelected] = useState(null);
    const [comment, setComment] = useState("");
    const [form, setForm] = useState(EMPTY);
    const [query, setQuery] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [schoolCode, setSchoolCode] = useState("");

    const load = useCallback(async () => {
        try {
            setItems((await api.get("/admission/applications")) || []);
        }
        catch (e) {
            setError(e.message || "Unable to load applications");
        }
    }, []);
    useEffect(() => {
        load();
        readInstitutionAcademicYear().then(setYear);
        api.get("/academic/classes?limit=1000").then((rows) => setClasses(rows || [])).catch(() => setClasses([]));
        api.get("/institution/profile").then((p) => setSchoolCode((p?.profile || p)?.code || "")).catch(() => undefined);
    }, [load]);

    const open = async (item) => {
        setComment("");
        setSelected(await api.get(`/admission/applications/${item.id}`));
    };
    const run = async (action, success) => {
        setBusy(true);
        setError(null);
        setMessage(null);
        try {
            const result = await action();
            setMessage(success);
            await load();
            return result;
        }
        catch (e) {
            setError(e.message || "The action failed");
            return null;
        }
        finally {
            setBusy(false);
        }
    };
    const move = async (status) => {
        if (NEEDS_REASON.has(status) && !comment.trim()) {
            setError("Write the reason the applicant will see in the comment field first.");
            return;
        }
        const done = await run(() => api.post(`/admission/applications/${selected.id}/transition`, { status, comment: comment.trim() || null }), `Application moved to ${label(status)}.`);
        if (done)
            await open(selected);
    };
    const convert = async () => {
        const ok = await confirmDialog({
            title: "Create the student?",
            message: `${selected.applicant_name} becomes a student of ${selected.class_name || "the class"} with an enrolment and a fee invoice. This is done once.`,
            confirmLabel: "Create student",
            cancelLabel: "Cancel",
        });
        if (!ok)
            return;
        const done = await run(() => api.post(`/admission/applications/${selected.id}/convert`, {}), "Student created from the application.");
        if (done) {
            setMessage(`Student created (admission number ${done.registration_number || done.student_id}).${done.temporary_password ? ` Temporary password: ${done.temporary_password}` : ""}`);
            await open(selected);
        }
    };
    const create = async (event) => {
        event.preventDefault();
        const body = Object.fromEntries(Object.entries({ ...form, academic_year: year, class_id: Number(form.class_id) }).filter(([, v]) => v !== ""));
        const done = await run(() => api.post("/admission/applications", body), "Application recorded.");
        if (done)
            setForm(EMPTY);
    };

    const filtered = useMemo(() => {
        const term = query.trim().toLowerCase();
        return items.filter((item) => !term || item.applicant_name.toLowerCase().includes(term) || item.reference.toLowerCase().includes(term));
    }, [items, query]);
    const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });
    const publicLink = schoolCode ? `${window.location.origin}/apply/${schoolCode}` : "";

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-semibold text-gray-900">Admission applications</h1>
                <p className="text-sm text-gray-500">
                    Applications are reviewed here. A student is created only when an approved application is converted.
                    {publicLink && <> Public form: <a className="text-blue-600 underline" href={publicLink} target="_blank" rel="noreferrer">{publicLink}</a></>}
                </p>
            </div>
            {error && <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            {message && <p className="rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</p>}
            <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search by name or reference" className="max-w-sm" />
            <div className="grid gap-3 lg:grid-cols-5">
                {COLUMNS.map(([status, title]) => {
                    const column = filtered.filter((item) => item.status === status);
                    return (
                        <Card key={status}>
                            <CardHeader className="pb-2"><CardTitle className="text-sm">{title} ({column.length})</CardTitle></CardHeader>
                            <CardContent className="space-y-2">
                                {column.length === 0 && <p className="text-xs text-gray-400">None</p>}
                                {column.map((item) => (
                                    <button key={item.id} type="button" onClick={() => open(item)} className={`w-full rounded-md border px-2 py-2 text-left text-sm hover:bg-gray-50 ${selected?.id === item.id ? "border-blue-300 bg-blue-50" : ""}`}>
                                        <span className="block font-medium">{item.applicant_name}</span>
                                        <span className="block text-xs text-gray-500">{item.reference} · {item.class_name}{item.source === "PUBLIC" ? " · online" : ""}</span>
                                    </button>
                                ))}
                            </CardContent>
                        </Card>
                    );
                })}
            </div>
            <div className="flex flex-wrap gap-2 text-xs text-gray-500">
                {CLOSED.map(([status, title]) => <span key={status}>{title}: {filtered.filter((i) => i.status === status).length}</span>)}
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                    <CardHeader><CardTitle className="text-base">{selected ? `${selected.applicant_name} · ${selected.reference}` : "Select an application"}</CardTitle></CardHeader>
                    <CardContent className="space-y-3 text-sm">
                        {selected && (
                            <>
                                <div className="flex flex-wrap items-center gap-2">
                                    <Badge>{label(selected.status)}</Badge>
                                    <span>{selected.class_name} · {selected.academic_year}</span>
                                    {selected.converted_student_id && <span>Student #{selected.converted_student_id}</span>}
                                </div>
                                <p>Guardian: {selected.guardian_name || "—"} {selected.guardian_phone || ""} {selected.guardian_email || ""}</p>
                                {selected.decision_reason && <p className="text-gray-600">Last reason: {selected.decision_reason}</p>}
                                <div>
                                    <p className="font-medium">Documents</p>
                                    {selected.documents.length === 0 ? <p className="text-gray-500">None uploaded.</p> : selected.documents.map((d) => <p key={d.id}>{d.document_type}: {d.file_name}</p>)}
                                </div>
                                <div>
                                    <p className="font-medium">History</p>
                                    {selected.events.map((e, i) => <p key={i} className="text-gray-600">{e.at ? new Date(e.at).toLocaleString() : ""} · {e.from ? `${label(e.from)} → ` : ""}{label(e.to)}{e.comment ? ` — ${e.comment}` : ""}</p>)}
                                </div>
                                {(NEXT[selected.status] || []).length > 0 && (
                                    <>
                                        <Input value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Comment (required to reject or ask for documents/payment)" />
                                        <div className="flex flex-wrap gap-2">
                                            {NEXT[selected.status].map((status) => (
                                                <Button key={status} size="sm" variant={status === "REJECTED" ? "outline" : "default"} disabled={busy} onClick={() => move(status)}>{label(status)}</Button>
                                            ))}
                                        </div>
                                    </>
                                )}
                                {selected.status === "APPROVED" && canConvert && (
                                    <Button disabled={busy} onClick={convert}>Create the student</Button>
                                )}
                            </>
                        )}
                    </CardContent>
                </Card>
                <Card>
                    <CardHeader><CardTitle className="text-base">Record an application ({year || "current year"})</CardTitle></CardHeader>
                    <CardContent>
                        <form onSubmit={create} className="grid gap-3 sm:grid-cols-2">
                            <Input required minLength={2} value={form.applicant_name} onChange={set("applicant_name")} placeholder="Applicant full name" />
                            <select required value={form.class_id} onChange={set("class_id")} className="h-10 rounded-md border px-3 text-sm">
                                <option value="">Class applied for…</option>
                                {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                            </select>
                            <select value={form.gender} onChange={set("gender")} className="h-10 rounded-md border px-3 text-sm">
                                <option value="">Sex…</option><option value="M">Male</option><option value="F">Female</option>
                            </select>
                            <Input type="date" value={form.dob} onChange={set("dob")} />
                            <Input value={form.guardian_name} onChange={set("guardian_name")} placeholder="Parent / guardian name" />
                            <Input value={form.guardian_phone} onChange={set("guardian_phone")} placeholder="Parent / guardian phone" />
                            <Input type="email" value={form.guardian_email} onChange={set("guardian_email")} placeholder="Parent / guardian email" />
                            <Input value={form.previous_school} onChange={set("previous_school")} placeholder="Previous school" />
                            <Button type="submit" disabled={busy || !year}>Record application</Button>
                        </form>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
