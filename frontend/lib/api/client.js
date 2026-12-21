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
    const { branchHeaders } = await import("@/lib/branch");
    return { ...branchHeaders(), ...scopeHeaders() };
}
async function noteMaintenance(status, body) {
    if (status !== 503 || body?.error?.code !== "MAINTENANCE_MODE")
        return;
    const { reportMaintenance } = await import("@/lib/maintenance");
    reportMaintenance(toMessage(body.error?.message));
}
const SESSION_FREE_PATHS = ["/auth/login", "/auth/refresh", "/auth/register"];
let renewal = null;
async function authStore() {
    return (await import("@/lib/store/auth")).useAuthStore;
}
/** Swap an expired access token for a new one. One renewal at a time; false when it fails. */
function renewSession() {
    if (renewal)
        return renewal;
    renewal = (async () => {
        const store = await authStore();
        const { refreshToken, user, setSession } = store.getState();
        if (!refreshToken)
            return false;
        try {
            const res = await fetch(`${API_URL}/auth/refresh`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ refresh_token: refreshToken }),
            });
            if (!res.ok)
                return false;
            const body = await res.json();
            if (!body?.access_token)
                return false;
            setSession(body.access_token, body.refresh_token || refreshToken, user);
            document.cookie = `access_token=${body.access_token}; path=/; max-age=86400; sameSite=lax`;
            return true;
        }
        catch {
            return false;
        }
    })();
    renewal.finally(() => { renewal = null; });
    return renewal;
}
/** The session cannot be renewed: sign out and go to the login page instead of showing empty pages. */
async function endSession() {
    const store = await authStore();
    store.getState().clearSession();
    document.cookie = "access_token=; path=/; max-age=0; sameSite=lax";
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login"))
        window.location.replace("/login");
}
/** fetch with the session token; on 401 renew the session once and retry. */
async function sessionFetch(input, init, baseHeaders) {
    const path = input.toString().replace(API_URL, "");
    const send = async () => {
        const { accessToken } = (await authStore()).getState();
        const headers = { ...baseHeaders };
        if (accessToken)
            headers["Authorization"] = `Bearer ${accessToken}`;
        Object.assign(headers, await tenantScopeHeaders(), init?.headers || {});
        return { res: await fetch(`${API_URL}${path}`, { ...init, headers }), hadToken: Boolean(accessToken) };
    };
    let { res, hadToken } = await send();
    if (res.status === 401 && hadToken && !SESSION_FREE_PATHS.some((free) => path.startsWith(free))) {
        if (await renewSession())
            ({ res } = await send());
        if (res.status === 401)
            await endSession();
    }
    return res;
}
async function request(input, init) {
    const baseHeaders = init?.body instanceof FormData
        ? { ...(init?.headers || {}) }
        : {
            "Content-Type": "application/json",
            ...(init?.headers || {}),
        };
    const res = await sessionFetch(input, init, baseHeaders);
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
    const res = await sessionFetch(path, init, { ...(init?.headers || {}) });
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
