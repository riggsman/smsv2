import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { isNavActive } from "@/components/layout/nav-items";
import { useI18n } from "@/components/providers/i18n-provider";
export function NavItem({ item }) {
    const pathname = usePathname();
    const { tr } = useI18n();
    const isActive = isNavActive(pathname, item.href);
    const Icon = item.icon;
    return (_jsxs(Link, { href: item.href, "aria-current": isActive ? "page" : undefined, className: cn("flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors", isActive
            ? "bg-blue-50 text-blue-700"
            : "text-gray-600 hover:bg-gray-100 hover:text-gray-900"), children: [_jsx(Icon, { className: "h-4 w-4 shrink-0", "aria-hidden": "true" }), _jsx("span", { className: "truncate", children: tr(item.label) })] }));
}
