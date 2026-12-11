import { Fragment as _Fragment, jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/store/auth";
import { navItems, platformNavItems, proprietorNavItems } from "@/components/layout/nav-items";
import { isFamilyRole, isPortalRole, portalAllowsPath, portalDefinition } from "@/lib/access/role-portals";
function matchEntry(pathname, entries) {
    return [...entries]
        .sort((a, b) => b.href.length - a.href.length)
        .find((entry) => pathname === entry.href || pathname.startsWith(`${entry.href}/`));
}
export function AuthorizationGuard({ children, }) {
    const pathname = usePathname();
    const router = useRouter();
    const { user, authorization } = useAuthStore();
    const dedicated = Boolean(user && (isPortalRole(user.role) || isFamilyRole(user.role)));
    const portalBlocked = Boolean(dedicated &&
        authorization &&
        user &&
        !portalAllowsPath(user.role, pathname, authorization.features));
    useEffect(() => {
        if (portalBlocked && pathname === "/dashboard")
            router.replace("/portal");
    }, [portalBlocked, pathname, router]);
    if (!authorization || !user)
        return _jsx(_Fragment, { children: children });
    if (portalBlocked && (isPortalRole(user.role) || isFamilyRole(user.role))) {
        if (pathname === "/dashboard") {
            return _jsx("div", { className: "p-6 text-sm text-gray-500", children: "Opening your portal\u2026" });
        }
        return (_jsxs("div", { className: "rounded-lg border border-amber-200 bg-amber-50 p-6", children: [_jsx("h2", { className: "text-base font-semibold text-amber-900", children: "Outside your role" }), _jsxs("p", { className: "mt-1 text-sm text-amber-800", children: ["This page is not part of the ", portalDefinition(user.role).short, " portal."] }), _jsx(Link, { href: "/portal", className: "mt-3 inline-block text-sm font-semibold text-amber-950 underline", children: "Back to your portal" })] }));
    }
    const entries = user.role === "PROPRIETOR"
        ? proprietorNavItems
        : user.userType === "PLATFORM"
            ? platformNavItems
            : navItems;
    const entry = matchEntry(pathname, entries);
    if (!entry || authorization.features.includes(entry.feature)) {
        return _jsx(_Fragment, { children: children });
    }
    return (_jsxs("div", { className: "rounded-lg border border-amber-200 bg-amber-50 p-6", children: [_jsx("h2", { className: "text-base font-semibold text-amber-900", children: tx("alerts.feature-unavailable") }), _jsx("p", { className: "mt-1 text-sm text-amber-800", children: tx("alerts.this-feature-is-disabled-for-your-institution-or-has-been") })] }));
}
