/**
 * Logo shown across the app.
 *
 * Tenant users see their institution's logo, or the platform logo when the
 * institution has none. Platform users and signed-out pages see the platform
 * logo. A change is picked up without reloading the page: the server pushes
 * "branding:updated" over Socket.IO, and the tab that uploaded fires a window
 * event straight away.
 */
import { useEffect, useState } from "react";
import { api, apiUrl } from "@/lib/api/client";
import { getSocket } from "@/lib/socket";
import { useAuthStore } from "@/lib/store/auth";

export const BRANDING_EVENT = "branding:changed";

/** Call after an upload or removal so every component in this tab refreshes. */
export function announceBrandingChange() {
    if (typeof window !== "undefined")
        window.dispatchEvent(new Event(BRANDING_EVENT));
}

async function fetchBranding(schoolId) {
    const path = schoolId ? `/branding/schools/${schoolId}` : "/branding/platform";
    try {
        return await api.get(path);
    }
    catch {
        return null;
    }
}

export function useBranding() {
    const user = useAuthStore((state) => state.user);
    const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
    const schoolId = user?.userType === "TENANT" ? user?.schoolId : null;
    const [branding, setBranding] = useState(null);

    useEffect(() => {
        let active = true;
        const load = () => fetchBranding(schoolId).then((data) => {
            if (active)
                setBranding(data);
        });
        load();
        window.addEventListener(BRANDING_EVENT, load);
        let socket = null;
        const onPush = (payload) => {
            // The platform logo is everyone's fallback; a school change only concerns that school.
            if (!payload || payload.scope === "platform" || String(payload.school_id) === String(schoolId))
                load();
        };
        if (isAuthenticated) {
            socket = getSocket();
            socket.on("branding:updated", onPush);
        }
        return () => {
            active = false;
            window.removeEventListener(BRANDING_EVENT, load);
            if (socket)
                socket.off("branding:updated", onPush);
        };
    }, [schoolId, isAuthenticated]);

    return {
        logoUrl: apiUrl(branding?.logo_url) || null,
        hasOwnLogo: Boolean(branding?.has_own_logo),
        usesPlatformLogo: Boolean(branding?.uses_platform_logo),
        hasLogo: Boolean(branding?.logo_url),
        version: branding?.version || null,
    };
}

/** Read a File as a data URI (used by the registration form). */
export function fileToDataUri(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(file);
    });
}

export const LOGO_TYPES = "image/png,image/jpeg,image/webp";
export const LOGO_MAX_BYTES = 1000000;

/** Client-side check matching the server rules; returns an error message or null. */
export function logoFileError(file) {
    if (!file)
        return "Choose an image file";
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type))
        return "The logo must be a PNG, JPEG or WebP image";
    if (file.size > LOGO_MAX_BYTES)
        return "The logo must be 1 MB or smaller";
    return null;
}
