import { Link, useLocation } from "react-router-dom";
import { DatabaseBackup } from "lucide-react";
import { useI18n } from "@/components/providers/i18n-provider";
import { useAuthStore } from "@/lib/store/auth";
import { formatBytes, isPlatformAdmin, useBackupStore } from "@/lib/backups";

/** Reminds platform administrators, on every page, of backups waiting to be downloaded. */
export function BackupBanner() {
    const { tr } = useI18n();
    const user = useAuthStore((state) => state.user);
    const waiting = useBackupStore((state) => state.waiting);
    const { pathname } = useLocation();
    if (!isPlatformAdmin(user) || waiting.length === 0 || pathname.startsWith("/platform/backups"))
        return null;
    const total = waiting.reduce((sum, item) => sum + (item.size_bytes || 0), 0);
    return (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-sky-200 bg-sky-50 px-4 py-2 text-sm text-sky-900" role="status">
            <span className="flex items-center gap-2">
                <DatabaseBackup className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                    <strong>{waiting.length}</strong> {waiting.length === 1 ? tr("database backup is ready to download") : tr("database backups are ready to download")}
                    {" "}({formatBytes(total)}). {tr("They stay on the server until you download them and mark them as downloaded.")}
                </span>
            </span>
            <Link to="/platform/backups" className="rounded-md bg-sky-600 px-3 py-1 text-xs font-medium text-white hover:bg-sky-500">
                {tr("Open backups")}
            </Link>
        </div>
    );
}
