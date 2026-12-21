import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { currentBranch, setCurrentBranch } from "@/lib/branch";
import { useAuthStore } from "@/lib/store/auth";

/** Branch switcher (FR-BR-8): school-wide administrators choose all branches, the main
 *  campus or one branch; a branch administrator just sees which branch they work in. */
export function BranchSwitcher() {
    const user = useAuthStore((state) => state.user);
    const [info, setInfo] = useState(null);
    const [value, setValue] = useState(currentBranch());

    useEffect(() => {
        if (!user || user.userType === "PLATFORM")
            return;
        api.get("/institution/branches").then(setInfo).catch(() => setInfo(null));
    }, [user]);

    if (!info || info.branches.length === 0)
        return null;
    const style = { height: 30, borderRadius: 6, border: "1px solid #d1d5db", padding: "0 6px", fontSize: 12, background: "white" };
    if (info.restricted) {
        return <span style={{ fontSize: 12, color: "#374151" }} title="You work in these branches">Branch: {info.branches.map((b) => b.name).join(", ")}</span>;
    }
    const change = (event) => {
        setValue(event.target.value);
        setCurrentBranch(event.target.value);
        window.location.reload();
    };
    return (
        <select aria-label="Branch" style={style} value={value} onChange={change}>
            <option value="">All branches</option>
            <option value="0">Main campus</option>
            {info.branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
        </select>
    );
}
