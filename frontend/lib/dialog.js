/**
 * Platform dialogs instead of the browser's window.confirm / window.alert.
 *
 *   if (!(await confirmDialog({ title, message, tone: "danger", confirmLabel: "Delete" }))) return;
 *   await alertDialog({ title, message, tone: "error" });
 *
 * Options (all text is translated by <DialogHost/>, give it in English):
 *   title          heading
 *   message        main text (string or React node)
 *   details        optional list of short points shown under the message
 *   tone           "danger" | "warning" | "info" | "success" | "error"
 *   confirmLabel   main button text      (confirm: "Confirm", alert: "OK")
 *   cancelLabel    secondary button text (confirm only, "Cancel")
 *   requireText    the user must type this word before confirming (e.g. "RESTORE")
 *
 * Dialogs are queued: a second call waits until the first is answered.
 * <DialogHost/> is mounted once in main.jsx.
 */
import { create } from "zustand";

export const useDialogStore = create((set, get) => ({
    queue: [],
    push: (dialog) => set((state) => ({ queue: [...state.queue, dialog] })),
    answer: (value) => {
        const [current, ...rest] = get().queue;
        if (!current)
            return;
        set({ queue: rest });
        current.resolve(value);
    },
}));

function open(kind, options) {
    const normalized = typeof options === "string" ? { message: options } : { ...(options || {}) };
    return new Promise((resolve) => {
        useDialogStore.getState().push({
            id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
            kind,
            tone: kind === "alert" ? "info" : "warning",
            ...normalized,
            resolve,
        });
    });
}

/** Resolves true when confirmed, false when cancelled (button, Escape or backdrop). */
export function confirmDialog(options) {
    return open("confirm", options);
}

/** Resolves when the dialog is closed. */
export function alertDialog(options) {
    return open("alert", options).then(() => undefined);
}
