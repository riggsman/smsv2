/**
 * Renders the dialogs opened with confirmDialog / alertDialog (lib/dialog.js).
 * Accessible: role="alertdialog", focus kept inside, Escape cancels, Enter confirms,
 * focus returns to the element that opened it.
 */
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { AlertTriangle, CheckCircle2, Info, ShieldAlert, Trash2, X, XCircle } from "lucide-react";
import { useDialogStore } from "@/lib/dialog";
import { useI18n } from "@/components/providers/i18n-provider";
import { cn } from "@/lib/utils";

const TONES = {
    danger: { icon: Trash2, ring: "bg-red-50 text-red-600 ring-red-100", button: "bg-red-600 hover:bg-red-700 focus-visible:ring-red-500 text-white" },
    error: { icon: XCircle, ring: "bg-red-50 text-red-600 ring-red-100", button: "bg-gray-900 hover:bg-gray-800 focus-visible:ring-gray-500 text-white" },
    warning: { icon: AlertTriangle, ring: "bg-amber-50 text-amber-600 ring-amber-100", button: "bg-amber-600 hover:bg-amber-700 focus-visible:ring-amber-500 text-white" },
    info: { icon: Info, ring: "bg-blue-50 text-blue-600 ring-blue-100", button: "bg-blue-600 hover:bg-blue-700 focus-visible:ring-blue-500 text-white" },
    success: { icon: CheckCircle2, ring: "bg-emerald-50 text-emerald-600 ring-emerald-100", button: "bg-emerald-600 hover:bg-emerald-700 focus-visible:ring-emerald-500 text-white" },
    critical: { icon: ShieldAlert, ring: "bg-red-50 text-red-600 ring-red-100", button: "bg-red-600 hover:bg-red-700 focus-visible:ring-red-500 text-white" },
};

const DEFAULT_TITLES = {
    confirm: "Please confirm",
    alert: "Notice",
};

