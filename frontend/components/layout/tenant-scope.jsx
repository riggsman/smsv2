import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Building2, ChevronDown, Globe, LogOut, Search } from "lucide-react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { useAuthStore } from "@/lib/store/auth";
import {
    enterTenantScope,
    exitTenantScope,
    isPlatformWidePath,
    usePlatformScope,
    useInScope,
} from "@/lib/platform-scope";

function usePlatformAdmin() {
    const user = useAuthStore((state) => state.user);
    return user?.userType === "PLATFORM" && user?.role === "SUPER_ADMIN";
}

/** Top-bar control: work platform-wide or inside one institution. */
export function TenantScopePicker() {
    const { tr } = useI18n();
    const isAdmin = usePlatformAdmin();
    const tenant = usePlatformScope((state) => state.tenant);
    const [open, setOpen] = useState(false);
    const [query, setQuery] = useState("");
    const [institutions, setInstitutions] = useState(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const panel = useRef(null);

    useEffect(() => {
        if (!open || institutions)
            return;
        api.get("/platform/institutions").then(setInstitutions).catch((e) => setError(e.message));
    }, [open, institutions]);
    useEffect(() => {
        if (!open)
            return undefined;
        const close = (event) => {
            if (panel.current && !panel.current.contains(event.target))
                setOpen(false);
        };
        document.addEventListener("mousedown", close);
        return () => document.removeEventListener("mousedown", close);
    }, [open]);

    const matches = useMemo(() => {
        const text = query.trim().toLowerCase();
        return (institutions || [])
            .filter((row) => !text || `${row.name} ${row.code || ""} ${row.city || ""}`.toLowerCase().includes(text))
            .slice(0, 50);
    }, [institutions, query]);

    if (!isAdmin)
        return null;

    const choose = async (schoolId) => {
        setBusy(true);
        setError(null);
        try {
            if (tenant)
                await exitTenantScope();
            if (schoolId)
                await enterTenantScope(schoolId);
            setOpen(false);
            setQuery("");
        }
        catch (e) {
            setError(e.message || tr("Unable to change the scope"));
        }
        finally {
            setBusy(false);
        }
    };

    return (
        <div ref={panel} style={{ position: "relative" }}>
            <button
                type="button"
                onClick={() => setOpen((value) => !value)}
                className={`flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm font-medium ${tenant ? "border-amber-400 bg-amber-50 text-amber-900" : "border-slate-200 bg-white text-slate-700"}`}
                title={tr("Choose where your changes apply")}
            >
                {tenant ? <Building2 className="h-4 w-4" /> : <Globe className="h-4 w-4" />}
                <span className="max-w-[180px] truncate">{tenant ? tenant.name : tr("Platform (all tenants)")}</span>
                <ChevronDown className="h-4 w-4" />
            </button>
            {open && (
                <div className="absolute right-0 z-50 mt-2 w-80 rounded-lg border bg-white p-2 shadow-lg">
                    <button
                        type="button"
                        disabled={busy || !tenant}
                        onClick={() => choose(null)}
                        className="flex w-full items-center gap-2 rounded-md px-2 py-2 text-left text-sm hover:bg-slate-50 disabled:opacity-60"
                    >
                        <Globe className="h-4 w-4 text-slate-500" />
                        <span>
                            <span className="block font-medium">{tr("Platform (all tenants)")}</span>
                            <span className="block text-xs text-slate-500">{tr("Changes apply to every institution.")}</span>
                        </span>
                    </button>
                    <div className="my-2 flex items-center gap-2 rounded-md border px-2">
                        <Search className="h-4 w-4 text-slate-400" />
                        <input
                            autoFocus
                            value={query}
                            onChange={(e) => setQuery(e.target.value)}
                            placeholder={tr("Search institutions")}
                            className="h-9 w-full bg-transparent text-sm outline-none"
                        />
                    </div>
                    {error && <p className="px-2 text-xs text-red-600">{error}</p>}
                    <div className="max-h-72 overflow-y-auto">
                        {institutions === null && !error ? <p className="px-2 py-2 text-sm text-slate-500">{tr("Loading...")}</p> : null}
                        {matches.map((row) => (
                            <button
                                key={row.id}
                                type="button"
                                disabled={busy}
                                onClick={() => choose(row.id)}
                                className={`flex w-full items-center justify-between gap-2 rounded-md px-2 py-2 text-left text-sm hover:bg-slate-50 ${tenant?.school_id === row.id ? "bg-amber-50" : ""}`}
                            >
                                <span className="truncate">
                                    <span className="block truncate font-medium">{row.name}</span>
                                    <span className="block text-xs text-slate-500">{[row.code, row.city].filter(Boolean).join(" · ")}</span>
                                </span>
                                {row.status !== "ACTIVE" ? <span className="text-xs text-slate-400">{row.status}</span> : null}
                            </button>
                        ))}
                        {institutions && matches.length === 0 ? <p className="px-2 py-2 text-sm text-slate-500">{tr("No institutions found")}</p> : null}
                    </div>
                </div>
            )}
        </div>
    );
}

/** Coloured bar shown under the top bar while working inside an institution. */
export function TenantScopeBar() {
    const { tr } = useI18n();
    const isAdmin = usePlatformAdmin();
    const tenant = usePlatformScope((state) => state.tenant);
    const [busy, setBusy] = useState(false);
    if (!isAdmin || !tenant)
        return null;
    return (
        <div className="flex flex-wrap items-center justify-center gap-3 bg-amber-100 px-4 py-2 text-sm text-amber-900">
            <Building2 className="h-4 w-4" />
            <span>
                {tr("Acting on")} <strong>{tenant.name}</strong>{tenant.code ? ` (${tenant.code})` : ""}. {tr("Changes apply to this institution only.")}
            </span>
            <Link to="/platform/features" className="font-medium underline">{tr("Features")}</Link>
            <Link to={`/platform/schools/${tenant.school_id}`} className="font-medium underline">{tr("Institution")}</Link>
            <button
                type="button"
                disabled={busy}
                onClick={async () => {
                    setBusy(true);
                    await exitTenantScope().catch(() => {});
                    setBusy(false);
                }}
                className="inline-flex items-center gap-1 rounded-md bg-amber-900 px-2 py-1 text-xs font-medium text-white hover:bg-amber-800"
            >
                <LogOut className="h-3 w-3" /> {tr("Exit scope")}
            </button>
        </div>
    );
}

/** Platform-wide pages become read-only while an institution is selected. */
export function PlatformWideGuard({ children }) {
    const { tr } = useI18n();
    const { pathname } = useLocation();
    const isAdmin = usePlatformAdmin();
    const tenant = usePlatformScope((state) => state.tenant);
    if (!isAdmin || !tenant || !isPlatformWidePath(pathname))
        return children;
    return (
        <>
            <div className="mb-4 rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
                {tr("This page changes every institution, so it is read-only while you are working in")} <strong>{tenant.name}</strong>.{" "}
                <button type="button" className="font-medium underline" onClick={() => exitTenantScope().catch(() => {})}>
                    {tr("Exit scope")}
                </button>
            </div>
            <fieldset disabled className="m-0 min-w-0 border-0 p-0">
                {children}
            </fieldset>
        </>
    );
}

/**
 * Wraps controls that change one institution. Outside that institution's scope
 * they are disabled and a button offers to enter it.
 */
export function TenantChangeGuard({ schoolId, schoolName, children }) {
    const { tr } = useI18n();
    const isAdmin = usePlatformAdmin();
    const inScope = useInScope(schoolId);
    const tenant = usePlatformScope((state) => state.tenant);
    const [busy, setBusy] = useState(false);
    if (!isAdmin || inScope)
        return children;
    return (
        <>
            <div className="mb-4 flex flex-wrap items-center gap-3 rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
                <span>
                    {tenant
                        ? tr("You are working in another institution. Switch to this one to make changes.")
                        : tr("Select this institution to make changes; they will be recorded against it.")}
                </span>
                <button
                    type="button"
                    disabled={busy}
                    onClick={async () => {
                        setBusy(true);
                        try {
                            if (tenant)
                                await exitTenantScope();
                            await enterTenantScope(schoolId);
                        }
                        finally {
                            setBusy(false);
                        }
                    }}
                    className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                    {schoolName ? `${tr("Work in")} ${schoolName}` : tr("Work in this institution")}
                </button>
            </div>
            <fieldset disabled className="m-0 min-w-0 border-0 p-0">
                {children}
            </fieldset>
        </>
    );
}
