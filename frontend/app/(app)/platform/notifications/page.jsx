import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect } from "react";
import Link from "next/link";
import { BellOff, CheckCheck, ExternalLink, Loader2, RefreshCw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuthStore } from "@/lib/store/auth";
import { useNotificationStore } from "@/lib/store/notifications";
import { cn } from "@/lib/utils";
export default function PlatformNotificationsPage() {
    const { user } = useAuthStore();
    const language = user?.language === "EN" ? "EN" : "FR";
    const { notifications, unreadCount, isLoading, error, fetchNotifications, markAsRead, markAllAsRead, deleteNotification, } = useNotificationStore();
    useEffect(() => {
        fetchNotifications();
    }, [fetchNotifications]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex flex-wrap items-start justify-between gap-3", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: tx("navigation.notifications") }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: tx("common.registration-requests-activations-and-platform-alerts") })] }), _jsxs("div", { className: "flex flex-wrap gap-2", children: [_jsxs(Button, { variant: "outline", onClick: fetchNotifications, disabled: isLoading, children: [_jsx(RefreshCw, { className: `mr-2 h-4 w-4 ${isLoading ? "animate-spin" : ""}` }), tx("common.refresh")] }), _jsxs(Button, { variant: "outline", onClick: markAllAsRead, disabled: unreadCount === 0, children: [_jsx(CheckCheck, { className: "mr-2 h-4 w-4" }), tx("common.mark-all-read")] })] })] }), error && (_jsx("div", { className: "rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { className: "flex items-center justify-between text-base", children: [_jsx("span", { children: tx("common.inbox") }), _jsxs(Badge, { variant: unreadCount > 0 ? "destructive" : "secondary", children: [unreadCount, " ", tx("notifications.unread")] })] }) }), _jsx(CardContent, { children: isLoading && notifications.length === 0 ? (_jsxs("div", { className: "flex items-center gap-2 py-10 text-sm text-gray-500", children: [_jsx(Loader2, { className: "h-4 w-4 animate-spin" }), tx("common.loading")] })) : notifications.length === 0 ? (_jsxs("div", { className: "flex flex-col items-center justify-center py-10 text-center", children: [_jsx("span", { className: "flex h-10 w-10 items-center justify-center rounded-full bg-gray-100 text-gray-400", children: _jsx(BellOff, { className: "h-5 w-5" }) }), _jsx("p", { className: "mt-3 text-sm font-medium text-gray-700", children: tx("notifications.no-notifications") }), _jsx("p", { className: "mt-1 text-xs text-gray-500", children: tx("notifications.new-requests-and-activations-will-appear-here") })] })) : (_jsx("div", { className: "divide-y", children: notifications.map((notification) => {
                                const link = typeof notification.data?.link === "string"
                                    ? notification.data.link
                                    : null;
                                return (_jsxs("div", { className: cn("flex flex-col gap-2 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start sm:justify-between", !notification.read && "bg-blue-50/40"), children: [_jsxs("button", { type: "button", onClick: () => markAsRead(notification.id), className: "min-w-0 flex-1 text-left", children: [_jsx("p", { className: cn("text-sm", notification.read
                                                        ? "font-medium text-gray-700"
                                                        : "font-semibold text-gray-900"), children: notification.title }), _jsx("p", { className: "mt-1 text-sm text-gray-600", children: notification.body }), _jsx("p", { className: "mt-1 text-xs text-gray-400", children: new Date(notification.created_at).toLocaleString() })] }), _jsxs("div", { className: "flex shrink-0 items-center gap-2", children: [link && (_jsx(Button, { variant: "outline", size: "sm", asChild: true, children: _jsxs(Link, { href: link, children: [_jsx(ExternalLink, { className: "mr-1 h-3.5 w-3.5" }), tx("common.open")] }) })), _jsx(Button, { variant: "ghost", size: "icon", onClick: () => deleteNotification(notification.id), "aria-label": tx("common.delete-notification"), children: _jsx(Trash2, { className: "h-4 w-4" }) })] })] }, notification.id));
                            }) })) })] })] }));
}
