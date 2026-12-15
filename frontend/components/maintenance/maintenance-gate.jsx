import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Wrench } from "lucide-react";
import { useI18n } from "@/components/providers/i18n-provider";
import { useAuthStore } from "@/lib/store/auth";
import {
    isPlatformAdmin,
    refreshMaintenance,
    useMaintenanceStore,
    useMaintenanceWatcher,
} from "@/lib/maintenance";

// Pages that stay reachable during maintenance: platform admins must be able to
// sign in, and document verification is public and read-only.
const VERIFY_PATH = /^\/[^/]+\/verify\/[^/]+\/?$/;

function stillOpen(pathname) {
    return pathname === "/login" || VERIFY_PATH.test(pathname);
}

export function MaintenanceScreen({ message }) {
    const { tr } = useI18n();
    const [checking, setChecking] = useState(false);
    const signedIn = useAuthStore((state) => state.isAuthenticated);
    const clearSession = useAuthStore((state) => state.clearSession);

    const check = async () => {
        setChecking(true);
        await refreshMaintenance();
        setChecking(false);
    };

    return (
        <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
            <div className="w-full max-w-lg rounded-2xl border bg-white p-8 text-center shadow-sm">
                <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-full bg-amber-100 text-amber-700">
                    <Wrench className="h-7 w-7" />
                </div>
                <h1 className="text-2xl font-semibold text-slate-900">{tr("We'll be back soon")}</h1>
                <p className="mt-2 text-sm text-slate-500">{tr("The platform is undergoing maintenance.")}</p>
                {message ? <p className="mt-5 whitespace-pre-line rounded-lg bg-slate-50 px-4 py-3 text-slate-700">{message}</p> : null}
                <p className="mt-5 text-sm text-slate-500">
                    {tr("This page will reopen the platform by itself as soon as maintenance ends.")}
                </p>
                <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
                    <button
                        type="button"
                        onClick={check}
                        disabled={checking}
                        className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                    >
                        {checking ? tr("Checking...") : tr("Check again")}
                    </button>
                    {signedIn ? (
                        <button
                            type="button"
                            onClick={clearSession}
                            className="rounded-md border px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                        >
                            {tr("Sign out")}
                        </button>
                    ) : (
                        <Link to="/login" className="text-sm text-blue-600 hover:underline">
                            {tr("Platform administrator sign-in")}
                        </Link>
                    )}
                </div>
            </div>
        </div>
    );
}

function Banner({ children }) {
    return (
        <div className="sticky top-0 z-50 flex items-center justify-center gap-2 bg-amber-500 px-4 py-2 text-center text-sm font-medium text-white">
            <Wrench className="h-4 w-4 shrink-0" />
            <span>{children}</span>
        </div>
    );
}

/**
 * While maintenance is on, everyone except platform administrators sees the
 * maintenance screen; the server refuses their requests anyway.
 */
export function MaintenanceGate({ children }) {
    useMaintenanceWatcher();
    const { tr } = useI18n();
    const { pathname } = useLocation();
    const enabled = useMaintenanceStore((state) => state.enabled);
    const message = useMaintenanceStore((state) => state.message);
    const user = useAuthStore((state) => state.user);
    const signedIn = useAuthStore((state) => state.isAuthenticated);

    if (!enabled)
        return children;
    if (signedIn && isPlatformAdmin(user)) {
        return (
            <>
                <Banner>{tr("Maintenance mode is on. Only platform administrators can use the platform.")}</Banner>
                {children}
            </>
        );
    }
    if (stillOpen(pathname) && !(signedIn && pathname === "/login")) {
        return (
            <>
                {pathname === "/login" ? <Banner>{tr("Maintenance in progress: only platform administrators can sign in.")}</Banner> : null}
                {children}
            </>
        );
    }
    return <MaintenanceScreen message={message} />;
}
