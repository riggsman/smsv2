/**
 * Restore the database from a backup file (upload) or from a backup waiting on the
 * server, then follow each step and show the result.
 */
import { useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Circle, FileUp, History, Loader2, MinusCircle, RotateCcw, ShieldCheck, UploadCloud, XCircle } from "lucide-react";
import { useI18n } from "@/components/providers/i18n-provider";
import { Button } from "@/components/ui/button";
import { confirmDialog } from "@/lib/dialog";
import { formatBytes } from "@/lib/backups";
import { restoreFromBackup, restoreFromFile, stopWatchingRestore, useRestoreStore, watchRestore } from "@/lib/restore";

const RESTORE_WARNING = {
    tone: "critical",
    title: "Restore the database?",
    confirmLabel: "Restore now",
    requireText: "RESTORE",
};

function restoreDetails(source) {
    return [
        source,
        "Every current record is replaced by the data in this backup.",
        "A safety backup of the current data is made first, so this can be undone.",
        "Everyone except you is shown a maintenance screen for the few minutes it takes.",
    ];
}

/** Ask, then restore a backup waiting on the server. Returns true when it started. */
export async function confirmAndRestoreBackup(backup, onError) {
    const confirmed = await confirmDialog({
        ...RESTORE_WARNING,
        message: "The data of the platform will be put back as it was when this backup was made.",
        details: restoreDetails(`${backup.filename} · ${formatBytes(backup.size_bytes)}`),
    });
    if (!confirmed)
        return false;
    try {
        await restoreFromBackup(backup);
        document.getElementById("database-restore")?.scrollIntoView({ behavior: "smooth", block: "start" });
        return true;
    }
    catch (e) {
        onError?.(e.message || "The restore could not start");
        return false;
    }
}

function StepIcon({ status }) {
    if (status === "done")
        return <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />;
    if (status === "running")
        return <Loader2 className="h-5 w-5 animate-spin text-indigo-600" aria-hidden="true" />;
    if (status === "failed")
        return <XCircle className="h-5 w-5 text-red-600" aria-hidden="true" />;
    if (status === "skipped")
        return <MinusCircle className="h-5 w-5 text-slate-400" aria-hidden="true" />;
    return <Circle className="h-5 w-5 text-slate-300" aria-hidden="true" />;
}

function duration(seconds) {
    if (seconds == null)
        return "—";
    if (seconds < 60)
        return `${Math.round(seconds)} s`;
    return `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`;
}

function Summary({ status }) {
    const { tr } = useI18n();
    const summary = status.summary || {};
    const counts = summary.counts || {};
    const facts = [
        [tr("Restored from"), status.source?.filename || "—"],
        [tr("Backup made on"), summary.archive_created_at || "—"],
        [tr("Duration"), duration(summary.duration_seconds)],
        [tr("Tables restored"), summary.tables ?? "—"],
        [tr("Institutions"), counts.schools ?? "—"],
        [tr("Users"), counts.users ?? "—"],
        [tr("Students"), counts.students ?? "—"],
        [tr("Database structure"), summary.migrated ? tr("Updated to the current version") : tr("Already current")],
    ];
    return (
        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-4">
            {facts.map(([label, value]) => (
                <div key={label} className="min-w-0">
                    <dt className="text-xs font-medium uppercase tracking-wide text-emerald-800/70">{label}</dt>
                    <dd className="mt-0.5 truncate font-medium text-emerald-950" title={String(value)}>{value}</dd>
                </div>
            ))}
        </dl>
    );
}

