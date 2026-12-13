import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, Menu, X } from "lucide-react";
import { getNavItems } from "@/components/layout/nav-items";
import { portalHome, roleLabel } from "@/lib/access/role-portals";
import { useI18n } from "@/components/providers/i18n-provider";
import { NavItem } from "@/components/layout/nav-item";
import { useAuthStore } from "@/lib/store/auth";
export function MobileNav() {
    const [open, setOpen] = useState(false);
    const pathname = usePathname();
    const router = useRouter();
    const { user, clearSession, authorization } = useAuthStore();
    const { tr } = useI18n();
    useEffect(() => {
        setOpen(false);
    }, [pathname]);
    useEffect(() => {
        if (!open)
            return;
        const onKeyDown = (event) => {
            if (event.key === "Escape")
                setOpen(false);
        };
        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = "hidden";
        document.addEventListener("keydown", onKeyDown);
        return () => {
            document.removeEventListener("keydown", onKeyDown);
            document.body.style.overflow = previousOverflow;
        };
    }, [open]);
    const initials = (user?.name || "U")
        .split(" ")
        .filter(Boolean)
        .map((part) => part[0])
        .join("")
        .slice(0, 2)
        .toUpperCase();
    const handleLogout = () => {
        clearSession();
        document.cookie = "access_token=; path=/; max-age=0; sameSite=lax";
        setOpen(false);
        router.replace("/login");
    };
    return (_jsxs(_Fragment, { children: [_jsx("button", { type: "button", onClick: () => setOpen(true), className: "inline-flex h-10 w-10 items-center justify-center rounded-md text-gray-600 transition-colors hover:bg-gray-100 md:hidden", "aria-label": tx("navigation.open-menu"), "aria-expanded": open, "aria-controls": "mobile-nav", children: _jsx(Menu, { className: "h-5 w-5", "aria-hidden": "true" }) }), open && (_jsxs("div", { className: "fixed inset-0 z-50 md:hidden", children: [_jsx("button", { type: "button", className: "absolute inset-0 bg-black/40", onClick: () => setOpen(false), "aria-label": tx("navigation.close-menu"), tabIndex: -1 }), _jsxs("aside", { id: "mobile-nav", role: "dialog", "aria-modal": "true", "aria-label": tx("navigation.main-navigation"), className: "absolute left-0 top-0 flex h-full w-72 max-w-[85vw] flex-col bg-white shadow-xl", children: [_jsxs("div", { className: "flex h-14 items-center justify-between border-b px-4", children: [_jsxs(Link, { href: portalHome(user?.role), className: "flex items-center gap-3", onClick: () => setOpen(false), children: [_jsx("span", { className: "flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-[10px] font-bold text-white", children: "CBS" }), _jsxs("span", { className: "min-w-0", children: [_jsx("span", { className: "block truncate text-sm font-semibold text-gray-900", children: "CBS" }), _jsx("span", { className: "block truncate text-xs text-gray-500", children: user?.userType === "PLATFORM"
                                                            ? tr("Platform")
                                                            : user?.institutionName ||
                                                                (user?.schoolId ? `${tr("Institution")} ${user.schoolId}` : tr("Institution")) })] })] }), _jsx("button", { type: "button", onClick: () => setOpen(false), className: "inline-flex h-9 w-9 items-center justify-center rounded-md text-gray-500 transition-colors hover:bg-gray-100", "aria-label": tx("navigation.close-menu"), children: _jsx(X, { className: "h-5 w-5", "aria-hidden": "true" }) })] }), _jsx("nav", { className: "flex-1 space-y-1 overflow-y-auto p-3", "aria-label": tx("navigation.main-navigation"), onClick: () => setOpen(false), children: getNavItems(user?.userType, user?.role, authorization?.features, authorization?.navigation, user?.institutionTypeCode).map((item) => (_jsx(NavItem, { item: item }, item.key))) }), _jsxs("div", { className: "border-t p-3", children: [_jsxs("div", { className: "mb-3 flex items-center gap-3 rounded-lg bg-gray-50 px-3 py-2", children: [_jsx("span", { className: "flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-100 text-xs font-semibold text-blue-700", children: initials }), _jsxs("div", { className: "min-w-0", children: [_jsx("p", { className: "truncate text-sm font-medium text-gray-900", children: user?.name ?? tr("User") }), _jsx("p", { className: "truncate text-xs text-gray-500", children: tr(user?.userType === "PLATFORM" ? "PLATFORM ADMIN" : roleLabel(user?.role) ?? user?.role?.replace(/_/g, " ") ?? "") })] })] }), _jsxs("button", { type: "button", onClick: handleLogout, className: "flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-red-600 transition-colors hover:bg-red-50", children: [_jsx(LogOut, { className: "h-4 w-4", "aria-hidden": "true" }), _jsx("span", { children: tx("auth.log-out") })] })] })] })] }))] }));
}
