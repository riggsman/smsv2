import { jsx as _jsx } from "react/jsx-runtime";
import { PortalGate } from "@/components/portals/gate";
export default function PortalLayout({ children }) {
    return _jsx(PortalGate, { children: children });
}
