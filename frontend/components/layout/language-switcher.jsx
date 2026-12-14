import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { Globe } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/components/providers/i18n-provider";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
export function LanguageSwitcher() {
    const { language, setLanguage } = useI18n();
    const { isAuthenticated } = useAuthStore();
    const nextLanguage = language === "FR" ? "EN" : "FR";
    const label = tx("navigation.switch-to-french");
    const handleChange = async () => {
        setLanguage(nextLanguage);
        if (isAuthenticated) {
            try {
                await api.patch("/auth/me/language", { language: nextLanguage });
            }
            catch {
                // Local preference is already applied; server sync can retry on next change/login.
            }
        }
    };
    return (_jsxs(Button, { variant: "ghost", size: "icon", onClick: handleChange, className: "relative", "aria-label": label, title: label, children: [_jsx(Globe, { className: "h-4 w-4", "aria-hidden": "true" }), _jsx("span", { className: "absolute bottom-0.5 text-[9px] font-bold leading-none", children: language })] }));
}
