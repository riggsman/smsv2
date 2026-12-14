import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { I18nProvider } from "@/components/providers/i18n-provider";
import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";

export const metadata = {
    metadataBase: new URL(siteUrl),
    title: {
        default: "CBS School Management System",
        template: "%s | CBS School Management System",
    },
    description: "Cameroon bilingual school management platform for administration, academics, fees, attendance, and communication.",
    keywords: ["school management system", "Cameroon", "bilingual school", "education platform", "student management", "school administration"],
    applicationName: "CBS School Management System",
    alternates: {
        canonical: "/",
    },
    openGraph: {
        type: "website",
        url: siteUrl,
        siteName: "CBS School Management System",
        title: "CBS School Management System",
        description: "Cameroon bilingual school management platform for administration, academics, fees, attendance, and communication.",
        locale: "fr_CM",
    },
    twitter: {
        card: "summary_large_image",
        title: "CBS School Management System",
        description: "Cameroon bilingual school management platform for administration, academics, fees, attendance, and communication.",
    },
    robots: {
        index: true,
        follow: true,
        googleBot: {
            index: true,
            follow: true,
            "max-image-preview": "large",
            "max-snippet": -1,
            "max-video-preview": -1,
        },
    },
    manifest: "/manifest.webmanifest",
    icons: {
        icon: "/favicon.ico",
    },
};

export const viewport = {
    width: "device-width",
    initialScale: 1,
    themeColor: "#0f766e",
};

export default function RootLayout({ children, }) {
    return (_jsxs("html", { lang: "fr", className: "h-full", suppressHydrationWarning: true, children: [_jsx("head", { children: _jsx("meta", { charSet: "utf-8" }) }), _jsx("body", { className: "font-sans antialiased h-full bg-gray-50", suppressHydrationWarning: true, children: _jsx(I18nProvider, { children: children }) })] }));
}
