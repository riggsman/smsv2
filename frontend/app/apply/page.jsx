import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiUrl } from "@/lib/api/client";

const EMPTY = { applicant_name: "", gender: "", dob: "", birth_place: "", class_id: "", previous_school: "", guardian_name: "", guardian_relationship: "GUARDIAN", guardian_phone: "", guardian_email: "", address: "", website: "" };

/** Public admission application form: /apply/{school code}. No account needed. */
export default function PublicApplyPage() {
    const { tenantCode } = useParams();
    const [info, setInfo] = useState(null);
    const [form, setForm] = useState(EMPTY);
    const [error, setError] = useState(null);
    const [done, setDone] = useState(null);
    const [busy, setBusy] = useState(false);

    useEffect(() => {
        fetch(apiUrl(`/public/${encodeURIComponent(tenantCode)}/application-form`))
            .then(async (res) => {
                const body = await res.json();
                if (!res.ok)
                    throw new Error(body?.error?.message || "This school does not accept online applications.");
                setInfo(body);
            })
            .catch((e) => setError(e.message));
    }, [tenantCode]);

    const submit = async (event) => {
        event.preventDefault();
        setBusy(true);
        setError(null);
        try {
            const body = Object.fromEntries(Object.entries({ ...form, academic_year: info.academic_year, class_id: Number(form.class_id) }).filter(([, v]) => v !== ""));
            const res = await fetch(apiUrl(`/public/${encodeURIComponent(tenantCode)}/applications`), {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            });
            const data = await res.json();
            if (!res.ok)
                throw new Error(data?.error?.message || "The application could not be sent.");
            setDone(data);
        }
        catch (e) {
            setError(e.message);
        }
        finally {
            setBusy(false);
        }
    };
    const set = (key) => (event) => setForm({ ...form, [key]: event.target.value });
    const field = "h-10 w-full rounded-md border border-gray-300 px-3 text-sm";

    return (
        <main className="min-h-screen bg-gray-50 px-4 py-10">
            <div className="mx-auto max-w-2xl rounded-xl border bg-white p-6 shadow-sm">
                {info && <h1 className="text-xl font-semibold text-gray-900">{info.school.name}: application for admission</h1>}
                {info && <p className="mt-1 text-sm text-gray-500">Academic year {info.academic_year}. The school will contact you after reviewing the application.</p>}
                {error && <p className="mt-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
                {done && (
                    <div className="mt-6 rounded-md border border-green-200 bg-green-50 p-4 text-sm text-green-800">
                        <p className="font-medium">Application sent.</p>
                        <p>Your reference is <b>{done.reference}</b>. Keep it to follow up with {done.school}.</p>
                    </div>
                )}
                {info && !done && (
                    <form onSubmit={submit} className="mt-6 grid gap-4 sm:grid-cols-2">
                        <label className="sm:col-span-2 text-sm">Applicant full name<input required minLength={2} className={field} value={form.applicant_name} onChange={set("applicant_name")} /></label>
                        <label className="text-sm">Class applied for
                            <select required className={field} value={form.class_id} onChange={set("class_id")}>
                                <option value="">Choose…</option>
                                {info.classes.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                            </select>
                        </label>
                        <label className="text-sm">Sex
                            <select className={field} value={form.gender} onChange={set("gender")}>
                                <option value="">—</option><option value="M">Male</option><option value="F">Female</option>
                            </select>
                        </label>
                        <label className="text-sm">Date of birth<input type="date" className={field} value={form.dob} onChange={set("dob")} /></label>
                        <label className="text-sm">Place of birth<input className={field} value={form.birth_place} onChange={set("birth_place")} /></label>
                        <label className="sm:col-span-2 text-sm">Previous school<input className={field} value={form.previous_school} onChange={set("previous_school")} /></label>
                        <label className="text-sm">Parent / guardian name<input required className={field} value={form.guardian_name} onChange={set("guardian_name")} /></label>
                        <label className="text-sm">Relationship
                            <select className={field} value={form.guardian_relationship} onChange={set("guardian_relationship")}>
                                <option value="FATHER">Father</option><option value="MOTHER">Mother</option><option value="GUARDIAN">Guardian</option><option value="OTHER">Other</option>
                            </select>
                        </label>
                        <label className="text-sm">Phone<input required className={field} value={form.guardian_phone} onChange={set("guardian_phone")} placeholder="6XX XXX XXX" /></label>
                        <label className="text-sm">Email<input type="email" className={field} value={form.guardian_email} onChange={set("guardian_email")} /></label>
                        <label className="sm:col-span-2 text-sm">Address<input className={field} value={form.address} onChange={set("address")} /></label>
                        {/* Hidden from people; automated spam fills it and is refused. */}
                        <input type="text" tabIndex={-1} autoComplete="off" className="hidden" value={form.website} onChange={set("website")} aria-hidden="true" />
                        <button type="submit" disabled={busy} className="sm:col-span-2 h-10 rounded-md bg-blue-600 text-sm font-medium text-white disabled:opacity-60">
                            {busy ? "Sending…" : "Send application"}
                        </button>
                    </form>
                )}
            </div>
        </main>
    );
}
