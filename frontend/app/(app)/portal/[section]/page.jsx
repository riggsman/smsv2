import { jsx as _jsx } from "react/jsx-runtime";
import { useParams } from "next/navigation";
import { FamilySection } from "@/components/family/views";
import { PortalSection } from "@/components/portals/views";
import { isFamilyRole } from "@/lib/access/role-portals";
import { useAuthStore } from "@/lib/store/auth";
export default function PortalSectionPage() {
    const params = useParams();
    const role = useAuthStore((state) => state.user?.role);
    const section = params.section || "";
    if (isFamilyRole(role))
        return _jsx(FamilySection, { section: section });
    return _jsx(PortalSection, { section: section });
}
