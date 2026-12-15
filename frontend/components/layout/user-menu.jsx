/**
 * The avatar in the top bar: opens a menu with the signed-in user's name, a link
 * to their profile (where they choose their language) and Log out.
 */
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronDown, Globe, LogOut, UserRound } from "lucide-react";
import { useAuthStore } from "@/lib/store/auth";
import { useI18n } from "@/components/providers/i18n-provider";
import { roleLabel } from "@/lib/access/role-portals";
import { api } from "@/lib/api/client";
import { confirmDialog } from "@/lib/dialog";
import styles from "./shell.module.css";

export function userInitials(name) {
    return (name || "U")
        .split(" ")
        .filter(Boolean)
        .map((part) => part[0])
        .join("")
        .slice(0, 2)
        .toUpperCase();
}

export function userRoleText(user) {
    if (user?.userType === "PLATFORM")
        return "Platform administrator";
    const label = roleLabel(user?.role) || user?.role?.replace(/_/g, " ") || "";
    return label.charAt(0) + label.slice(1).toLowerCase();
}

const LANGUAGE_NAMES = { EN: "English", FR: "Français" };

export function UserMenu() {
    const { tr, language } = useI18n();
    const router = useRouter();
    const user = useAuthStore((state) => state.user);
    const clearSession = useAuthStore((state) => state.clearSession);
    const [open, setOpen] = useState(false);
    const rootRef = useRef(null);

    useEffect(() => {
        if (!open)
            return undefined;
        const onPointer = (event) => {
            if (rootRef.current && !rootRef.current.contains(event.target))
                setOpen(false);
        };
        const onKey = (event) => {
            if (event.key === "Escape")
                setOpen(false);
        };
        document.addEventListener("mousedown", onPointer);
        document.addEventListener("keydown", onKey);
        return () => {
            document.removeEventListener("mousedown", onPointer);
            document.removeEventListener("keydown", onKey);
        };
    }, [open]);

    const logout = async () => {
        setOpen(false);
        const confirmed = await confirmDialog({
            title: "Log out?",
            message: "You will need to sign in again to continue.",
            tone: "info",
            confirmLabel: "Log out",
        });
        if (!confirmed)
            return;
        api.post("/auth/logout").catch(() => undefined);
        clearSession();
        document.cookie = "access_token=; path=/; max-age=0; sameSite=lax";
        router.replace("/login");
    };

    return (
        <div ref={rootRef} className="relative">
            <button
                type="button"
                onClick={() => setOpen((value) => !value)}
                className="flex items-center gap-1 rounded-full p-0.5 pr-1.5 transition-colors hover:bg-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40"
                aria-haspopup="menu"
                aria-expanded={open}
                aria-label={tr("Account menu")}
                title={user?.name || ""}
            >
                <span className={styles.avatar}>{userInitials(user?.name)}</span>
                <ChevronDown className={`h-3.5 w-3.5 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`} aria-hidden="true" />
            </button>
            {open ? (
                <div
                    role="menu"
                    className="absolute right-0 top-full z-50 mt-2 w-64 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl ring-1 ring-black/5 animate-dialog-panel"
                >
                    <div className="flex items-center gap-3 border-b border-slate-100 bg-slate-50/70 px-4 py-3">
                        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-sm font-bold text-indigo-700">
                            {userInitials(user?.name)}
                        </span>
                        <div className="min-w-0">
                            <p className="truncate text-sm font-semibold text-slate-900">{user?.name || tr("User")}</p>
                            <p className="truncate text-xs text-slate-500">{tr(userRoleText(user))}</p>
                            {user?.institutionName && user?.userType !== "PLATFORM" ? (
                                <p className="truncate text-xs text-slate-400">{user.institutionName}</p>
                            ) : null}
                        </div>
                    </div>
                    <div className="py-1.5">
                        <Link
                            href="/profile"
                            role="menuitem"
                            onClick={() => setOpen(false)}
                            className="flex items-center gap-3 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 hover:text-slate-900"
                        >
                            <UserRound className="h-4 w-4 text-slate-400" aria-hidden="true" />
                            {tr("My profile")}
                        </Link>
                        <Link
                            href="/profile#language"
                            role="menuitem"
                            onClick={() => setOpen(false)}
                            className="flex items-center justify-between gap-3 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 hover:text-slate-900"
                        >
                            <span className="flex items-center gap-3">
                                <Globe className="h-4 w-4 text-slate-400" aria-hidden="true" />
                                {tr("Language")}
                            </span>
                            <span className="text-xs font-medium text-slate-500">{LANGUAGE_NAMES[language] || language}</span>
                        </Link>
                    </div>
                    <div className="border-t border-slate-100 py-1.5">
                        <button
                            type="button"
                            role="menuitem"
                            onClick={logout}
                            className="flex w-full items-center gap-3 px-4 py-2 text-left text-sm font-medium text-red-600 hover:bg-red-50"
                        >
                            <LogOut className="h-4 w-4" aria-hidden="true" />
                            {tr("Log out")}
                        </button>
                    </div>
                </div>
            ) : null}
        </div>
    );
}
