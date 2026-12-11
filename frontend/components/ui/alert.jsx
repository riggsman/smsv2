import { jsx as _jsx } from "react/jsx-runtime";
import * as React from "react";
import { cn } from "@/lib/utils";
export function Alert({ variant = "default", className, ...props }) {
    return (_jsx("div", { className: cn("relative w-full rounded-l-lg border p-4 [&>svg+div]:translate-y-[-3px] [&>svg]:absolute [&>svg]:left-4 [&>svg]:top-4 [&>svg]:text-current [&>svg+div]:pl-10", variant === "destructive" && "border-destructive/50 bg-destructive text-destructive-foreground [&>svg]:text-destructive", className), ...props }));
}
export function AlertDescription({ className, ...props }) {
    return _jsx("div", { className: cn("text-sm [&_p]:leading-relaxed", className), ...props });
}
