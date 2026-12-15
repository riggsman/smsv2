/**
 * Database backups (platform administrators).
 *
 * "Back up now": the server prepares a pg_dump, this browser downloads it as
 * soon as it is ready, confirms, and the server deletes its copy.
 * Scheduled backups run even when nobody is signed in; they wait on the server
 * until an administrator downloads them and marks them as downloaded.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { BellRing, CalendarClock, CheckCircle2, DatabaseBackup, Download, HardDrive, Loader2, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { Button } from "@/components/ui/button";
import { Pagination, usePagination } from "@/components/ui/pagination";
import { Field, Notice, TIMEZONES, Toggle, inputClass } from "@/components/institution/profile-kit";
import {
    BACKUP_EVENT,
    confirmBackupDownloaded,
    downloadBackup,
    formatBytes,
    refreshWaitingBackups,
} from "@/lib/backups";
import { confirmDialog } from "@/lib/dialog";
import { RestorePanel, confirmAndRestoreBackup } from "@/components/backups/restore-panel";
import { useRestoreStore } from "@/lib/restore";

const STATUS_STYLES = {
    PENDING: "bg-slate-100 text-slate-600 ring-slate-500/20",
    RUNNING: "bg-sky-50 text-sky-700 ring-sky-600/20",
    READY: "bg-amber-50 text-amber-700 ring-amber-600/20",
    DOWNLOADED: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
    FAILED: "bg-red-50 text-red-700 ring-red-600/20",
    EXPIRED: "bg-slate-100 text-slate-500 ring-slate-500/20",
    DISCARDED: "bg-slate-100 text-slate-500 ring-slate-500/20",
};
const STATUS_LABELS = {
    PENDING: "Queued",
    RUNNING: "Preparing",
    READY: "Waiting for download",
    DOWNLOADED: "Downloaded",
    FAILED: "Failed",
    EXPIRED: "Expired",
    DISCARDED: "Discarded",
};
const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const th = "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-slate-500";
const td = "px-4 py-3 align-middle";

function StatusPill({ status }) {
    const { tr } = useI18n();
    return (
        <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_STYLES[status] || STATUS_STYLES.PENDING}`}>
            {tr(STATUS_LABELS[status] || status)}
        </span>
    );
}

function Stat({ icon: Icon, label, value, hint }) {
    return (
        <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Icon className="h-5 w-5" aria-hidden="true" />
            </span>
            <div className="min-w-0">
                <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
                <div className="truncate text-lg font-bold text-slate-900">{value}</div>
                {hint ? <div className="truncate text-xs text-slate-500">{hint}</div> : null}
            </div>
        </div>
    );
}

function useDateFormat() {
    const { language } = useI18n();
    const locale = language === "FR" ? "fr-FR" : "en-GB";
    return (value) => (value ? new Date(value).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" }) : "—");
}

const EMPTY_SCHEDULE = { enabled: false, frequency: "DAILY", time_of_day: "02:00", weekday: 0, day_of_month: 1, timezone: "Africa/Douala", keep_count: 3 };

export default function PlatformBackupsPage() {
    const { tr } = useI18n();
    const formatDate = useDateFormat();
    const [data, setData] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    // On-demand backup in progress in this browser: {id, phase: preparing|downloading|done|failed}
    const [job, setJob] = useState(null);
    const [busyId, setBusyId] = useState(null);
    const [downloadedHere, setDownloadedHere] = useState({});
    const [schedule, setSchedule] = useState(EMPTY_SCHEDULE);
    const [savingSchedule, setSavingSchedule] = useState(false);
    const pollRef = useRef(null);

    const load = useCallback(async () => {
        try {
            const result = await api.get("/platform/backups?limit=200");
            setData(result);
            setSchedule((current) => (current.__dirty ? current : { ...EMPTY_SCHEDULE, ...result.schedule }));
            setError(null);
            refreshWaitingBackups();
            return result;
        }
        catch (e) {
            setError(e.message || tr("Unable to load backups"));
            return null;
        }
    }, [tr]);

    useEffect(() => {
        load();
        const onPush = () => load();
        window.addEventListener(BACKUP_EVENT, onPush);
        return () => {
            window.removeEventListener(BACKUP_EVENT, onPush);
            if (pollRef.current)
                clearTimeout(pollRef.current);
        };
    }, [load]);

    // --- Back up now: prepare, download here, confirm (server deletes its copy) ---------
    const finishManual = async (backup) => {
        setJob({ id: backup.id, phase: "downloading" });
        try {
            await downloadBackup(backup);
            await confirmBackupDownloaded(backup);
            setJob({ id: backup.id, phase: "done", backup });
            setMessage(`${backup.filename} ${tr("downloaded. The server copy was deleted.")}`);
        }
        catch (e) {
            setJob({ id: backup.id, phase: "failed" });
            setError(`${e.message || tr("The download failed")}. ${tr("The backup is kept below so you can try again.")}`);
        }
        await load();
    };

    const poll = async (id) => {
        try {
            const backup = await api.get(`/platform/backups/${id}`);
            if (backup.status === "READY")
                return finishManual(backup);
            if (backup.status === "FAILED") {
                setJob({ id, phase: "failed" });
                setError(`${tr("The backup failed")}: ${backup.error || ""}`);
                await load();
                return;
            }
        }
        catch {
            // keep polling: a transient error must not lose the backup
        }
        pollRef.current = setTimeout(() => poll(id), 1500);
    };

    const backupNow = async () => {
        setError(null);
        setMessage(null);
        try {
            const backup = await api.post("/platform/backups");
            setJob({ id: backup.id, phase: "preparing", startedAt: Date.now() });
            poll(backup.id);
        }
        catch (e) {
            setError(e.message || tr("Unable to start the backup"));
        }
    };

    // --- Waiting backups -------------------------------------------------------------------
    const download = async (backup) => {
        setBusyId(backup.id);
        setError(null);
        try {
            await downloadBackup(backup);
            setDownloadedHere((current) => ({ ...current, [backup.id]: true }));
            setMessage(`${backup.filename} ${tr("downloaded. Check the file, then mark it as downloaded to delete it from the server.")}`);
            await load();
        }
        catch (e) {
            setError(e.message || tr("The download failed"));
        }
        finally {
            setBusyId(null);
        }
    };

    const markDownloaded = async (backup) => {
        const confirmed = await confirmDialog({
            title: "Delete this backup from the server?",
            message: "Make sure the downloaded file is complete before you continue. The server copy cannot be recovered.",
            details: [`${backup.filename} · ${formatBytes(backup.size_bytes)}`],
            tone: "danger",
            confirmLabel: "Delete from server",
        });
        if (!confirmed)
            return;
        setBusyId(backup.id);
        setError(null);
        try {
            await confirmBackupDownloaded(backup);
            setMessage(`${backup.filename} ${tr("was deleted from the server.")}`);
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to update the backup"));
        }
        finally {
            setBusyId(null);
        }
    };

    const discard = async (backup) => {
        const confirmed = await confirmDialog({
            title: "Delete without downloading?",
            message: "This backup has not been downloaded. Once deleted from the server it cannot be recovered.",
            details: [`${backup.filename} · ${formatBytes(backup.size_bytes)}`],
            tone: "danger",
            confirmLabel: "Delete backup",
        });
        if (!confirmed)
            return;
        setBusyId(backup.id);
        try {
            await api.delete(`/platform/backups/${backup.id}`);
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to delete the backup"));
        }
        finally {
            setBusyId(null);
        }
    };

    // --- Schedule ----------------------------------------------------------------------------
    const setField = (key, value) => setSchedule((current) => ({ ...current, [key]: value, __dirty: true }));
    const saveSchedule = async (event) => {
        event.preventDefault();
        setSavingSchedule(true);
        setError(null);
        try {
            const { __dirty, next_run_at, last_run_at, ...body } = schedule;
            const saved = await api.put("/platform/backups/schedule", {
                ...body,
                weekday: Number(body.weekday),
                day_of_month: Number(body.day_of_month),
                keep_count: Number(body.keep_count),
            });
            setSchedule({ ...EMPTY_SCHEDULE, ...saved });
            setMessage(saved.enabled ? tr("Backup schedule saved.") : tr("Scheduled backups are turned off."));
            await load();
        }
        catch (e) {
            setError(e.message || tr("Unable to save the schedule"));
        }
        finally {
            setSavingSchedule(false);
        }
    };

    // Refresh by itself when the scheduled time passes and while a backup is being
    // prepared, so "Last run" and the waiting list update without reloading.
    const nextRunAt = data?.schedule?.enabled ? data.schedule.next_run_at : null;
    const anyRunning = (data?.items || []).some((item) => item.status === "PENDING" || item.status === "RUNNING");
    useEffect(() => {
        if (anyRunning) {
            const timer = setTimeout(load, 3000);
            return () => clearTimeout(timer);
        }
        if (!nextRunAt)
            return undefined;
        const wait = new Date(nextRunAt).getTime() - Date.now() + 5000;
        if (wait > 6 * 60 * 60 * 1000)
            return undefined; // far away: the push notification or a later visit covers it
        const timer = setTimeout(load, wait > 0 ? wait : 15000); // overdue: check every 15s until the run shows up
        return () => clearTimeout(timer);
    }, [nextRunAt, anyRunning, load, data]);

    const restoring = useRestoreStore((state) => state.status?.state === "running");
    const items = data?.items || [];
    const waiting = data?.waiting || [];
    const history = usePagination(items, 10);
    const running = items.some((item) => item.status === "PENDING" || item.status === "RUNNING");
    const working = job && (job.phase === "preparing" || job.phase === "downloading");
    const lastDone = items.find((item) => item.completed_at && item.status !== "FAILED");

    return (
        <div className="mx-auto max-w-7xl space-y-6 pb-8">
            <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex items-start gap-4">
                    <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700">
                        <DatabaseBackup className="h-6 w-6" aria-hidden="true" />
                    </span>
                    <div>
                        <div className="text-xs font-semibold uppercase tracking-widest text-slate-500">{tr("Platform administration")}</div>
                        <h1 className="text-2xl font-bold tracking-tight text-slate-900">{tr("Database backups")}</h1>
                        <p className="mt-1 max-w-2xl text-sm text-slate-600">
                            {tr("Copies of the whole database. A backup is deleted from the server once it is downloaded, to save space.")}
                        </p>
                    </div>
                </div>
                <Button type="button" variant="outline" size="sm" onClick={load}>
                    <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />{tr("Refresh")}
                </Button>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat icon={Download} label={tr("Waiting for download")} value={waiting.length} hint={waiting.length ? formatBytes(waiting.reduce((s, i) => s + (i.size_bytes || 0), 0)) : null} />
                <Stat icon={CheckCircle2} label={tr("Last backup")} value={lastDone ? formatDate(lastDone.completed_at) : "—"} hint={lastDone ? formatBytes(lastDone.size_bytes) : null} />
                <Stat icon={CalendarClock} label={tr("Next scheduled backup")} value={data?.schedule?.enabled ? formatDate(data.schedule.next_run_at) : tr("Off")} />
                <Stat icon={HardDrive} label={tr("Free space on the server")} value={formatBytes(data?.disk?.free_bytes)} hint={data?.disk?.total_bytes ? `${tr("of")} ${formatBytes(data.disk.total_bytes)}` : null} />
            </div>

            <Notice>{error}</Notice>
            <Notice tone="success">{message}</Notice>
            {data && !data.available ? <Notice>{`${tr("Backups are not available on this server")}: ${data.unavailable_reason}`}</Notice> : null}

            <div className="grid gap-6 lg:grid-cols-5">
                {/* Back up now */}
                <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
                    <h2 className="text-base font-semibold text-slate-900">{tr("Back up now")}</h2>
                    <p className="mt-1 text-sm text-slate-500">
                        {tr("The server prepares the backup and your browser downloads it as soon as it is ready. The server copy is then deleted.")}
                    </p>
                    <div className="mt-5 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-5 text-center">
                        {working ? (
                            <div className="flex flex-col items-center gap-2 text-sm text-slate-700">
                                <Loader2 className="h-6 w-6 animate-spin text-indigo-600" aria-hidden="true" />
                                <span className="font-medium">
                                    {job.phase === "preparing" ? tr("Preparing the backup on the server…") : tr("Downloading to this computer…")}
                                </span>
                                <span className="text-xs text-slate-500">{tr("Keep this page open.")}</span>
                            </div>
                        ) : job?.phase === "done" ? (
                            <div className="flex flex-col items-center gap-1 text-sm text-emerald-700">
                                <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
                                <span className="font-medium">{tr("Backup downloaded")}</span>
                                <span className="text-xs text-slate-500">{job.backup?.filename} · {formatBytes(job.backup?.size_bytes)}</span>
                            </div>
                        ) : (
                            <p className="text-sm text-slate-500">{tr("Format: PostgreSQL custom dump (.dump), restored with pg_restore.")}</p>
                        )}
                        <Button type="button" className="mt-4" onClick={backupNow} disabled={working || running || (data && !data.available)}>
                            <DatabaseBackup className="mr-2 h-4 w-4" aria-hidden="true" />
                            {tr("Back up the database")}
                        </Button>
                        {running && !working ? <p className="mt-2 text-xs text-slate-500">{tr("Another backup is being prepared.")}</p> : null}
                    </div>
                </section>

                {/* Schedule */}
                <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-3">
                    <form onSubmit={saveSchedule}>
                        <div className="flex items-start justify-between gap-4">
                            <div>
                                <h2 className="text-base font-semibold text-slate-900">{tr("Scheduled backups")}</h2>
                                <p className="mt-1 text-sm text-slate-500">
                                    {tr("Run even when nobody is signed in. Platform administrators are notified, and each backup waits on the server until it is downloaded and marked as downloaded.")}
                                </p>
                                <Link href="/platform/configuration#notification-emails" className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 hover:text-indigo-700">
                                    <BellRing className="h-3.5 w-3.5" aria-hidden="true" />
                                    {tr("Emails for backup events: manage notification emails")}
                                </Link>
                            </div>
                            <Toggle checked={Boolean(schedule.enabled)} onChange={(value) => setField("enabled", value)} label={tr("Scheduled backups")} />
                        </div>
                        <fieldset disabled={!schedule.enabled} className="mt-5 grid gap-4 disabled:opacity-60 sm:grid-cols-2">
                            <Field label={tr("Frequency")} htmlFor="backup-frequency">
                                <select id="backup-frequency" className={inputClass} value={schedule.frequency} onChange={(e) => setField("frequency", e.target.value)}>
                                    <option value="DAILY">{tr("Daily")}</option>
                                    <option value="WEEKLY">{tr("Weekly")}</option>
                                    <option value="MONTHLY">{tr("Monthly")}</option>
                                </select>
                            </Field>
                            <Field label={tr("Time")} htmlFor="backup-time">
                                <input id="backup-time" type="time" className={inputClass} value={schedule.time_of_day} onChange={(e) => setField("time_of_day", e.target.value)} required />
                            </Field>
                            {schedule.frequency === "WEEKLY" ? (
                                <Field label={tr("Day of the week")} htmlFor="backup-weekday">
                                    <select id="backup-weekday" className={inputClass} value={schedule.weekday} onChange={(e) => setField("weekday", e.target.value)}>
                                        {WEEKDAYS.map((day, index) => <option key={day} value={index}>{tr(day)}</option>)}
                                    </select>
                                </Field>
                            ) : null}
                            {schedule.frequency === "MONTHLY" ? (
                                <Field label={tr("Day of the month")} htmlFor="backup-day" hint={tr("1 to 28, so it exists every month.")}>
                                    <input id="backup-day" type="number" min={1} max={28} className={inputClass} value={schedule.day_of_month} onChange={(e) => setField("day_of_month", e.target.value)} />
                                </Field>
                            ) : null}
                            <Field label={tr("Time zone")} htmlFor="backup-timezone">
                                <select id="backup-timezone" className={inputClass} value={schedule.timezone} onChange={(e) => setField("timezone", e.target.value)}>
                                    {(TIMEZONES.includes(schedule.timezone) ? TIMEZONES : [schedule.timezone, ...TIMEZONES]).map((zone) => <option key={zone} value={zone}>{zone}</option>)}
                                </select>
                            </Field>
                            <Field label={tr("Backups kept while waiting")} htmlFor="backup-keep" hint={tr("Older undownloaded backups are deleted to save space.")}>
                                <input id="backup-keep" type="number" min={1} max={30} className={inputClass} value={schedule.keep_count} onChange={(e) => setField("keep_count", e.target.value)} />
                            </Field>
                        </fieldset>
                        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                            <span className="text-xs text-slate-500">
                                {data?.schedule?.last_run_at ? `${tr("Last run")}: ${formatDate(data.schedule.last_run_at)}` : tr("Not run yet")}
                                {data?.schedule?.enabled && data.schedule.next_run_at ? ` · ${tr("Next run")}: ${formatDate(data.schedule.next_run_at)}` : ""}
                            </span>
                            <Button type="submit" size="sm" disabled={savingSchedule}>{savingSchedule ? tr("Saving...") : tr("Save schedule")}</Button>
                        </div>
                    </form>
                </section>
            </div>

            {/* Waiting for download */}
            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
                    <h2 className="text-sm font-semibold text-slate-900">{tr("Waiting for download")}</h2>
                    <span className="text-xs text-slate-500">{tr("Download, check the file, then mark it as downloaded: the server copy is deleted.")}</span>
                </div>
                <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50">
                            <tr>
                                <th className={th}>{tr("Created")}</th>
                                <th className={th}>{tr("Type")}</th>
                                <th className={th}>{tr("File")}</th>
                                <th className={th}>{tr("Size")}</th>
                                <th className={`${th} text-right`}>{tr("Actions")}</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {waiting.length === 0 ? (
                                <tr><td colSpan={5} className="px-4 py-8 text-center text-sm text-slate-500">{tr("No backup is waiting for download.")}</td></tr>
                            ) : waiting.map((backup) => {
                                const fetched = downloadedHere[backup.id] || Boolean(backup.downloaded_at);
                                return (
                                    <tr key={backup.id}>
                                        <td className={`${td} whitespace-nowrap`}>{formatDate(backup.completed_at)}</td>
                                        <td className={td}>{backup.kind === "SCHEDULED" ? tr("Scheduled") : tr("On demand")}</td>
                                        <td className={td}><code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700">{backup.filename}</code></td>
                                        <td className={`${td} whitespace-nowrap`}>{formatBytes(backup.size_bytes)}</td>
                                        <td className={`${td} text-right`}>
                                            <div className="flex flex-wrap justify-end gap-2">
                                                <Button type="button" size="sm" onClick={() => download(backup)} disabled={busyId === backup.id}>
                                                    <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />{fetched ? tr("Download again") : tr("Download")}
                                                </Button>
                                                <Button
                                                    type="button"
                                                    size="sm"
                                                    variant="outline"
                                                    onClick={() => markDownloaded(backup)}
                                                    disabled={!fetched || busyId === backup.id}
                                                    title={fetched ? undefined : tr("Download the backup first")}
                                                >
                                                    <CheckCircle2 className="mr-1.5 h-4 w-4" aria-hidden="true" />{tr("Mark as downloaded")}
                                                </Button>
                                                <Button
                                                    type="button"
                                                    size="sm"
                                                    variant="outline"
                                                    onClick={() => confirmAndRestoreBackup(backup, setError)}
                                                    disabled={busyId === backup.id || restoring}
                                                    title={tr("Restore the database from this backup")}
                                                    className="text-amber-700 hover:bg-amber-50 hover:text-amber-800"
                                                >
                                                    <RotateCcw className="mr-1.5 h-4 w-4" aria-hidden="true" />{tr("Restore")}
                                                </Button>
                                                <Button type="button" size="sm" variant="outline" onClick={() => discard(backup)} disabled={busyId === backup.id} aria-label={tr("Delete without downloading")} title={tr("Delete without downloading")}>
                                                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                                                </Button>
                                            </div>
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            </section>

            {/* Restore */}
            <RestorePanel disabled={data && !data.available} onFinished={load} />

            {/* History */}
            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="border-b border-slate-200 px-4 py-3">
                    <h2 className="text-sm font-semibold text-slate-900">{tr("History")}</h2>
                </div>
                <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                        <thead className="bg-slate-50">
                            <tr>
                                <th className={th}>{tr("Started")}</th>
                                <th className={th}>{tr("Type")}</th>
                                <th className={th}>{tr("Status")}</th>
                                <th className={th}>{tr("File")}</th>
                                <th className={th}>{tr("Size")}</th>
                                <th className={th}>{tr("Downloaded")}</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {data === null ? (
                                [0, 1, 2].map((n) => <tr key={n}><td colSpan={6} className="px-4 py-3"><div className="h-6 animate-pulse rounded bg-slate-100" /></td></tr>)
                            ) : items.length === 0 ? (
                                <tr><td colSpan={6} className="px-4 py-8 text-center text-sm text-slate-500">{tr("No backups yet.")}</td></tr>
                            ) : history.pageItems.map((backup) => (
                                <tr key={backup.id}>
                                    <td className={`${td} whitespace-nowrap`}>{formatDate(backup.started_at || backup.created_at)}</td>
                                    <td className={td}>{backup.kind === "SCHEDULED" ? tr("Scheduled") : tr("On demand")}</td>
                                    <td className={td}>
                                        <StatusPill status={backup.status} />
                                        {backup.error ? <div className="mt-1 max-w-xs truncate text-xs text-red-600" title={backup.error}>{backup.error}</div> : null}
                                    </td>
                                    <td className={`${td} text-xs text-slate-600`}>{backup.filename || "—"}</td>
                                    <td className={`${td} whitespace-nowrap`}>{formatBytes(backup.size_bytes)}</td>
                                    <td className={`${td} whitespace-nowrap text-slate-600`}>{backup.downloaded_at ? formatDate(backup.downloaded_at) : "—"}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
                {items.length > 0 ? <div className="border-t border-slate-100 px-3"><Pagination {...history} /></div> : null}
            </section>
        </div>
    );
}
