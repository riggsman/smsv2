import { jsx as _jsx, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/store/auth";
// /profile: every signed-in user's own profile and language.
const PLATFORM_ALLOWED_PREFIXES = ["/dashboard", "/platform", "/profile"];
export function PlatformRouteGuard({ children }) {
    const pathname = usePathname();
    const router = useRouter();
    const { user } = useAuthStore();
    const isPlatform = user?.userType === "PLATFORM";
    const isAllowed = !isPlatform || PLATFORM_ALLOWED_PREFIXES.some((prefix) => pathname.startsWith(prefix));
    useEffect(() => {
        if (!isAllowed) {
            router.replace("/dashboard");
        }
    }, [isAllowed, router]);
    if (!isAllowed) {
        return (_jsx("div", { className: "rounded-lg border bg-white p-6 text-sm text-gray-600", children: tx("alerts.platform-administrators-cannot-access-school-scoped-data") }));
    }
    return _jsx(_Fragment, { children: children });
}
