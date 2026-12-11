import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Award, Bell, BellOff, CalendarX, CheckCheck, ClipboardList, Clock, CreditCard, GraduationCap, Info, Loader2, MessageSquare, UserCheck, X, } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { useNotificationStore } from "@/lib/store/notifications";
import { cn } from "@/lib/utils";
const icons = {
    absence_recorded: CalendarX,
    payment_confirmed: CreditCard,
    results_published: GraduationCap,
    promotion_decision: Award,
    timetable_changed: Clock,
    registration_approved: UserCheck,
    registration_requested: ClipboardList,
    invitation_accepted: UserCheck,
    message: MessageSquare,
    system: Info,
};
function formatRelativeTime(value, language) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime()))
        return "";
    const diff = (date.getTime() - Date.now()) / 1000;
    const formatter = new Intl.RelativeTimeFormat(language === "FR" ? "fr" : "en", {
        numeric: "auto",
    });
    const absolute = Math.abs(diff);
    if (absolute < 60)
        return formatter.format(Math.round(diff), "second");
    if (absolute < 3600)
        return formatter.format(Math.round(diff / 60), "minute");
    if (absolute < 86400)
        return formatter.format(Math.round(diff / 3600), "hour");
    return formatter.format(Math.round(diff / 86400), "day");
}
function NotificationRow({ notification, language, onRead, onDelete, }) {
    const Icon = icons[notification.type] ?? Bell;
    const failed = notification.status === "failed";
    return (_jsxs("div", { className: cn("group relative flex items-start border-b last:border-b-0", notification.read ? "bg-white" : "bg-blue-50/60", "hover:bg-gray-50"), children: [_jsxs("button", { type: "button", onClick: () => onRead(notification.id), className: "flex min-w-0 flex-1 items-start gap-3 px-4 py-3 text-left", children: [_jsx("span", { className: cn("mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full", failed
                            ? "bg-red-100 text-red-600"
                            : notification.read
                                ? "bg-gray-100 text-gray-500"
                                : "bg-blue-100 text-blue-600"), children: _jsx(Icon, { className: "h-4 w-4", "aria-hidden": "true" }) }), _jsxs("span", { className: "min-w-0 flex-1", children: [_jsxs("span", { className: "flex items-start justify-between gap-2", children: [_jsx("span", { className: cn("truncate text-sm", notification.read ? "font-medium text-gray-700" : "font-semibold text-gray-900"), children: notification.title }), !notification.read && (_jsx("span", { className: "mt-1.5 h-2 w-2 shrink-0 rounded-full bg-blue-600", "aria-label": "Non lue" }))] }), _jsx("span", { className: "mt-0.5 line-clamp-2 block text-xs leading-5 text-gray-600", children: notification.body }), notification.href ? (_jsx("span", { className: "mt-1 block text-xs font-semibold text-blue-600", onClick: (event) => {
                        event.stopPropagation();
                        void api.download(notification.href, "receipt.pdf");
                    }, children: "Download receipt" })) : null, _jsx("span", { className: "mt-1 block text-[11px] text-gray-400", children: formatRelativeTime(notification.created_at, language) })] })] }), _jsx("button", { type: "button", onClick: () => onDelete(notification.id), className: "mr-2 mt-3 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-gray-400 transition-colors hover:bg-gray-200 hover:text-gray-700 sm:opacity-0 sm:group-hover:opacity-100 sm:focus:opacity-100", "aria-label": tx("common.delete-notification"), children: _jsx(X, { className: "h-3.5 w-3.5", "aria-hidden": "true" }) })] }));
}
export function NotificationMenu() {
    const { user } = useAuthStore();
    const { notifications, unreadCount, isLoading, error, fetchNotifications, markAsRead, markAllAsRead, deleteNotification, clearError, } = useNotificationStore();
    const [open, setOpen] = useState(false);
    const containerRef = useRef(null);
    const language = user?.language === "EN" ? "EN" : "FR";
    const isPlatform = user?.userType === "PLATFORM";
    useEffect(() => {
        if (!open)
            return;
        const onPointerDown = (event) => {
            if (containerRef.current && !containerRef.current.contains(event.target)) {
                setOpen(false);
            }
        };
        const onKeyDown = (event) => {
            if (event.key === "Escape")
                setOpen(false);
        };
        document.addEventListener("mousedown", onPointerDown);
        document.addEventListener("keydown", onKeyDown);
        return () => {
            document.removeEventListener("mousedown", onPointerDown);
            document.removeEventListener("keydown", onKeyDown);
        };
    }, [open]);
    const visibleNotifications = useMemo(() => notifications.slice(0, 10), [notifications]);
    const labels = {
        title: tx("navigation.notifications"),
        unread: language === "FR"
            ? unreadCount === 1
                ? "1 non lue"
                : `${unreadCount} non lues`
            : unreadCount === 1
                ? "1 unread"
                : `${unreadCount} unread`,
        markAll: tx("notifications.mark-all-read"),
        emptyTitle: tx("notifications.no-notifications"),
        emptyBody: tx("common.new-notifications-will-appear-here"),
        loading: tx("common.loading-notifications"),
        retry: tx("common.retry"),
        viewAll: isPlatform
            ? tx("common.view-all-notifications")
            : tx("common.view-all-logs"),
        open: tx("common.open-notifications"),
        close: tx("common.close-notifications"),
    };
    return (_jsxs("div", { className: "relative", ref: containerRef, children: [_jsxs(Button, { variant: "ghost", size: "icon", onClick: () => setOpen((prev) => !prev), className: "relative", "aria-label": labels.open, "aria-haspopup": "dialog", "aria-expanded": open, "aria-controls": "notification-panel", children: [_jsx(Bell, { className: "h-5 w-5", "aria-hidden": "true" }), unreadCount > 0 && (_jsx(Badge, { variant: "destructive", className: "absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 py-0 text-[10px] leading-none", children: unreadCount > 9 ? "9+" : unreadCount }))] }), open && (_jsxs(_Fragment, { children: [_jsx("button", { type: "button", className: "fixed inset-0 z-40 cursor-default", onClick: () => setOpen(false), "aria-label": labels.close, tabIndex: -1 }), _jsxs("div", { id: "notification-panel", role: "dialog", "aria-label": labels.title, className: "absolute right-0 top-12 z-50 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border bg-white shadow-xl", children: [_jsxs("div", { className: "flex items-start justify-between gap-3 border-b px-4 py-3", children: [_jsxs("div", { children: [_jsx("p", { className: "text-sm font-semibold text-gray-900", children: labels.title }), _jsx("p", { className: "text-xs text-gray-500", children: labels.unread })] }), unreadCount > 0 && (_jsxs("button", { type: "button", onClick: markAllAsRead, className: "inline-flex items-center gap-1 text-xs font-medium text-blue-600 transition-colors hover:text-blue-700", children: [_jsx(CheckCheck, { className: "h-3.5 w-3.5", "aria-hidden": "true" }), labels.markAll] }))] }), error && (_jsxs("div", { className: "flex items-center justify-between gap-2 bg-red-50 px-4 py-2 text-xs text-red-700", children: [_jsx("span", { className: "min-w-0 truncate", children: error }), _jsx("button", { type: "button", onClick: () => {
                                            clearError();
                                            fetchNotifications();
                                        }, className: "shrink-0 font-semibold underline", children: labels.retry })] })), _jsx("div", { className: "max-h-96 overflow-y-auto", children: isLoading && notifications.length === 0 ? (_jsxs("div", { className: "flex items-center justify-center gap-2 px-4 py-10 text-sm text-gray-500", children: [_jsx(Loader2, { className: "h-4 w-4 animate-spin", "aria-hidden": "true" }), labels.loading] })) : visibleNotifications.length === 0 ? (_jsxs("div", { className: "flex flex-col items-center justify-center px-6 py-10 text-center", children: [_jsx("span", { className: "flex h-10 w-10 items-center justify-center rounded-full bg-gray-100 text-gray-400", children: _jsx(BellOff, { className: "h-5 w-5", "aria-hidden": "true" }) }), _jsx("p", { className: "mt-3 text-sm font-medium text-gray-700", children: labels.emptyTitle }), _jsx("p", { className: "mt-1 text-xs text-gray-500", children: labels.emptyBody })] })) : (visibleNotifications.map((notification) => (_jsx(NotificationRow, { notification: notification, language: language, onRead: markAsRead, onDelete: deleteNotification }, notification.id)))) }), _jsxs(Link, { href: isPlatform ? "/platform/notifications" : "/notifications/logs", onClick: () => setOpen(false), className: "flex items-center justify-center gap-2 border-t px-4 py-3 text-sm font-medium text-blue-600 transition-colors hover:bg-gray-50", children: [labels.viewAll, _jsx(ArrowRight, { className: "h-4 w-4", "aria-hidden": "true" })] })] })] }))] }));
}
