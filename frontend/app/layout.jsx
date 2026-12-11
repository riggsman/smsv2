import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { I18nProvider } from "@/components/providers/i18n-provider";
import "./globals.css";
export const metadata = {
    title: "CBS - School Management System",
    description: "Cameroon Bilingual School Management System",
};
export default function RootLayout({ children, }) {
    return (_jsxs("html", { lang: "fr", className: "h-full", suppressHydrationWarning: true, children: [_jsx("head", { children: _jsx("meta", { charSet: "utf-8" }) }), _jsx("body", { className: "font-sans antialiased h-full bg-gray-50", suppressHydrationWarning: true, children: _jsx(I18nProvider, { children: children }) })] }));
}
