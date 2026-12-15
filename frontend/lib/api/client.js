const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
function toMessage(value) {
    if (typeof value === "string")
        return value;
    if (Array.isArray(value))
        return value.map(toMessage).filter(Boolean).join("; ");
    if (value && typeof value === "object") {
        const item = value;
        if (typeof item.msg === "string") {
            const location = Array.isArray(item.loc) ? `.${item.loc.filter((part) => part !== "body").join(".")}` : "";
            return `${item.msg}${location}`;
        }
        if (typeof item.message === "string")
            return item.message;
        try {
            return JSON.stringify(value);
        }
        catch {
            return String(value);
        }
    }
    return value == null ? "" : String(value);
}
class ApiError extends Error {
    status;
    code;
    message;
    details;
    constructor(status, code, message, details) {
        super(message);
        this.status = status;
        this.code = code;
        this.message = message;
        this.details = details;
        this.name = "ApiError";
    }
}
/** X-Tenant-Scope while a platform administrator works inside one tenant. */
async function tenantScopeHeaders() {
    const { scopeHeaders } = await import("@/lib/platform-scope");
    return scopeHeaders();
}
async function noteMaintenance(status, body) {
    if (status !== 503 || body?.error?.code !== "MAINTENANCE_MODE")
        return;
    const { reportMaintenance } = await import("@/lib/maintenance");
    reportMaintenance(toMessage(body.error?.message));
}
async function request(input, init) {
    const { accessToken } = (await import("@/lib/store/auth")).useAuthStore.getState();
    const headers = init?.body instanceof FormData
        ? { ...(init?.headers || {}) }
        : {
            "Content-Type": "application/json",
            ...(init?.headers || {}),
        };
    if (accessToken) {
        headers["Authorization"] = `Bearer ${accessToken}`;
    }
    Object.assign(headers, await tenantScopeHeaders(), init?.headers || {});
    const res = await fetch(`${API_URL}${input.toString().replace(API_URL, "")}`, {
        ...init,
        headers,
    });
    if (!res.ok) {
        const body = (await res.json().catch(() => null)) || {};
        await noteMaintenance(res.status, body);
        const message = toMessage(body.error?.message) || toMessage(body.detail);
        throw new ApiError(res.status, body.error?.code || "REQUEST_FAILED", message || `Request failed with status ${res.status}`, body.error?.details ?? body.detail);
    }
    if (res.status === 204) {
        return undefined;
    }
    return (await res.json());
}
async function fetchBlob(path, init) {
    const { accessToken } = (await import("@/lib/store/auth")).useAuthStore.getState();
    const headers = { ...(init?.headers || {}) };
    if (accessToken)
        headers.Authorization = `Bearer ${accessToken}`;
    Object.assign(headers, await tenantScopeHeaders(), init?.headers || {});
    const res = await fetch(`${API_URL}${path.toString().replace(API_URL, "")}`, { ...init, headers });
    if (!res.ok) {
        const body = (await res.json().catch(() => null)) || {};
        await noteMaintenance(res.status, body);
        throw new Error(toMessage(body.error?.message) || toMessage(body.detail) || "Download failed");
    }
    return res.blob();
}
function saveBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
}
/** Absolute address of an API path (for <img src> of public endpoints). */
export function apiUrl(path) {
    if (!path)
        return null;
    const origin = API_URL.replace(/\/api\/v1\/?$/, "");
    return path.startsWith("/api/") ? `${origin}${path}` : `${API_URL}${path}`;
}
export const api = {
    get: (path, init) => request(path, { ...init, method: "GET" }),
    /** PUT a FormData body (file uploads). */
    uploadPut: (path, body, init) => request(path, { ...init, method: "PUT", body }),
    /** POST JSON and save the file the server streams back (nothing is kept server-side). */
    downloadPost: async (path, body, filename) => {
        const blob = await fetchBlob(path, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        saveBlob(blob, filename);
    },
    post: (path, body, init) => request(path, { ...init, method: "POST", body: body ? JSON.stringify(body) : undefined }),
    upload: (path, body, init) => request(path, { ...init, method: "POST", body }),
    download: async (path, filename) => {
        const blob = await fetchBlob(path);
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        URL.revokeObjectURL(url);
    },
    open: async (path) => {
        const blob = await fetchBlob(path);
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.target = "_blank";
        anchor.rel = "noopener";
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    },
    put: (path, body, init) => request(path, { ...init, method: "PUT", body: body ? JSON.stringify(body) : undefined }),
    patch: (path, body, init) => request(path, { ...init, method: "PATCH", body: body ? JSON.stringify(body) : undefined }),
    delete: (path, init) => request(path, { ...init, method: "DELETE" }),
};
export { ApiError };
