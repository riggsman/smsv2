import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect } from "react";
import Link from "next/link";
import { useAuthStore } from "@/lib/store/auth";
import { useNotificationStore } from "@/lib/store/notifications";
import { MobileNav } from "@/components/layout/mobile-nav";
import { NotificationMenu } from "@/components/layout/notification-menu";
import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { portalHome, roleLabel } from "@/lib/access/role-portals";
import styles from "./shell.module.css";
import { useBranding } from "@/lib/branding";
import { TenantScopePicker } from "@/components/layout/tenant-scope";
import { UserMenu } from "@/components/layout/user-menu";
import { BranchSwitcher } from "@/components/layout/branch-switcher";
export function Topbar() {
    const { user } = useAuthStore();
    const { isConnected, fetchNotifications } = useNotificationStore();
    const isPlatform = user?.userType === "PLATFORM";
    const homeHref = portalHome(user?.role);
    const workspaceLabel = roleLabel(user?.role);
    useEffect(() => {
        if (user)
            fetchNotifications();
    }, [user?.userType]);
    const { logoUrl } = useBranding();
    const initials = (user?.name || "U")
        .split(" ")
        .filter(Boolean)
        .map((part) => part[0])
        .join("")
        .slice(0, 2)
        .toUpperCase();
    return (_jsxs("header", { className: styles.topbar, children: [_jsxs("div", { className: styles.brand, children: [_jsx(MobileNav, {}), _jsx(Link, { href: homeHref, className: styles.logo, "aria-label": "EduSphere dashboard", style: logoUrl ? { background: "#fff", padding: 2 } : undefined, children: logoUrl ? _jsx("img", { src: logoUrl, alt: "", style: { width: "100%", height: "100%", objectFit: "contain" } }) : "E" }), _jsxs("span", { children: ["EduSphere", _jsx("span", { className: styles.brandSub, style: { display: "block" }, children: isPlatform
                                    ? tx("navigation.platform-administration")
                                    : user?.institutionName || (user?.schoolId ? `Institution ${user.schoolId}` : tx("navigation.tenant-workspace")) })] })] }), _jsxs("div", { className: styles.topActions, children: [_jsx("span", { className: styles.workspace, children: isPlatform
                            ? tx("navigation.platform-workspace")
                            : workspaceLabel
                                ? `${workspaceLabel} workspace`
                                : tx("navigation.tenant-workspace") }), _jsxs("span", { className: styles.userChip, title: isConnected ? "Connected" : "Offline", children: [_jsx("span", { className: styles.statusDot, style: { background: isConnected ? "#15966b" : "#cbd3dd" } }), user?.name] }), _jsx(TenantScopePicker, {}), _jsx(BranchSwitcher, {}), _jsx(NotificationMenu, {}), _jsx(LanguageSwitcher, {}), _jsx(UserMenu, {})] })] }));
}
