import { useRef, useState } from "react";
import { api } from "@/lib/api/client";
import { announceBrandingChange, LOGO_TYPES, logoFileError } from "@/lib/branding";
import { useI18n } from "@/components/providers/i18n-provider";
import { Button } from "@/components/ui/button";

/**
 * Preview, upload and remove a logo.
 *
 * uploadPath / removePath: API endpoints (PUT multipart / DELETE).
 * currentUrl: absolute image address to preview, or null.
 * fallbackNote: text shown when the preview is the platform logo.
 */
export function LogoUploader({ uploadPath, removePath, currentUrl, hasOwnLogo, fallbackNote, disabled, onChanged }) {
    const { tr } = useI18n();
    const input = useRef(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);

    const upload = async (file) => {
        setError(null);
        setMessage(null);
        const problem = logoFileError(file);
        if (problem) {
            setError(tr(problem));
            return;
        }
        const body = new FormData();
        body.append("file", file);
        setBusy(true);
        try {
            const result = await api.uploadPut(uploadPath, body);
            setMessage(tr("Logo updated"));
            announceBrandingChange();
            onChanged?.(result);
        }
        catch (e) {
            setError(e.message || tr("Unable to upload the logo"));
        }
        finally {
            setBusy(false);
            if (input.current)
                input.current.value = "";
        }
    };

    const remove = async () => {
        setError(null);
        setMessage(null);
        setBusy(true);
        try {
            const result = await api.delete(removePath);
            setMessage(tr("Logo removed"));
            announceBrandingChange();
            onChanged?.(result);
        }
        catch (e) {
            setError(e.message || tr("Unable to remove the logo"));
        }
        finally {
            setBusy(false);
        }
    };

    return (
        <div className="space-y-3">
            <div className="flex items-center gap-4">
                <div className="flex h-20 w-20 items-center justify-center overflow-hidden rounded-md border bg-white">
                    {currentUrl
                        ? <img src={currentUrl} alt={tr("Logo")} className="max-h-full max-w-full object-contain" />
                        : <span className="text-xs text-gray-400">{tr("No logo")}</span>}
                </div>
                <div className="space-y-2">
                    <div className="flex flex-wrap gap-2">
                        <Button type="button" size="sm" disabled={disabled || busy} onClick={() => input.current?.click()}>
                            {busy ? tr("Uploading…") : hasOwnLogo ? tr("Change logo") : tr("Upload logo")}
                        </Button>
                        {hasOwnLogo && (
                            <Button type="button" size="sm" variant="outline" disabled={disabled || busy} onClick={remove}>
                                {tr("Remove logo")}
                            </Button>
                        )}
                    </div>
                    <p className="text-xs text-gray-500">{tr("PNG, JPEG or WebP, 1 MB max.")}</p>
                    {!hasOwnLogo && currentUrl && fallbackNote && <p className="text-xs text-gray-500">{fallbackNote}</p>}
                </div>
            </div>
            <input
                ref={input}
                type="file"
                accept={LOGO_TYPES}
                className="hidden"
                onChange={(event) => upload(event.target.files?.[0])}
            />
            {error && <p className="text-sm text-red-600">{error}</p>}
            {message && <p className="text-sm text-green-700">{message}</p>}
        </div>
    );
}
