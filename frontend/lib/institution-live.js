/**
 * Keeps institution details current without a page reload.
 *
 * The server pushes "institution:updated" {school_id} whenever an institution's
 * name, code or status changes (by the platform or by the institution itself),
 * and "branding:updated" when a logo changes. This hook:
 *  - refreshes the signed-in tenant user's institution name (top bar),
 *  - refreshes the tenant a platform administrator is working in (scope bar),
 *  - re-fires both as a window event so open pages can reload their data
 *    (see useInstitutionChanged).
 */
import { useEffect, useRef } from "react";
import { api } from "@/lib/api/client";
import { getSocket } from "@/lib/socket";
import { mapSessionUser, useAuthStore } from "@/lib/store/auth";
import { usePlatformScope } from "@/lib/platform-scope";

export const INSTITUTION_EVENT = "institution:changed";

/** Tell this tab an institution changed (pages listening reload). */
export function announceInstitutionChange(schoolId) {
    if (typeof window !== "undefined")
        window.dispatchEvent(new CustomEvent(INSTITUTION_EVENT, { detail: { school_id: schoolId ?? null } }));
}

async function refreshTenantUser(schoolId) {
    const { user } = useAuthStore.getState();
    if (!user || user.userType !== "TENANT" || String(user.schoolId) !== String(schoolId))
        return;
    try {
        const data = await api.get("/auth/me");
        if (data?.user)
            useAuthStore.setState((state) => ({ user: state.user ? { ...state.user, ...mapSessionUser(data.user) } : state.user }));
    }
    catch {
        // Not critical: the next sign-in shows the new details.
    }
}

async function refreshScopedTenant(schoolId) {
    const { tenant, setTenant } = usePlatformScope.getState();
    if (!tenant || String(tenant.school_id) !== String(schoolId))
        return;
    try {
        const row = await api.get(`/platform/institutions/${schoolId}`);
        setTenant({ ...tenant, name: row.name, code: row.code, status: row.status });
    }
    catch {
        // Keep the current label.
    }
}

/** Mounted once in the app shell. */
export function useInstitutionLiveUpdates() {
    const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
    useEffect(() => {
        if (!isAuthenticated)
            return undefined;
        const socket = getSocket();
        const onInstitution = (payload) => {
            const schoolId = payload?.school_id;
            if (!schoolId)
                return;
            refreshTenantUser(schoolId);
            refreshScopedTenant(schoolId);
            announceInstitutionChange(schoolId);
        };
        const onBranding = (payload) => announceInstitutionChange(payload?.school_id ?? null);
        socket.on("institution:updated", onInstitution);
        socket.on("branding:updated", onBranding);
        return () => {
            socket.off("institution:updated", onInstitution);
            socket.off("branding:updated", onBranding);
        };
    }, [isAuthenticated]);
}

/**
 * Run `reload` when the given institution changes (any tab, any user). With no
 * schoolId, reloads on any institution change.
 */
export function useInstitutionChanged(schoolId, reload) {
    const ref = useRef(reload);
    ref.current = reload;
    useEffect(() => {
        const handler = (event) => {
            const changed = event.detail?.school_id;
            if (schoolId == null || changed == null || String(changed) === String(schoolId))
                ref.current();
        };
        window.addEventListener(INSTITUTION_EVENT, handler);
        return () => window.removeEventListener(INSTITUTION_EVENT, handler);
    }, [schoolId]);
}
