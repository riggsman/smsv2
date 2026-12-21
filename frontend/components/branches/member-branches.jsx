import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

/** Limit a staff member to some branches (they become a branch administrator for their role).
 *  No branch ticked = the whole school. Shown only when the school has branches. */
export function MemberBranchesCard({ member }) {
    const [branches, setBranches] = useState([]);
    const [selected, setSelected] = useState([]);
    const [busy, setBusy] = useState(false);
    const [note, setNote] = useState(null);

    useEffect(() => {
        api.get("/institution/branches").then((info) => setBranches(info?.restricted ? [] : info?.branches || [])).catch(() => setBranches([]));
    }, []);
    useEffect(() => {
        setNote(null);
        if (!member)
            return;
        api.get(`/institution/memberships/${member.id}/branches`).then((r) => setSelected(r.branch_ids || [])).catch(() => setSelected([]));
    }, [member]);

    if (!member || branches.length === 0)
        return null;
    const toggle = (id) => setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));
    const save = async () => {
        setBusy(true);
        setNote(null);
        try {
            const r = await api.put(`/institution/memberships/${member.id}/branches`, { branch_ids: selected });
            setNote({ text: r.branch_ids.length ? "Saved. This member now sees only the ticked branches." : "Saved. This member sees the whole school." });
        }
        catch (e) {
            setNote({ bad: true, text: e.message || "Unable to save branches" });
        }
        finally {
            setBusy(false);
        }
    };
    return (
        <Card>
            <CardHeader><CardTitle className="text-base">Branches for {member.user_name || member.name || `member #${member.id}`}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
                <p className="text-sm text-gray-500">Tick branches to limit this member to them (a branch administrator). Leave all unticked for the whole school.</p>
                <div className="flex flex-wrap gap-4">
                    {branches.map((b) => (
                        <label key={b.id} className="flex items-center gap-2 text-sm">
                            <input type="checkbox" checked={selected.includes(b.id)} onChange={() => toggle(b.id)} /> {b.name} ({b.code})
                        </label>
                    ))}
                </div>
                {note && <p className={`text-sm ${note.bad ? "text-red-600" : "text-green-700"}`}>{note.text}</p>}
                <Button size="sm" onClick={save} disabled={busy}>Save branches</Button>
            </CardContent>
        </Card>
    );
}
