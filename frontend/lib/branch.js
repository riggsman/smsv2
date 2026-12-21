/** The branch a school-wide administrator is viewing (branch switcher), sent to the API as
 *  X-Branch-Id. Empty = all branches; "0" = the main campus. Branch administrators are
 *  limited on the server whatever this says. */
const KEY = "cbs-branch";

export function currentBranch() {
    if (typeof window === "undefined")
        return "";
    try {
        return window.localStorage.getItem(KEY) || "";
    }
    catch {
        return "";
    }
}

export function setCurrentBranch(value) {
    try {
        if (value)
            window.localStorage.setItem(KEY, String(value));
        else
            window.localStorage.removeItem(KEY);
    }
    catch {
        /* storage unavailable: the view stays on all branches */
    }
}

export function branchHeaders() {
    const value = currentBranch();
    return value ? { "X-Branch-Id": value } : {};
}
