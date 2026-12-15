/**
 * Database restore (platform administrators): upload or pick a backup, follow the
 * server's progress, show the result.
 *
 * The server answers GET /platform/backups/restore/status from memory, so it keeps
 * working while every other call is refused during the restore. Progress also
 * arrives over Socket.IO ("restore:updated"); polling covers a missed push.
 */
import { create } from "zustand";
import { api, apiUrl } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { scopeHeaders } from "@/lib/platform-scope";
import { getSocket } from "@/lib/socket";

const STATUS = "/platform/backups/restore/status";
const POLL_MS = 1000;

export const useRestoreStore = create((set, get) => ({
    status: null, // server status: {state, steps, summary, error, message, ...}
    upload: null, // {loaded, total} while a file is being sent
    error: null,
    polling: false,
    set: (patch) => set(patch),
    reset: () => set({ upload: null, error: null }),
    get,
}));

let pollTimer = null;
let socketBound = false;

export async function refreshRestoreStatus() {
    try {
        const status = await api.get(STATUS);
        useRestoreStore.setState({ status });
        return status;
    }
    catch {
        return useRestoreStore.getState().status;
    }
}

function schedulePoll() {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(async () => {
        const status = await refreshRestoreStatus();
        if (status?.state === "running")
            schedulePoll();
        else
            useRestoreStore.setState({ polling: false });
    }, POLL_MS);
    useRestoreStore.setState({ polling: true });
}

export function watchRestore() {
    if (!socketBound) {
        socketBound = true;
        try {
            getSocket().on("restore:updated", (status) => {
                useRestoreStore.setState({ status });
                if (status?.state === "running" && !useRestoreStore.getState().polling)
                    schedulePoll();
            });
        }
        catch {
            // no socket: polling only
        }
    }
    refreshRestoreStatus().then((status) => {
        if (status?.state === "running")
            schedulePoll();
    });
}

export function stopWatchingRestore() {
    clearTimeout(pollTimer);
    useRestoreStore.setState({ polling: false });
}

function messageOf(body, fallback) {
    const error = body?.error?.message || body?.detail;
    if (typeof error === "string")
        return error;
    if (Array.isArray(error))
        return error.map((item) => item.msg).join(", ");
    return fallback;
}

/** Upload a .dump file and start restoring it. Resolves with the server status. */
export function restoreFromFile(file, reason) {
    return new Promise((resolve, reject) => {
        const form = new FormData();
        form.append("file", file, file.name);
        form.append("confirm", "RESTORE");
        if (reason)
            form.append("reason", reason);
        const xhr = new XMLHttpRequest();
        xhr.open("POST", apiUrl("/platform/backups/restore"));
        const token = useAuthStore.getState().accessToken;
        if (token)
            xhr.setRequestHeader("Authorization", `Bearer ${token}`);
        Object.entries(scopeHeaders() || {}).forEach(([key, value]) => xhr.setRequestHeader(key, value));
        useRestoreStore.setState({ upload: { loaded: 0, total: file.size }, error: null });
        xhr.upload.onprogress = (event) => {
            useRestoreStore.setState({ upload: { loaded: event.loaded, total: event.lengthComputable ? event.total : file.size } });
        };
        xhr.onerror = () => {
            useRestoreStore.setState({ upload: null });
            reject(new Error("The upload failed. Check the connection and try again."));
        };
        xhr.onload = () => {
            useRestoreStore.setState({ upload: null });
            let body = null;
            try {
                body = JSON.parse(xhr.responseText);
            }
            catch {
                body = null;
            }
            if (xhr.status === 202) {
                useRestoreStore.setState({ status: body });
                schedulePoll();
                resolve(body);
                return;
            }
            if (xhr.status === 413)
                reject(new Error(messageOf(body, "The file is too large for the server.")));
            else
                reject(new Error(messageOf(body, `The restore could not start (HTTP ${xhr.status}).`)));
        };
        xhr.send(form);
    });
}

/** Restore a backup that is waiting on the server. */
export async function restoreFromBackup(backup, reason) {
    useRestoreStore.setState({ error: null });
    const status = await api.post(`/platform/backups/${backup.id}/restore`, { confirm: "RESTORE", reason: reason || null });
    useRestoreStore.setState({ status });
    schedulePoll();
    return status;
}
