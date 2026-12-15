/**
 * The tenant a platform administrator is working in, if any.
 *
 * With no tenant selected the administrator works platform-wide. With one
 * selected, every request carries X-Tenant-Scope (see lib/api/client.js); the
 * server then accepts changes for that tenant only and refuses platform-wide
 * changes until the scope is left. Kept per browser tab.
 */
import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import { useAuthStore } from "@/lib/store/auth";

export const SCOPE_HEADER = "X-Tenant-Scope";

// Pages that change every tenant; read-only while a tenant is selected.
export const PLATFORM_WIDE_PATHS = [
    "/platform/configuration",
    "/platform/modules",
    "/platform/permissions",
    "/platform/roles",
    "/platform/institution-types",
    "/platform/class-sections",
    "/platform/class-forms",
    "/platform/academic-calendar",
    "/platform/invitations",
];

export function isPlatformWidePath(pathname) {
    return PLATFORM_WIDE_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

export const usePlatformScope = create()(persist((set) => ({
    tenant: null,
    setTenant: (tenant) => set({ tenant }),
}), {
    name: "edusphere-platform-scope",
    storage: createJSONStorage(() => sessionStorage),
}));

function isPlatformAdmin() {
    const user = useAuthStore.getState().user;
    return user?.userType === "PLATFORM" && user?.role === "SUPER_ADMIN";
}

/** Header to add to an API request, or {} when working platform-wide. */
export function scopeHeaders() {
    const tenant = usePlatformScope.getState().tenant;
    return tenant && isPlatformAdmin() ? { [SCOPE_HEADER]: String(tenant.school_id) } : {};
}

export async function enterTenantScope(schoolId) {
    const { api } = await import("@/lib/api/client");
    const tenant = await api.post("/platform/scope/enter", { school_id: Number(schoolId) });
    usePlatformScope.getState().setTenant(tenant);
    return tenant;
}

export async function exitTenantScope() {
    const tenant = usePlatformScope.getState().tenant;
    if (!tenant)
        return;
    try {
        const { api } = await import("@/lib/api/client");
        await api.post("/platform/scope/exit", { school_id: tenant.school_id });
    }
    finally {
        usePlatformScope.getState().setTenant(null);
    }
}

// Signing out (or another user signing in) always ends the scope.
useAuthStore.subscribe((state, previous) => {
    const signedOut = previous?.isAuthenticated && !state.isAuthenticated;
    const otherUser = previous?.user?.id && state.user?.id && previous.user.id !== state.user.id;
    if (signedOut || otherUser)
        usePlatformScope.getState().setTenant(null);
});

/** Is the given institution the one being worked on? */
export function useInScope(schoolId) {
    const tenant = usePlatformScope((state) => state.tenant);
    return Boolean(tenant) && String(tenant.school_id) === String(schoolId);
}
