import { jsx as _jsx } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
export default function AppLoading() {
    return (_jsx("div", { className: "grid min-h-[40vh] place-items-center px-6 text-sm text-gray-500", children: tx("auth.opening-your-dashboard") }));
}
