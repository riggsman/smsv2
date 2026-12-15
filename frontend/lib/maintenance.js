/**
 * Platform maintenance state shared by the whole app.
 *
 * Sources, so the screen appears and disappears without a refresh:
 * - GET /maintenance (public) on load and on a timer;
 * - the "maintenance:updated" Socket.IO event for signed-in users;
 * - any API call answered with 503 MAINTENANCE_MODE (see lib/api/client.js).
 */
import { useEffect } from "react";
import { create } from "zustand";
import { useAuthStore } from "@/lib/store/auth";
import { getSocket } from "@/lib/socket";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
export const MAINTENANCE_CODE = "MAINTENANCE_MODE";
const POLL_MS = 60_000;
const POLL_WHILE_ON_MS = 20_000;

export const useMaintenanceStore = create((set) => ({
    enabled: false,
    message: "",
    checked: false,
    setState: (enabled, message) => set((state) => ({
        enabled: Boolean(enabled),
        message: message ?? state.message,
        checked: true,
    })),
}));

/** Called by the API client when the server refuses a request for maintenance. */
export function reportMaintenance(message) {
    useMaintenanceStore.getState().setState(true, message || "");
}

export async function refreshMaintenance() {
    try {
        const res = await fetch(`${API_URL}/maintenance`, { cache: "no-store" });
        if (!res.ok)
            return;
        const body = await res.json();
        useMaintenanceStore.getState().setState(body.enabled, body.message || "");
    }
    catch {
        // Offline or server down: keep the last known state.
    }
}

export function isPlatformAdmin(user) {
    return user?.userType === "PLATFORM" && user?.role === "SUPER_ADMIN";
}

/** Keeps the store current. Mount once, near the root. */
export function useMaintenanceWatcher() {
    const enabled = useMaintenanceStore((state) => state.enabled);
    const isAuthenticated = useAuthStore((state) => state.isAuthenticated);

    useEffect(() => {
        refreshMaintenance();
        const timer = setInterval(refreshMaintenance, enabled ? POLL_WHILE_ON_MS : POLL_MS);
        const onFocus = () => refreshMaintenance();
        window.addEventListener("focus", onFocus);
        return () => {
            clearInterval(timer);
            window.removeEventListener("focus", onFocus);
        };
    }, [enabled]);

    useEffect(() => {
        if (!isAuthenticated)
            return undefined;
        const socket = getSocket();
        const onPush = (payload) => useMaintenanceStore.getState().setState(payload?.enabled, payload?.message || "");
        socket.on("maintenance:updated", onPush);
        return () => socket.off("maintenance:updated", onPush);
    }, [isAuthenticated]);
}
