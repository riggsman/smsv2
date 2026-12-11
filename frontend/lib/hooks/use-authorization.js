import { useCallback, useEffect } from "react";
import { api } from "@/lib/api/client";
import { useAuthStore, } from "@/lib/store/auth";
const REFRESH_INTERVAL_MS = 5 * 60 * 1000;
export function useAuthorization() {
    const accessToken = useAuthStore((state) => state.accessToken);
    const userId = useAuthStore((state) => state.user?.id);
    const schoolId = useAuthStore((state) => state.user?.activeInstitutionId);
    const setAuthorization = useAuthStore((state) => state.setAuthorization);
    const refresh = useCallback(async () => {
        if (!accessToken || !userId)
            return;
        try {
            const payload = await api.get("/auth/authorization");
            setAuthorization(payload);
        }
        catch {
            setAuthorization(null);
        }
    }, [accessToken, userId, setAuthorization]);
    useEffect(() => {
        if (!accessToken || !userId) {
            setAuthorization(null);
            return;
        }
        refresh();
        const onFocus = () => {
            if (document.visibilityState === "visible")
                refresh();
        };
        const onRefreshRequest = () => refresh();
        const interval = window.setInterval(refresh, REFRESH_INTERVAL_MS);
        window.addEventListener("focus", onFocus);
        document.addEventListener("visibilitychange", onFocus);
        window.addEventListener("authorization:refresh", onRefreshRequest);
        return () => {
            window.clearInterval(interval);
            window.removeEventListener("focus", onFocus);
            document.removeEventListener("visibilitychange", onFocus);
            window.removeEventListener("authorization:refresh", onRefreshRequest);
        };
    }, [accessToken, userId, schoolId, refresh, setAuthorization]);
    return { refresh };
}
export function requestAuthorizationRefresh() {
    if (typeof window !== "undefined") {
        window.dispatchEvent(new Event("authorization:refresh"));
    }
}
