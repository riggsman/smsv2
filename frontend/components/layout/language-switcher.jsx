import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { Globe } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/components/providers/i18n-provider";
export function LanguageSwitcher() {
    const { language, setLanguage } = useI18n();
    const nextLanguage = language === "FR" ? "EN" : "FR";
    const label = tx("navigation.switch-to-french");
    return (_jsxs(Button, { variant: "ghost", size: "icon", onClick: () => setLanguage(nextLanguage), className: "relative", "aria-label": label, title: label, children: [_jsx(Globe, { className: "h-4 w-4", "aria-hidden": "true" }), _jsx("span", { className: "absolute bottom-0.5 text-[9px] font-bold leading-none", children: language })] }));
}