export function RestorePanel({ disabled, onFinished }) {
    const { tr } = useI18n();
    const status = useRestoreStore((state) => state.status);
    const upload = useRestoreStore((state) => state.upload);
    const [file, setFile] = useState(null);
    const [reason, setReason] = useState("");
    const [error, setError] = useState(null);
    const [dragging, setDragging] = useState(false);
    const inputRef = useRef(null);
    const lastState = useRef(null);

    useEffect(() => {
        watchRestore();
        return stopWatchingRestore;
    }, []);

    useEffect(() => {
        const state = status?.state;
        if (lastState.current === "running" && state && state !== "running")
            onFinished?.(status);
        lastState.current = state;
    }, [status, onFinished]);

    const running = status?.state === "running";
    const busy = running || Boolean(upload);

    const pick = (picked) => {
        setError(null);
        if (!picked)
            return;
        if (!/\.(dump|backup)$/i.test(picked.name)) {
            setError(tr("Choose a backup file made by EduSphere (.dump)."));
            return;
        }
        setFile(picked);
    };

    const start = async () => {
        if (!file)
            return;
        const confirmed = await confirmDialog({
            ...RESTORE_WARNING,
            message: "The data of the platform will be replaced by the content of this file.",
            details: restoreDetails(`${file.name} · ${formatBytes(file.size)}`),
        });
        if (!confirmed)
            return;
        setError(null);
        try {
            await restoreFromFile(file, reason.trim());
            setFile(null);
            setReason("");
            if (inputRef.current)
                inputRef.current.value = "";
        }
        catch (e) {
            setError(e.message || tr("The restore could not start"));
        }
    };

    const percent = upload?.total ? Math.min(100, Math.round((upload.loaded / upload.total) * 100)) : 0;
    const showResult = status && status.state !== "idle";

    return (
        <section id="database-restore" className="scroll-mt-24 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <header className="flex items-start gap-3 border-b border-slate-100 px-6 py-4">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
                    <History className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                    <h2 className="text-base font-semibold text-slate-900">{tr("Restore the database")}</h2>
                    <p className="mt-0.5 text-sm text-slate-500">
                        {tr("Put the data back as it was in a backup. A safety backup of the current data is made first, and the whole restore is applied in one step: if anything goes wrong, nothing is changed.")}
                    </p>
                </div>
            </header>

            <div className="grid gap-6 px-6 py-5 lg:grid-cols-2">
                {/* Choose a file */}
                <div>
                    <div
                        onDragOver={(event) => {
                            event.preventDefault();
                            if (!busy)
                                setDragging(true);
                        }}
                        onDragLeave={() => setDragging(false)}
                        onDrop={(event) => {
                            event.preventDefault();
                            setDragging(false);
                            if (!busy)
                                pick(event.dataTransfer.files?.[0]);
                        }}
                        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-7 text-center transition-colors ${dragging ? "border-indigo-400 bg-indigo-50" : "border-slate-300 bg-slate-50"}`}
                    >
                        {upload ? (
                            <div className="w-full max-w-xs">
                                <UploadCloud className="mx-auto h-7 w-7 text-indigo-600" aria-hidden="true" />
                                <p className="mt-2 text-sm font-medium text-slate-700">{tr("Uploading the backup…")} {percent}%</p>
                                <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200">
                                    <div className="h-full rounded-full bg-indigo-600 transition-all" style={{ width: `${percent}%` }} />
                                </div>
                                <p className="mt-1 text-xs text-slate-500">{formatBytes(upload.loaded)} / {formatBytes(upload.total)}</p>
                            </div>
                        ) : file ? (
                            <>
                                <FileUp className="h-7 w-7 text-indigo-600" aria-hidden="true" />
                                <p className="mt-2 break-all text-sm font-medium text-slate-900">{file.name}</p>
                                <p className="text-xs text-slate-500">{formatBytes(file.size)}</p>
                                <button type="button" className="mt-2 text-xs font-medium text-slate-500 underline hover:text-slate-700" onClick={() => {
                                    setFile(null);
                                    if (inputRef.current)
                                        inputRef.current.value = "";
                                }}>{tr("Choose another file")}</button>
                            </>
                        ) : (
                            <>
                                <UploadCloud className="h-7 w-7 text-slate-400" aria-hidden="true" />
                                <p className="mt-2 text-sm text-slate-600">{tr("Drop a backup file here, or")}</p>
                                <button type="button" disabled={busy || disabled} onClick={() => inputRef.current?.click()} className="mt-1 text-sm font-semibold text-indigo-600 hover:text-indigo-700 disabled:opacity-50">
                                    {tr("choose a file")}
                                </button>
                                <p className="mt-2 text-xs text-slate-400">{tr("A .dump file downloaded from this page.")}</p>
                            </>
                        )}
                        <input ref={inputRef} type="file" accept=".dump,.backup" className="hidden" onChange={(event) => pick(event.target.files?.[0])} />
                    </div>
                    <label className="mt-4 block">
                        <span className="text-sm font-medium text-slate-700">{tr("Reason (optional, kept in the audit log)")}</span>
                        <input value={reason} maxLength={500} onChange={(event) => setReason(event.target.value)} disabled={busy} placeholder={tr("e.g. Undo the import of 15 December")} className="mt-1.5 flex h-10 w-full rounded-md border border-slate-300 bg-white px-3 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30" />
                    </label>
                    {error ? <p className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{error}</p> : null}
                    <Button type="button" className="mt-4 w-full bg-amber-600 hover:bg-amber-700" disabled={!file || busy || disabled} onClick={start}>
                        <RotateCcw className="mr-2 h-4 w-4" aria-hidden="true" />
                        {tr("Restore from this file")}
                    </Button>
                    <p className="mt-2 text-xs text-slate-500">
                        {tr("You can also restore a backup that is waiting on the server with its Restore button below.")}
                    </p>
                </div>

                {/* Progress and result */}
                <div>
                    {!showResult ? (
                        <div className="flex h-full flex-col items-center justify-center rounded-xl border border-slate-100 bg-slate-50/60 px-6 py-8 text-center">
                            <ShieldCheck className="h-8 w-8 text-slate-300" aria-hidden="true" />
                            <p className="mt-2 text-sm text-slate-500">{tr("The progress of the restore is shown here.")}</p>
                        </div>
                    ) : (
                        <div className="space-y-4">
                            <ol className="space-y-1">
                                {(status.steps || []).map((step) => (
                                    <li key={step.key} className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${step.status === "running" ? "bg-indigo-50 font-medium text-indigo-900" : step.status === "failed" ? "bg-red-50 text-red-800" : "text-slate-700"}`}>
                                        <StepIcon status={step.status} />
                                        <span className="flex-1">{tr(step.label)}</span>
                                        {step.status === "skipped" ? <span className="text-xs text-slate-400">{tr("Not needed")}</span> : null}
                                    </li>
                                ))}
                            </ol>

                            {running ? (
                                <div className="flex gap-3 rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-900">
                                    <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin" aria-hidden="true" />
                                    <span>{tr("Restoring… Keep this page open. Other users see a maintenance screen until it is finished.")}</span>
                                </div>
                            ) : status.state === "done" ? (
                                <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-4">
                                    <div className="flex items-start gap-3">
                                        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden="true" />
                                        <div>
                                            <p className="font-semibold text-emerald-900">{tr("The database was restored successfully.")}</p>
                                            <p className="mt-0.5 text-sm text-emerald-800">
                                                {tr("The platform is available again.")}{" "}
                                                {status.summary?.safety_backup ? `${tr("The previous data was saved as")} ${status.summary.safety_backup.filename} (${formatBytes(status.summary.safety_backup.size_bytes)}). ${tr("Restore it to undo this.")}` : null}
                                            </p>
                                        </div>
                                    </div>
                                    <Summary status={status} />
                                    {status.summary?.maintenance_mode ? (
                                        <p className="mt-3 text-xs text-amber-800">{tr("Maintenance mode is on in the restored data: only platform administrators can use the platform until it is turned off.")}</p>
                                    ) : null}
                                    <div className="mt-4 flex flex-wrap gap-2">
                                        <Button type="button" size="sm" onClick={() => window.location.reload()}>{tr("Reload EduSphere")}</Button>
                                        <span className="self-center text-xs text-emerald-800">{tr("Reload so every page shows the restored data. Sign in again if asked.")}</span>
                                    </div>
                                </div>
                            ) : status.state === "failed" ? (
                                <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-4">
                                    <div className="flex items-start gap-3">
                                        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" aria-hidden="true" />
                                        <div className="min-w-0">
                                            <p className="font-semibold text-red-900">{tr(status.message || "The restore failed.")}</p>
                                            {status.error ? <p className="mt-1 break-words font-mono text-xs text-red-800">{status.error}</p> : null}
                                            {!status.database_changed ? (
                                                <p className="mt-2 text-sm text-red-800">{tr("The platform is available again with its data unchanged.")}</p>
                                            ) : null}
                                        </div>
                                    </div>
                                </div>
                            ) : null}
                            {status.finished_at && !running ? (
                                <p className="text-xs text-slate-400">{tr("Last restore")}: {new Date(status.finished_at).toLocaleString()}</p>
                            ) : null}
                        </div>
                    )}
                </div>
            </div>
        </section>
    );
}
