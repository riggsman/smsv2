/**
 * Database backups for platform administrators.
 *
 * The store holds the backups waiting for download so the app shell can show
 * a reminder on any page. It is refreshed on sign-in, on window focus, and when
 * the server pushes "backup:updated".
 */
import { useEffect } from "react";
import { create } from "zustand";
import { api } from "@/lib/api/client";
import { getSocket } from "@/lib/socket";
import { useAuthStore } from "@/lib/store/auth";

export const BACKUP_EVENT = "backup:changed";

export const useBackupStore = create((set) => ({
    waiting: [],
    loaded: false,
    setWaiting: (waiting) => set({ waiting, loaded: true }),
}));

export function isPlatformAdmin(user) {
    return user?.userType === "PLATFORM" && user?.role === "SUPER_ADMIN";
}

export async function refreshWaitingBackups() {
    try {
        const data = await api.get("/platform/backups?limit=1");
        useBackupStore.getState().setWaiting(data?.waiting || []);
        return data;
    }
    catch {
        return null;
    }
}

/** Save a backup file on this computer. */
export async function downloadBackup(backup) {
    await api.download(`/platform/backups/${backup.id}/download`, backup.filename || `backup-${backup.id}.dump`);
}

/** Tell the server the file is safely downloaded: it is deleted there. */
export async function confirmBackupDownloaded(backup) {
    const result = await api.post(`/platform/backups/${backup.id}/downloaded`);
    await refreshWaitingBackups();
    return result;
}

export function formatBytes(size) {
    if (size == null)
        return "—";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let value = Number(size);
    let unit = 0;
    while (value >= 1024 && unit < units.length - 1) {
        value /= 1024;
        unit += 1;
    }
    return `${unit === 0 ? value : value.toFixed(1)} ${units[unit]}`;
}

/** Mounted once in the app shell: keeps the waiting list current for platform administrators. */
export function useBackupWatcher() {
    const user = useAuthStore((state) => state.user);
    const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
    const admin = isAuthenticated && isPlatformAdmin(user);

    useEffect(() => {
        if (!admin)
            return undefined;
        refreshWaitingBackups();
        const onFocus = () => refreshWaitingBackups();
        window.addEventListener("focus", onFocus);
        const socket = getSocket();
        const onPush = (payload) => {
            refreshWaitingBackups();
            window.dispatchEvent(new CustomEvent(BACKUP_EVENT, { detail: payload }));
        };
        socket.on("backup:updated", onPush);
        return () => {
            window.removeEventListener("focus", onFocus);
            socket.off("backup:updated", onPush);
        };
    }, [admin]);
}
