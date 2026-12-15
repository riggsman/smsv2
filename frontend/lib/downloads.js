/**
 * Download policy shared by every download button.
 *
 * The platform turns downloads off for a tenant whose subscription lapsed
 * (authorization.subscription.allow_downloads). Buttons read this to disable
 * themselves; the server enforces the same rule and answers
 * TENANT_DOWNLOADS_DISABLED if a request still gets through.
 */
import { ApiError } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { tx } from "@/lib/i18n/translate";

export function useDownloadsAllowed() {
    return useAuthStore((state) => state.authorization?.subscription?.allow_downloads !== false);
}

export function isDownloadBlocked(error) {
    return error instanceof ApiError && error.code === "TENANT_DOWNLOADS_DISABLED";
}

export function downloadsDisabledMessage() {
    return tx("common.downloads-are-disabled-until-the-school-renews-its-subscription");
}
