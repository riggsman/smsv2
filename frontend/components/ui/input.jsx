import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import * as React from "react";
import { cn } from "@/lib/utils";
export function Input({ className, type, label, error, ...props }) {
    return (_jsxs("div", { className: "space-y-1", children: [label && _jsx("label", { className: "text-sm font-medium text-gray-700", children: label }), _jsx("input", { type: type, className: cn("flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50", error && "border-destructive", className), ...props }), error && _jsx("p", { className: "text-sm text-destructive", children: error })] }));
}
