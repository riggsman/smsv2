import { jsx as _jsx } from "react/jsx-runtime";
import { FamilyHome } from "@/components/family/views";
import { PortalHome } from "@/components/portals/views";
import { isFamilyRole } from "@/lib/access/role-portals";
import { useAuthStore } from "@/lib/store/auth";
export default function PortalPage() {
    const role = useAuthStore((state) => state.user?.role);
    if (isFamilyRole(role))
        return _jsx(FamilyHome, {});
    return _jsx(PortalHome, {});
}
