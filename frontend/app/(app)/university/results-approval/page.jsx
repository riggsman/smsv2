import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { confirmDialog } from "@/lib/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const ADMINS = ["SCHOOL_ADMIN", "INSTITUTION_ADMIN", "SUPER_ADMIN"];
const LECTURERS = ["LECTURER", "TEACHER"];
const TONE = { UNDER_REVIEW: "default", APPROVED: "outline", PUBLISHED: "secondary", RETURNED: "destructive", WITHHELD: "destructive" };
const ACTION = { SUBMIT: "Submitted", REOPEN: "Resubmitted", APPROVE: "Approved", RETURN: "Returned", PUBLISH: "Published", WITHHOLD: "Withheld" };
const when = (value) => (value ? new Date(value).toLocaleString() : "");
const label = (status) => status.toLowerCase().replace("_", " ");

/** Results approval chain: each stage sees the subject results waiting for it, approves them forward
 *  or returns them with a comment; the last stage publishes or withholds. Admins set the stages. */
export default function ResultsApprovalPage() {
    const role = useAuthStore((state) => state.user?.role);
    const isAdmin = ADMINS.includes(role);
    const isLecturer = LECTURERS.includes(role);
    const [view, setView] = useState(LECTURERS.includes(role) ? "all" : "mine");
    const [teaching, setTeaching] = useState([]);
    const [batches, setBatches] = useState([]);
    const [chain, setChain] = useState(null);
    const [draft, setDraft] = useState([]);
    const [comment, setComment] = useState({});
    const [open, setOpen] = useState(null);
    const [note, setNote] = useState(null);
    const [busy, setBusy] = useState(false);

    const load = useCallback(async () => {
        try {
            const [rows, stages] = await Promise.all([
                api.get(`/academics/result-batches${view === "mine" ? "?queue=mine" : ""}`),
                api.get("/academics/approval-stages"),
            ]);
            setBatches(rows || []);
            setChain(stages);
            setDraft((stages?.stages || []).map(({ name, role_code }) => ({ name, role_code })));
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "Unable to load results" });
        }
    }, [view]);
    useEffect(() => { load(); }, [load]);
    useEffect(() => {
        if (isLecturer)
            api.get("/academic/offerings?mine=true").then((rows) => setTeaching((rows || []).filter((o) => ["ACTIVE", "COMPLETED"].includes(o.status)))).catch(() => setTeaching([]));
    }, [isLecturer]);

    const stages = chain?.stages || [];
    const lastRole = stages.length ? stages[stages.length - 1].role_code : null;
    const run = async (action, text) => {
        setBusy(true);
        setNote(null);
        try {
            await action();
            setNote({ text });
            await load();
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "The action failed" });
        }
        finally {
            setBusy(false);
        }
    };
    const act = async (batch, verb) => {
        const text = (comment[batch.id] || "").trim();
        if ((verb === "return" || verb === "withhold") && !text) {
            setNote({ bad: true, text: verb === "return" ? "Say what needs correcting before returning." : "Give the reason for withholding." });
            return;
        }
        if (verb === "publish" || verb === "withhold") {
            const ok = await confirmDialog({
                title: verb === "publish" ? "Publish these results?" : "Withhold these results?",
                message: verb === "publish"
                    ? `${batch.subject_code} marks for ${batch.class_name} become visible to ${batch.students} student(s).`
                    : `${batch.subject_code} marks for ${batch.class_name} are hidden from students until published again.`,
                confirmLabel: verb === "publish" ? "Publish" : "Withhold",
                tone: verb === "publish" ? "info" : "danger",
            });
            if (!ok)
                return;
        }
        const done = { approve: "Approved and sent to the next stage.", return: "Returned with your comment.", publish: "Results published.", withhold: "Results withheld." }[verb];
        await run(() => api.post(`/academics/result-batches/${batch.id}/${verb}`, { comment: text || null }), done);
        setComment({ ...comment, [batch.id]: "" });
    };
    const saveChain = (stagesToSave) => run(() => api.put("/academics/approval-stages", { stages: stagesToSave.filter((s) => s.name.trim() && s.role_code.trim()) }),
        stagesToSave.length ? "Approval chain saved." : "Approval chain reset to the institution's default.");

    const submit = (o) => run(() => api.post("/academics/result-batches", {
        academic_year: o.academic_year, term: Number(o.semester), class_id: o.class_id, stream_id: o.stream_id, subject_id: o.subject_id,
        comment: (comment[`o${o.id}`] || "").trim() || null,
    }), `${o.course_code} results sent to the ${stages[0]?.name || "first stage"}.`);
    const batchFor = (o) => batches.find((b) => b.subject_id === o.subject_id && b.class_id === o.class_id && b.stream_id === o.stream_id
        && b.academic_year === o.academic_year && String(b.term) === String(o.semester));
    const mayAct = (b) => b.status === "UNDER_REVIEW" && b.stage_role === role;
    const mayFinish = (b) => lastRole === role && ["APPROVED", "PUBLISHED"].includes(b.status);

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-semibold text-gray-900">Results approval</h1>
                <p className="text-sm text-gray-500">
                    {stages.length ? stages.map((s) => s.name).join(" → ") : "This institution approves marks one by one (no chain)."}
                </p>
            </div>
            <div className="flex gap-2">
                {[["mine", "Waiting for me"], ["all", "All results"]].map(([key, text]) => (
                    <Button key={key} size="sm" variant={view === key ? "default" : "outline"} onClick={() => setView(key)}>{text}</Button>))}
            </div>
            {note && <p className={`rounded-md border px-3 py-2 text-sm ${note.bad ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>{note.text}</p>}

            {isLecturer && teaching.length > 0 && (
                <Card>
                    <CardHeader><CardTitle className="text-base">Submit results</CardTitle></CardHeader>
                    <CardContent className="space-y-2 text-sm">
                        <p className="text-gray-500">Enter the marks in Mark Registration first, then send each course's results into the approval chain.</p>
                        {teaching.map((o) => {
                            const batch = batchFor(o);
                            const locked = batch && ["UNDER_REVIEW", "WITHHELD"].includes(batch.status);
                            return (
                                <div key={o.id} className="flex flex-wrap items-center gap-2 border-t pt-2">
                                    <span className="min-w-[180px] flex-1">{o.course_code} · {o.course_title} <span className="text-xs text-gray-500">(semester {o.semester})</span></span>
                                    {batch && <Badge variant={TONE[batch.status] || "outline"}>{label(batch.status)}</Badge>}
                                    {!locked && <Input className="w-56" value={comment[`o${o.id}`] || ""} onChange={(e) => setComment({ ...comment, [`o${o.id}`]: e.target.value })} placeholder="Note to reviewers (optional)" />}
                                    {!locked && <Button size="sm" disabled={busy} onClick={() => submit(o)}>{batch ? "Resubmit" : "Submit"}</Button>}
                                </div>);
                        })}
                    </CardContent>
                </Card>
            )}
            {batches.length === 0 && <p className="text-sm text-gray-500">{view === "mine" ? "Nothing is waiting for you." : "No results have been submitted yet."}</p>}
            <div className="space-y-3">
                {batches.map((b) => (
                    <Card key={b.id}>
                        <CardContent className="space-y-3 pt-4 text-sm">
                            <div className="flex flex-wrap items-start justify-between gap-2">
                                <div>
                                    <p className="font-medium text-gray-900">{b.subject_code} · {b.subject_name}</p>
                                    <p className="text-xs text-gray-500">{b.class_name} · {b.academic_year} · semester {b.term} · {b.students} student(s) · average {b.average_20 ?? "—"}/20 · {b.below_10} below 10</p>
                                </div>
                                <div className="text-right">
                                    <Badge variant={TONE[b.status] || "outline"}>{label(b.status)}</Badge>
                                    {b.status === "UNDER_REVIEW" && <p className="mt-1 text-xs text-gray-500">Stage {b.current_stage} of {b.stages.length}: {b.stage_name}</p>}
                                </div>
                            </div>
                            <div className="flex gap-1" aria-label="Progress">
                                {b.stages.map((s) => {
                                    const done = b.status === "APPROVED" || b.status === "PUBLISHED" || (b.status === "UNDER_REVIEW" && s.position < b.current_stage);
                                    const here = b.status === "UNDER_REVIEW" && s.position === b.current_stage;
                                    return <span key={s.position} title={s.name} className={`h-1.5 flex-1 rounded ${done ? "bg-green-500" : here ? "bg-blue-500" : "bg-gray-200"}`} />;
                                })}
                            </div>
                            {(mayAct(b) || mayFinish(b)) && (
                                <div className="flex flex-wrap items-center gap-2">
                                    <Input className="min-w-[220px] flex-1" value={comment[b.id] || ""} onChange={(e) => setComment({ ...comment, [b.id]: e.target.value })}
                                        placeholder={mayAct(b) ? "Comment (required to return)" : "Comment (required to withhold)"} />
                                    {mayAct(b) && <Button size="sm" disabled={busy} onClick={() => act(b, "approve")}>Approve</Button>}
                                    {mayAct(b) && <Button size="sm" variant="outline" disabled={busy} onClick={() => act(b, "return")}>Return</Button>}
                                    {mayFinish(b) && b.status === "APPROVED" && <Button size="sm" disabled={busy} onClick={() => act(b, "publish")}>Publish</Button>}
                                    {mayFinish(b) && <Button size="sm" variant="outline" disabled={busy} onClick={() => act(b, "withhold")}>Withhold</Button>}
                                </div>
                            )}
                            <button type="button" className="text-xs text-blue-700 hover:underline" onClick={() => setOpen(open === b.id ? null : b.id)}>
                                {open === b.id ? "Hide history" : `History (${b.history.length})`}
                            </button>
                            {open === b.id && (
                                <ol className="space-y-1 border-l pl-3 text-xs text-gray-600">
                                    {b.history.map((h, i) => (
                                        <li key={i}>
                                            <span className="font-medium">{ACTION[h.action] || h.action}</span>
                                            {h.stage > 0 && b.stages[h.stage - 1] ? ` at ${b.stages[h.stage - 1].name}` : ""} · {when(h.at)}
                                            {h.comment && <span className="block text-gray-500">“{h.comment}”</span>}
                                        </li>))}
                                </ol>
                            )}
                        </CardContent>
                    </Card>))}
            </div>

            {isAdmin && chain && (
                <Card>
                    <CardHeader><CardTitle className="text-base">Approval stages {chain.custom ? "(customised)" : "(default)"}</CardTitle></CardHeader>
                    <CardContent className="space-y-3 text-sm">
                        <p className="text-gray-500">Results go through these stages in order. The last stage publishes. The chain cannot change while results are under review.</p>
                        {draft.map((s, i) => (
                            <div key={i} className="flex flex-wrap gap-2">
                                <span className="w-6 pt-2 text-gray-400">{i + 1}.</span>
                                <Input className="flex-1" value={s.name} onChange={(e) => setDraft(draft.map((d, j) => (j === i ? { ...d, name: e.target.value } : d)))} placeholder="Stage name" />
                                <Input className="flex-1 font-mono" value={s.role_code} onChange={(e) => setDraft(draft.map((d, j) => (j === i ? { ...d, role_code: e.target.value.toUpperCase() } : d)))} placeholder="ROLE_CODE" />
                                <Button size="sm" variant="outline" onClick={() => setDraft(draft.filter((_, j) => j !== i))}>Remove</Button>
                            </div>))}
                        <div className="flex flex-wrap gap-2">
                            <Button size="sm" variant="outline" disabled={draft.length >= 10} onClick={() => setDraft([...draft, { name: "", role_code: "" }])}>Add stage</Button>
                            <Button size="sm" disabled={busy || draft.length === 0} onClick={() => saveChain(draft)}>Save chain</Button>
                            {chain.custom && <Button size="sm" variant="outline" disabled={busy} onClick={() => saveChain([])}>Use default</Button>}
                        </div>
                    </CardContent>
                </Card>
            )}
        </div>
    );
}
