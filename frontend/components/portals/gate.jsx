import { jsx as _jsx } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { isFamilyRole } from "@/lib/access/role-portals";
import { FamilyProvider } from "@/components/family/context";
import { PortalProvider } from "@/components/portals/context";
import styles from "@/components/proprietor/proprietor.module.css";
export function PortalGate({ children }) {
    const role = useAuthStore((state) => state.user?.role);
    const [hydrated, setHydrated] = useState(false);
    useEffect(() => {
        setHydrated(useAuthStore.persist.hasHydrated());
        return useAuthStore.persist.onFinishHydration(() => setHydrated(true));
    }, []);
    if (!hydrated)
        return _jsx("div", { className: styles.empty, children: "Loading your portal\u2026" });
    if (isFamilyRole(role))
        return _jsx(FamilyProvider, { children: children });
    return _jsx(PortalProvider, { children: children });
}
