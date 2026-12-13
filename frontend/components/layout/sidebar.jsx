import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { useAuthStore } from "@/lib/store/auth";
import { getNavItems, isNavActive } from "@/components/layout/nav-items";
import { roleLabel } from "@/lib/access/role-portals";
import { useI18n } from "@/components/providers/i18n-provider";
import styles from "./shell.module.css";
export function Sidebar() {
    const router = useRouter();
    const pathname = usePathname();
    const { user, clearSession, authorization } = useAuthStore();
    // Translate in render so labels follow the language switch immediately.
    const { tr } = useI18n();
    const initials = (user?.name || "U")
        .split(" ")
        .filter(Boolean)
        .map((part) => part[0])
        .join("")
        .slice(0, 2)
        .toUpperCase();
    const isPlatform = user?.userType === "PLATFORM";
    const items = getNavItems(user?.userType, user?.role, authorization?.features, authorization?.navigation, user?.institutionTypeCode);
    const groups = items.reduce((acc, item) => {
        const existing = acc.find((group) => group.label === item.group);
        if (existing)
            existing.items.push(item);
        else
            acc.push({ label: item.group, items: [item] });
        return acc;
    }, []);
    const handleLogout = () => {
        clearSession();
        document.cookie = "access_token=; path=/; max-age=0; sameSite=lax";
        router.replace("/login");
    };
    return (_jsxs("aside", { className: styles.sidebar, children: [_jsx("nav", { className: styles.nav, "aria-label": tx("navigation.main-navigation"), children: groups.map((group) => (_jsxs("div", { children: [_jsx("div", { className: styles.sideLabel, children: tr(group.label) }), group.items.map((item) => {
                            const Icon = item.icon;
                            const active = isNavActive(pathname, item.href);
                            return (_jsxs(Link, { href: item.href, className: `${styles.navItem} ${active ? styles.navItemActive : ""}`, children: [_jsx("span", { className: styles.navIcon, children: _jsx(Icon, { size: 16, "aria-hidden": "true" }) }), _jsx("span", { className: styles.navText, children: tr(item.label) })] }, item.key));
                        })] }, group.label))) }), _jsxs("div", { className: styles.sideFoot, children: [_jsxs("div", { className: styles.userBox, children: [_jsx("span", { className: styles.userBoxAvatar, children: initials }), _jsxs("div", { style: { minWidth: 0 }, children: [_jsx("div", { style: { overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }, children: user?.name ?? tr("User") }), _jsx("div", { style: { opacity: 0.75, fontSize: 10 }, children: tr(isPlatform ? "PLATFORM ADMIN" : roleLabel(user?.role) ?? "TENANT WORKSPACE") })] })] }), _jsxs("button", { type: "button", onClick: handleLogout, className: styles.logout, children: [_jsx(LogOut, { size: 14, "aria-hidden": "true" }), _jsx("span", { children: tx("auth.log-out") })] })] })] }));
}
