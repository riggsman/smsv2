import { jsx as _jsx } from "react/jsx-runtime";
import { ProprietorProvider } from "@/components/proprietor/context";
export default function ProprietorLayout({ children }) {
    return _jsx(ProprietorProvider, { children: children });
}
