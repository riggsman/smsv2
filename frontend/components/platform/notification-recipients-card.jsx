/**
 * Notification emails: addresses that receive system event emails (database
 * backups ready / downloaded and deleted, restores...) in addition to the
 * platform administrators' own email. Shown in Platform > Configuration >
 * Communication, and linked from the Database backups page.
 */
import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, BellRing, CheckCircle2, Loader2, Mail, Plus, Send, ShieldCheck, Trash2, XCircle } from "lucide-react";
import { api } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { Button } from "@/components/ui/button";
import { Toggle, inputClass } from "@/components/institution/profile-kit";
import { confirmDialog } from "@/lib/dialog";

const BASE = "/platform/notification-recipients";

function formatWhen(value, language) {
    if (!value)
        return null;
    try {
        return new Intl.DateTimeFormat(language === "FR" ? "fr-FR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
    }
    catch {
        return value;
    }
}

function DeliveryStatus({ row }) {
    const { tr, language } = useI18n();
    if (!row.last_status)
        return <span className="text-xs text-slate-400">{tr("Nothing sent yet")}</span>;
    const ok = row.last_status === "sent";
    const Icon = ok ? CheckCircle2 : row.last_status === "failed" ? XCircle : AlertTriangle;
    return (
        <span className={`inline-flex items-center gap-1.5 text-xs ${ok ? "text-emerald-700" : row.last_status === "failed" ? "text-red-600" : "text-amber-700"}`} title={row.last_error || row.last_subject || ""}>
            <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {tr(ok ? "Sent" : row.last_status === "failed" ? "Failed" : "Not sent")}
            <span className="text-slate-400">· {formatWhen(row.last_sent_at, language)}</span>
        </span>
    );
}

export function NotificationRecipientsCard() {
    const { tr } = useI18n();
    const [data, setData] = useState(null);
    const [email, setEmail] = useState("");
    const [name, setName] = useState("");
    const [busy, setBusy] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const load = useCallback(async () => {
        try {
            setData(await api.get(BASE));
        }
        catch (e) {
            setError(e.message || tr("Unable to load the notification emails"));
        }
    }, [tr]);

    useEffect(() => {
        load();
    }, [load]);

    const run = async (key, action, success) => {
        setBusy(key);
        setError(null);
        setMessage(null);
        try {
            const result = await action();
            if (success)
                setMessage(typeof success === "function" ? success(result) : success);
            await load();
        }
        catch (e) {
            setError(e.message || tr("The change could not be saved"));
        }
        finally {
            setBusy(null);
        }
    };

    const add = (event) => {
        event.preventDefault();
        const address = email.trim();
        if (!address)
            return;
        run("add", () => api.post(BASE, { email: address, name: name.trim() || null }), () => {
            setEmail("");
            setName("");
            return `${address} ${tr("will receive system notifications.")}`;
        });
    };

    const remove = async (row) => {
        const confirmed = await confirmDialog({
            title: "Remove this address?",
            message: "It will stop receiving system notification emails.",
            details: [row.name ? `${row.name} · ${row.email}` : row.email],
            tone: "danger",
            confirmLabel: "Remove",
        });
        if (confirmed)
            run(`remove-${row.id}`, () => api.delete(`${BASE}/${row.id}`), `${row.email} ${tr("was removed.")}`);
    };

    const test = (row) => run(`test-${row.id}`, () => api.post(`${BASE}/${row.id}/test`), (result) => (result?.delivery?.status === "sent"
        ? `${tr("Test email sent to")} ${row.email}. ${tr("Check the inbox and the spam folder.")}`
        : `${tr("The test email was not sent:")} ${result?.delivery?.error || result?.delivery?.status}`));

    const items = data?.items || [];
    const administrators = data?.administrators || [];
    const selfSent = administrators.filter((admin) => admin.same_as_sender);
    const emailOff = data && (!data.email_enabled || !data.smtp_configured);

    return (
        <section id="notification-emails" className="scroll-mt-24 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <header className="flex items-start gap-3 border-b border-slate-100 px-6 py-4">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                    <BellRing className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                    <h2 className="text-base font-semibold text-slate-900">{tr("Notification emails")}</h2>
                    <p className="mt-0.5 text-sm text-slate-500">
                        {tr("Every address below receives system event emails, in addition to the platform administrators.")}
                    </p>
                </div>
            </header>

            <div className="space-y-5 px-6 py-5">
                {data?.events?.length ? (
                    <div className="rounded-lg bg-slate-50 px-4 py-3 ring-1 ring-inset ring-slate-100">
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{tr("Emails are sent when")}</p>
                        <ul className="mt-2 grid gap-1.5 text-sm text-slate-700 sm:grid-cols-2">
                            {data.events.map((item) => (
                                <li key={item} className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />{tr(item)}</li>
                            ))}
                        </ul>
                    </div>
                ) : null}

                {emailOff ? (
                    <div className="flex gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>{!data.smtp_configured
                            ? tr("Email is not configured on the server (SMTP), so no email can be sent.")
                            : tr("Email delivery is turned off in Communication settings, so no email will be sent.")}</span>
                    </div>
                ) : null}

                {selfSent.length ? (
                    <div className="flex gap-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>
                            {selfSent.map((admin) => admin.email).join(", ")}{" "}
                            {tr("is also the address the platform sends from. Gmail files messages an account sends to itself under Sent, not the inbox, so they are easy to miss. Add another address below to receive the notifications in an inbox.")}
                        </span>
                    </div>
                ) : null}

                {error ? <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700" role="alert">{error}</div> : null}
                {message ? <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">{message}</div> : null}

                <form onSubmit={add} className="grid gap-3 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_auto] sm:items-end">
                    <label className="block">
                        <span className="text-sm font-medium text-slate-700">{tr("Email address")}</span>
                        <input type="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="it-team@example.com" className={`${inputClass} mt-1.5`} />
                    </label>
                    <label className="block">
                        <span className="text-sm font-medium text-slate-700">{tr("Label (optional)")}</span>
                        <input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} placeholder={tr("e.g. IT team")} className={`${inputClass} mt-1.5`} />
                    </label>
                    <Button type="submit" disabled={busy === "add" || !email.trim()} className="h-10">
                        {busy === "add" ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Plus className="mr-2 h-4 w-4" />}
                        {tr("Add")}
                    </Button>
                </form>

                <div className="overflow-hidden rounded-lg border border-slate-200">
                    <table className="w-full text-sm">
                        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                            <tr>
                                <th className="px-4 py-2.5">{tr("Recipient")}</th>
                                <th className="hidden px-4 py-2.5 md:table-cell">{tr("Last email")}</th>
                                <th className="px-4 py-2.5">{tr("Active")}</th>
                                <th className="px-4 py-2.5 text-right">{tr("Actions")}</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                            {administrators.map((admin) => (
                                <tr key={`admin-${admin.id}`} className="bg-slate-50/40">
                                    <td className="px-4 py-3">
                                        <div className="flex items-center gap-2 font-medium text-slate-900">
                                            <ShieldCheck className="h-4 w-4 text-indigo-500" aria-hidden="true" />
                                            {admin.email || tr("No email")}
                                        </div>
                                        <div className="text-xs text-slate-500">{admin.name} · {tr("Platform administrator (always notified)")}</div>
                                    </td>
                                    <td className="hidden px-4 py-3 text-xs text-slate-400 md:table-cell">—</td>
                                    <td className="px-4 py-3 text-xs text-slate-500">{tr("Always")}</td>
                                    <td className="px-4 py-3" />
                                </tr>
                            ))}
                            {items.map((row) => (
                                <tr key={row.id} className={row.enabled ? "" : "opacity-60"}>
                                    <td className="px-4 py-3">
                                        <div className="flex items-center gap-2 font-medium text-slate-900">
                                            <Mail className="h-4 w-4 text-slate-400" aria-hidden="true" />
                                            <span className="break-all">{row.email}</span>
                                        </div>
                                        {row.name ? <div className="text-xs text-slate-500">{row.name}</div> : null}
                                        <div className="mt-1 md:hidden"><DeliveryStatus row={row} /></div>
                                    </td>
                                    <td className="hidden px-4 py-3 md:table-cell"><DeliveryStatus row={row} /></td>
                                    <td className="px-4 py-3">
                                        <Toggle
                                            checked={row.enabled}
                                            disabled={busy === `toggle-${row.id}`}
                                            label={tr("Receive notifications")}
                                            onChange={(enabled) => run(`toggle-${row.id}`, () => api.patch(`${BASE}/${row.id}`, { enabled }))}
                                        />
                                    </td>
                                    <td className="px-4 py-3">
                                        <div className="flex justify-end gap-1">
                                            <Button type="button" variant="ghost" size="sm" disabled={Boolean(busy) || !row.enabled} onClick={() => test(row)} title={tr("Send a test email")}>
                                                {busy === `test-${row.id}` ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                                                <span className="ml-1.5 hidden lg:inline">{tr("Test")}</span>
                                            </Button>
                                            <Button type="button" variant="ghost" size="sm" disabled={Boolean(busy)} onClick={() => remove(row)} className="text-red-600 hover:bg-red-50 hover:text-red-700" title={tr("Remove")}>
                                                {busy === `remove-${row.id}` ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                                            </Button>
                                        </div>
                                    </td>
                                </tr>
                            ))}
                            {data && !items.length ? (
                                <tr>
                                    <td colSpan={4} className="px-4 py-6 text-center text-sm text-slate-500">
                                        {tr("No extra addresses yet. Only the platform administrators are notified.")}
                                    </td>
                                </tr>
                            ) : null}
                            {!data && !error ? (
                                <tr><td colSpan={4} className="px-4 py-6 text-center text-sm text-slate-400"><Loader2 className="mx-auto h-4 w-4 animate-spin" /></td></tr>
                            ) : null}
                        </tbody>
                    </table>
                </div>
            </div>
        </section>
    );
}