function Dialog({ dialog }) {
    const { tr } = useI18n();
    const answer = useDialogStore((state) => state.answer);
    const [typed, setTyped] = useState("");
    const panelRef = useRef(null);
    const confirmRef = useRef(null);
    const cancelRef = useRef(null);
    const inputRef = useRef(null);
    const isConfirm = dialog.kind === "confirm";
    const tone = TONES[dialog.tone] || TONES.info;
    const Icon = tone.icon;
    const needsText = isConfirm && dialog.requireText;
    const ready = !needsText || typed.trim() === dialog.requireText;
    const text = (value) => (typeof value === "string" ? tr(value) : value);

    const close = (value) => answer(isConfirm ? Boolean(value) : undefined);

    useEffect(() => {
        const previous = document.activeElement;
        const overflow = document.body.style.overflow;
        document.body.style.overflow = "hidden";
        // Destructive questions start on Cancel so Enter does not delete by accident.
        const first = needsText ? inputRef.current : dialog.tone === "danger" || dialog.tone === "critical" ? cancelRef.current || confirmRef.current : confirmRef.current;
        first?.focus();
        return () => {
            document.body.style.overflow = overflow;
            if (previous && typeof previous.focus === "function")
                previous.focus();
        };
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [dialog.id]);

    const onKeyDown = (event) => {
        if (event.key === "Escape") {
            event.preventDefault();
            close(false);
            return;
        }
        if (event.key === "Enter" && event.target === inputRef.current) {
            event.preventDefault();
            if (ready)
                close(true);
            return;
        }
        if (event.key !== "Tab")
            return;
        const focusable = panelRef.current?.querySelectorAll("button:not([disabled]), input:not([disabled])");
        if (!focusable?.length)
            return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
            event.preventDefault();
            last.focus();
        }
        else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first.focus();
        }
    };

    const titleId = `dialog-title-${dialog.id}`;
    const bodyId = `dialog-body-${dialog.id}`;
    return createPortal(
        <div className="fixed inset-0 z-[1000] flex items-end justify-center p-4 sm:items-center" onKeyDown={onKeyDown}>
            <div className="absolute inset-0 bg-gray-950/50 backdrop-blur-[2px] animate-dialog-overlay" onMouseDown={() => close(false)} aria-hidden="true" />
            <div
                ref={panelRef}
                role="alertdialog"
                aria-modal="true"
                aria-labelledby={titleId}
                aria-describedby={bodyId}
                className="relative w-full max-w-md overflow-hidden rounded-xl bg-white shadow-2xl ring-1 ring-black/5 animate-dialog-panel"
            >
                <button
                    type="button"
                    onClick={() => close(false)}
                    className="absolute right-3 top-3 rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-400"
                    aria-label={tr("Close")}
                    tabIndex={-1}
                >
                    <X className="h-4 w-4" />
                </button>
                <div className="flex gap-4 px-6 pb-5 pt-6">
                    <div className={cn("flex h-11 w-11 shrink-0 items-center justify-center rounded-full ring-8", tone.ring)}>
                        <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1 pr-4">
                        <h2 id={titleId} className="text-base font-semibold leading-6 text-gray-900">
                            {text(dialog.title || DEFAULT_TITLES[dialog.kind])}
                        </h2>
                        <div id={bodyId} className="mt-2 space-y-3 text-sm leading-6 text-gray-600">
                            {dialog.message ? <div className="whitespace-pre-line break-words">{text(dialog.message)}</div> : null}
                            {dialog.details?.length ? (
                                <ul className="space-y-1.5 rounded-lg bg-gray-50 px-4 py-3 text-[13px] text-gray-700 ring-1 ring-inset ring-gray-100">
                                    {dialog.details.map((item, index) => (
                                        <li key={index} className="flex gap-2">
                                            <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-gray-400" />
                                            <span>{text(item)}</span>
                                        </li>
                                    ))}
                                </ul>
                            ) : null}
                            {needsText ? (
                                <label className="block">
                                    <span className="text-[13px] text-gray-700">
                                        {tr("Type")} <span className="rounded bg-gray-100 px-1.5 py-0.5 font-mono text-xs font-semibold text-gray-900">{dialog.requireText}</span> {tr("to confirm.")}
                                    </span>
                                    <input
                                        ref={inputRef}
                                        value={typed}
                                        onChange={(event) => setTyped(event.target.value)}
                                        autoComplete="off"
                                        spellCheck={false}
                                        className="mt-1.5 block w-full rounded-md border border-gray-300 px-3 py-2 font-mono text-sm text-gray-900 shadow-sm focus:border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/30"
                                    />
                                </label>
                            ) : null}
                        </div>
                    </div>
                </div>
                <div className="flex flex-col-reverse gap-2 border-t border-gray-100 bg-gray-50/80 px-6 py-3.5 sm:flex-row sm:justify-end">
                    {isConfirm ? (
                        <button
                            ref={cancelRef}
                            type="button"
                            onClick={() => close(false)}
                            className="inline-flex h-9 items-center justify-center rounded-md border border-gray-300 bg-white px-4 text-sm font-medium text-gray-700 shadow-sm hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-gray-400 focus-visible:ring-offset-1"
                        >
                            {text(dialog.cancelLabel || "Cancel")}
                        </button>
                    ) : null}
                    <button
                        ref={confirmRef}
                        type="button"
                        disabled={!ready}
                        onClick={() => close(true)}
                        className={cn(
                            "inline-flex h-9 items-center justify-center rounded-md px-4 text-sm font-medium shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-1 disabled:cursor-not-allowed disabled:opacity-50",
                            tone.button,
                        )}
                    >
                        {text(dialog.confirmLabel || (isConfirm ? "Confirm" : "OK"))}
                    </button>
                </div>
            </div>
        </div>,
        document.body,
    );
}

export function DialogHost() {
    const current = useDialogStore((state) => state.queue[0]);
    if (!current)
        return null;
    return <Dialog key={current.id} dialog={current} />;
}
