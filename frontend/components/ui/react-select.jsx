import { jsx as _jsx } from "react/jsx-runtime";
import dynamic from "next/dynamic";
const LazySelect = dynamic(() => import("react-select").then((mod) => mod.default), {
    ssr: false,
    loading: () => (_jsx("div", { className: "h-10 w-full rounded-md border border-input bg-gray-50", "aria-hidden": "true" })),
});
export default function Select(props) {
    return _jsx(LazySelect, { ...props });
}
