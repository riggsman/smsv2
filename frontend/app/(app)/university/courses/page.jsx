import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const MANAGERS = ["SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN", "REGISTRAR", "SUPER_ADMIN"];
const NEXT = {
    DRAFT: ["PUBLISHED", "CANCELLED"],
    PUBLISHED: ["ACTIVE", "DRAFT", "CANCELLED"],
    ACTIVE: ["COMPLETED", "CANCELLED"],
    COMPLETED: [],
    CANCELLED: [],
};
const ACTION_LABEL = { PUBLISHED: "Open registration", ACTIVE: "Start teaching", DRAFT: "Back to draft", COMPLETED: "Complete", CANCELLED: "Cancel" };
const TONE = { DRAFT: "secondary", PUBLISHED: "outline", ACTIVE: "default", COMPLETED: "secondary", CANCELLED: "destructive" };

/** University catalogue: courses with prerequisites, and their offerings per semester with the
 *  lecturers who teach them. Managers edit; heads of department, deans and lecturers read. */
export default function UniversityCoursesPage() {
    const role = useAuthStore((state) => state.user?.role);
    const canManage = MANAGERS.includes(role);
    const [tab, setTab] = useState("offerings");
    const [year, setYear] = useState("");
    const [semester, setSemester] = useState("1");
    const [courses, setCourses] = useState([]);
    const [offerings, setOfferings] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [teachers, setTeachers] = useState([]);
    const [note, setNote] = useState(null);
    const [busy, setBusy] = useState(false);
    const [newCourse, setNewCourse] = useState({ code: "", title: "", credit_value: "3", department: "" });
    const [newOffering, setNewOffering] = useState({ course_id: "", class_id: "", stream_id: "", capacity: "60" });
    const [lecturer, setLecturer] = useState({});
    const [reason, setReason] = useState({});

    useEffect(() => { readInstitutionAcademicYear().then((value) => value && setYear(value)); }, []);
    const load = useCallback(async () => {
        try {
            const [c, o] = await Promise.all([
                api.get("/academic/courses"),
                api.get(`/academic/offerings?semester=${semester}${year ? `&academic_year=${encodeURIComponent(year)}` : ""}`),
            ]);
            setCourses(c || []);
            setOfferings(o || []);
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "Unable to load courses" });
        }
    }, [semester, year]);
    useEffect(() => { load(); }, [load]);
    useEffect(() => {
        if (!canManage)
            return;
        Promise.all([api.get("/academic/classes").catch(() => []), api.get("/academic/streams").catch(() => []), api.get("/teachers?limit=1000").catch(() => [])])
            .then(([c, s, t]) => { setClasses(c || []); setStreams(s || []); setTeachers(t || []); });
    }, [canManage]);

    const byId = useMemo(() => Object.fromEntries(courses.map((c) => [c.id, c])), [courses]);
    const teacherName = (id) => teachers.find((t) => t.id === id)?.name || `Lecturer #${id}`;

    const run = async (action, text) => {
        setBusy(true);
        setNote(null);
        try {
            const result = await action();
            setNote({ text });
            await load();
            return result || true;
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "The action failed" });
            return null;
        }
        finally {
            setBusy(false);
        }
    };

    const addCourse = async (event) => {
        event.preventDefault();
        const ok = await run(() => api.post("/academic/courses", {
            code: newCourse.code.trim(), title: newCourse.title.trim(), credit_value: Number(newCourse.credit_value || 0),
            department: newCourse.department.trim() || null,
        }), `Course ${newCourse.code.toUpperCase()} added.`);
        if (ok)
            setNewCourse({ code: "", title: "", credit_value: "3", department: "" });
    };
    const addPrerequisite = (course, requiresId) => requiresId && run(() => api.post(`/academic/courses/${course.id}/prerequisites`, { requires_course_id: Number(requiresId) }),
        `${course.code} now requires ${byId[requiresId]?.code}.`);
    const removePrerequisite = (course, requiresId) => run(() => api.delete(`/academic/courses/${course.id}/prerequisites/${requiresId}`),
        `${byId[requiresId]?.code} is no longer required for ${course.code}.`);
    const addOffering = async (event) => {
        event.preventDefault();
        const ok = await run(() => api.post("/academic/offerings", {
            course_id: Number(newOffering.course_id), academic_year: year, semester,
            class_id: Number(newOffering.class_id), stream_id: Number(newOffering.stream_id), capacity: Number(newOffering.capacity || 30),
        }), "Offering created as a draft. Add its primary lecturer, then open registration.");
        if (ok)
            setNewOffering({ ...newOffering, course_id: "" });
    };
    const transition = (offering, status) => run(() => api.post(`/academic/offerings/${offering.id}/transition`, { status, reason: reason[offering.id] || null }),
        `${offering.code}: ${ACTION_LABEL[status].toLowerCase()} done.`);
    const assign = (offering, role) => lecturer[offering.id] && run(() => api.post(`/academic/offerings/${offering.id}/teachers`, { teacher_id: Number(lecturer[offering.id]), role }),
        `${teacherName(Number(lecturer[offering.id]))} added to ${offering.code}.`);
    const endTeacher = (offering, assignment) => {
        const why = (reason[offering.id] || "").trim();
        if (why.length < 3) {
            setNote({ bad: true, text: "Write the reason in the offering's note box first." });
            return;
        }
        run(() => api.post(`/academic/offering-teachers/${assignment.id}/end`, {
            reason: why, replacement_teacher_id: lecturer[offering.id] ? Number(lecturer[offering.id]) : null,
        }), lecturer[offering.id] ? "Lecturer replaced." : "Lecturer removed.");
    };

    return (
        <div className="space-y-6">
            <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                    <h1 className="text-2xl font-semibold text-gray-900">Courses &amp; offerings</h1>
                    <p className="text-sm text-gray-500">{courses.length} course(s) · {offerings.length} offering(s) in semester {semester}{year ? ` of ${year}` : ""}</p>
                </div>
                <div className="flex gap-2">
                    <select value={semester} onChange={(e) => setSemester(e.target.value)} className="h-10 rounded-md border px-3 text-sm" aria-label="Semester">
                        <option value="1">Semester 1</option>
                        <option value="2">Semester 2</option>
                    </select>
                </div>
            </div>
            <div className="flex gap-2">
                {[["offerings", "Offerings"], ["catalogue", "Catalogue"]].map(([key, label]) => (
                    <Button key={key} size="sm" variant={tab === key ? "default" : "outline"} onClick={() => setTab(key)}>{label}</Button>))}
            </div>
            {note && <p className={`rounded-md border px-3 py-2 text-sm ${note.bad ? "border-red-200 bg-red-50 text-red-700" : "border-green-200 bg-green-50 text-green-700"}`}>{note.text}</p>}

            {tab === "catalogue" && (
                <div className="space-y-6">
                    {canManage && (
                        <Card>
                            <CardHeader><CardTitle className="text-base">Add a course</CardTitle></CardHeader>
                            <CardContent>
                                <form onSubmit={addCourse} className="grid gap-3 md:grid-cols-5">
                                    <Input required value={newCourse.code} onChange={(e) => setNewCourse({ ...newCourse, code: e.target.value })} placeholder="Code (CSC201)" />
                                    <Input required className="md:col-span-2" value={newCourse.title} onChange={(e) => setNewCourse({ ...newCourse, title: e.target.value })} placeholder="Title" />
                                    <Input type="number" min="0" max="60" value={newCourse.credit_value} onChange={(e) => setNewCourse({ ...newCourse, credit_value: e.target.value })} placeholder="Credits" />
                                    <Input value={newCourse.department} onChange={(e) => setNewCourse({ ...newCourse, department: e.target.value })} placeholder="Department" />
                                    <Button type="submit" disabled={busy} className="md:col-span-5 md:w-fit">Add course</Button>
                                </form>
                            </CardContent>
                        </Card>
                    )}
                    <Card>
                        <CardHeader><CardTitle className="text-base">Catalogue</CardTitle></CardHeader>
                        <CardContent className="overflow-x-auto">
                            <table className="w-full min-w-[640px] text-left text-sm">
                                <thead className="border-b text-xs uppercase text-gray-500"><tr><th className="py-2">Code</th><th>Title</th><th>Credits</th><th>Department</th><th>Prerequisites</th></tr></thead>
                                <tbody>
                                    {courses.length === 0 && <tr><td colSpan={5} className="py-4 text-center text-gray-500">No courses yet.</td></tr>}
                                    {courses.map((c) => (
                                        <tr key={c.id} className="border-b align-top">
                                            <td className="py-2 font-mono">{c.code}</td>
                                            <td>{c.title}</td>
                                            <td>{c.credit_value}</td>
                                            <td>{c.department || "—"}</td>
                                            <td className="space-y-1 py-2">
                                                <div className="flex flex-wrap gap-1">
                                                    {c.prerequisites.length === 0 && <span className="text-gray-400">None</span>}
                                                    {c.prerequisites.map((id) => (
                                                        <Badge key={id} variant="outline">
                                                            {byId[id]?.code || id}
                                                            {canManage && <button type="button" className="ml-1 text-gray-400 hover:text-red-600" aria-label={`Remove ${byId[id]?.code}`} onClick={() => removePrerequisite(c, id)}>×</button>}
                                                        </Badge>))}
                                                </div>
                                                {canManage && (
                                                    <select value="" onChange={(e) => addPrerequisite(c, e.target.value)} className="h-8 rounded-md border px-2 text-xs" aria-label={`Add a prerequisite to ${c.code}`}>
                                                        <option value="">+ Requires…</option>
                                                        {courses.filter((o) => o.id !== c.id && !c.prerequisites.includes(o.id)).map((o) => <option key={o.id} value={o.id}>{o.code}</option>)}
                                                    </select>)}
                                            </td>
                                        </tr>))}
                                </tbody>
                            </table>
                        </CardContent>
                    </Card>
                </div>
            )}

            {tab === "offerings" && (
                <div className="space-y-6">
                    {canManage && (
                        <Card>
                            <CardHeader><CardTitle className="text-base">Offer a course in semester {semester}</CardTitle></CardHeader>
                            <CardContent>
                                <form onSubmit={addOffering} className="grid gap-3 md:grid-cols-5">
                                    <select required value={newOffering.course_id} onChange={(e) => setNewOffering({ ...newOffering, course_id: e.target.value })} className="h-10 rounded-md border px-3 text-sm md:col-span-2">
                                        <option value="">Course…</option>
                                        {courses.map((c) => <option key={c.id} value={c.id}>{c.code} · {c.title}</option>)}
                                    </select>
                                    <select required value={newOffering.class_id} onChange={(e) => setNewOffering({ ...newOffering, class_id: e.target.value })} className="h-10 rounded-md border px-3 text-sm">
                                        <option value="">Level…</option>
                                        {classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                                    </select>
                                    <select required value={newOffering.stream_id} onChange={(e) => setNewOffering({ ...newOffering, stream_id: e.target.value })} className="h-10 rounded-md border px-3 text-sm">
                                        <option value="">Group…</option>
                                        {streams.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                                    </select>
                                    <Input type="number" min="1" value={newOffering.capacity} onChange={(e) => setNewOffering({ ...newOffering, capacity: e.target.value })} placeholder="Seats" />
                                    <Button type="submit" disabled={busy || !year} className="md:col-span-5 md:w-fit">Create offering</Button>
                                </form>
                            </CardContent>
                        </Card>
                    )}
                    {offerings.length === 0 && <p className="text-sm text-gray-500">No offerings in this semester.</p>}
                    <div className="grid gap-4 lg:grid-cols-2">
                        {offerings.map((o) => {
                            const active = o.teachers.filter((t) => t.status === "ACTIVE");
                            const hasPrimary = active.some((t) => t.role === "PRIMARY");
                            return (
                                <Card key={o.id}>
                                    <CardHeader className="flex flex-row items-start justify-between gap-2 space-y-0">
                                        <div>
                                            <CardTitle className="text-base">{o.course_code} · {o.course_title}</CardTitle>
                                            <p className="text-xs text-gray-500">{o.code} · {o.credits} credits · {o.registered}/{o.capacity} registered</p>
                                        </div>
                                        <Badge variant={TONE[o.status] || "outline"}>{o.status}</Badge>
                                    </CardHeader>
                                    <CardContent className="space-y-3 text-sm">
                                        <div>
                                            <p className="text-xs font-medium uppercase text-gray-500">Lecturers</p>
                                            {o.teachers.length === 0 && <p className="text-gray-500">No lecturer yet{o.status !== "CANCELLED" ? " — a primary lecturer is needed to start teaching." : "."}</p>}
                                            <ul className="space-y-1">
                                                {o.teachers.map((t) => (
                                                    <li key={t.id} className={`flex items-center justify-between gap-2 ${t.status !== "ACTIVE" ? "text-gray-400 line-through" : ""}`}>
                                                        <span>{teacherName(t.teacher_id)} <span className="text-xs text-gray-500">({t.role.toLowerCase()}{t.end_reason ? ` · ${t.end_reason}` : ""})</span></span>
                                                        {canManage && t.status === "ACTIVE" && !["COMPLETED", "CANCELLED"].includes(o.status) && (
                                                            <Button size="sm" variant="outline" disabled={busy} onClick={() => endTeacher(o, t)}>{lecturer[o.id] ? "Replace" : "End"}</Button>)}
                                                    </li>))}
                                            </ul>
                                        </div>
                                        {canManage && !["COMPLETED", "CANCELLED"].includes(o.status) && (
                                            <div className="space-y-2 border-t pt-3">
                                                <div className="flex flex-wrap gap-2">
                                                    <select value={lecturer[o.id] || ""} onChange={(e) => setLecturer({ ...lecturer, [o.id]: e.target.value })} className="h-9 flex-1 rounded-md border px-2 text-sm" aria-label="Lecturer">
                                                        <option value="">Lecturer…</option>
                                                        {teachers.map((t) => <option key={t.id} value={t.id}>{t.name || t.email}</option>)}
                                                    </select>
                                                    <Button size="sm" variant="outline" disabled={busy || !lecturer[o.id]} onClick={() => assign(o, hasPrimary ? "ASSISTANT" : "PRIMARY")}>
                                                        Add as {hasPrimary ? "assistant" : "primary"}
                                                    </Button>
                                                </div>
                                                <Input value={reason[o.id] || ""} onChange={(e) => setReason({ ...reason, [o.id]: e.target.value })} placeholder="Note (needed to end a lecturer or cancel with students registered)" />
                                                <div className="flex flex-wrap gap-2">
                                                    {NEXT[o.status].map((status) => (
                                                        <Button key={status} size="sm" variant={status === "CANCELLED" ? "outline" : "default"} disabled={busy || (status === "ACTIVE" && !hasPrimary)}
                                                            title={status === "ACTIVE" && !hasPrimary ? "Add the primary lecturer first" : undefined} onClick={() => transition(o, status)}>
                                                            {ACTION_LABEL[status]}
                                                        </Button>))}
                                                </div>
                                            </div>
                                        )}
                                    </CardContent>
                                </Card>);
                        })}
                    </div>
                </div>
            )}
        </div>
    );
}
