import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import Link from "next/link";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { PlatformRouteGuard } from "@/components/layout/platform-route-guard";
import { AuthorizationGuard } from "@/components/layout/authorization-guard";
import { PlatformWideGuard, TenantScopeBar } from "@/components/layout/tenant-scope";
import { useEffect } from "react";
import { useInstitutionLiveUpdates } from "@/lib/institution-live";
import { useBackupWatcher } from "@/lib/backups";
import { BackupBanner } from "@/components/backups/backup-banner";
import { getSocket } from "@/lib/socket";
import { useAuthStore } from "@/lib/store/auth";
import { useNotificationStore } from "@/lib/store/notifications";
import { requestAuthorizationRefresh, useAuthorization, } from "@/lib/hooks/use-authorization";
import { useI18n } from "@/components/providers/i18n-provider";
import { api } from "@/lib/api/client";
import styles from "@/components/layout/shell.module.css";
export default function AppLayout({ children, }) {
    const { accessToken, user, authorization, updateLanguage } = useAuthStore();
    const { language, setLanguage } = useI18n();
    useAuthorization();
    useInstitutionLiveUpdates();
    useBackupWatcher();
    const subscription = authorization?.subscription;
    const isExpired = subscription?.state === "EXPIRED_SOFT";
    const showSubscriptionBanner = isExpired || subscription?.state === "EXPIRING_SOON";
    const expiresAt = subscription?.expires_at
        ? new Date(subscription.expires_at).toLocaleDateString(user?.language === "FR" ? "fr-FR" : "en-GB", { dateStyle: "medium" })
        : null;
    useEffect(() => {
        if (!accessToken || !user?.id)
            return;
        let cancelled = false;
        api.get("/auth/me").then((res) => {
            if (cancelled || !res?.user)
                return;
            const serverLanguage = res.user.language;
            if (serverLanguage && serverLanguage !== user.language) {
                updateLanguage(serverLanguage);
                if (serverLanguage !== language)
                    setLanguage(serverLanguage);
            }
        }).catch(() => { });
        return () => {
            cancelled = true;
        };
    }, [accessToken, user?.id, user?.language, language, setLanguage, updateLanguage]);

    useEffect(() => {
        if (!accessToken || !user)
            return;
        const store = useNotificationStore.getState();
        store.connectWebSocket();
        const socket = getSocket();
        socket.on('new_message', (message) => {
            const current = useNotificationStore.getState();
            current.addNotification({
                id: message.message_id || message.id || Date.now().toString(),
                type: 'message',
                title: `New message from ${message.sender_name || 'User'}`,
                body: message.message,
                data: message,
                read: false,
                created_at: message.timestamp || new Date().toISOString(),
            });
        });
        socket.on('authorization_changed', requestAuthorizationRefresh);
        return () => {
            socket.off('new_message');
            socket.off('authorization_changed', requestAuthorizationRefresh);
        };
    }, [accessToken, user]);
    return (_jsxs("div", { className: styles.shell, children: [_jsx(Topbar, {}), _jsx(TenantScopeBar, {}), _jsx(BackupBanner, {}), showSubscriptionBanner && subscription && (_jsx("div", { className: styles.banner, children: _jsxs("div", { className: styles.bannerInner, children: [_jsxs("div", { children: [_jsx("strong", { children: isExpired
                                        ? tx("subscription.your-account-has-expired-resubscribe-or-upgrade-to-restore-downloads")
                                        : tx("common.your-subscription-is-expiring-soon-renew-or-upgrade-to-avoid") }), expiresAt && (_jsxs("div", { children: [tx("common.expiry"), ": ", expiresAt] }))] }), _jsx(Link, { href: subscription.renewal_url || "/subscription", className: styles.bannerAction, children: tx("common.resubscribe-upgrade") })] }) })), _jsxs("div", { className: styles.layout, children: [_jsx(Sidebar, {}), _jsx("main", { className: styles.main, children: _jsx(PlatformRouteGuard, { children: _jsx(AuthorizationGuard, { children: _jsx(PlatformWideGuard, { children: children }) }) }) })] })] }));
}
