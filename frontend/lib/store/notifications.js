/**
 * Notification store for real-time notifications via WebSocket (SRS NFR-11)
 * Manages notification state and WebSocket connection for real-time updates.
 */
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { getSocket, disconnectSocket } from '@/lib/socket';
import { api } from '@/lib/api/client';
import { useAuthStore } from '@/lib/store/auth';
let socketHandlersBound = false;
function humanize(value) {
    return value.replace(/_/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase());
}
function buildLogBody(log) {
    if (log.error_message)
        return log.error_message;
    const details = [
        log.channel ? String(log.channel).toUpperCase() : null,
        log.status ? humanize(String(log.status)) : null,
        log.recipient_type
            ? `${humanize(String(log.recipient_type))}${log.recipient_id ? ` #${log.recipient_id}` : ''}`
            : null,
    ].filter(Boolean);
    return details.length ? details.join(' · ') : 'Notification';
}
export const useNotificationStore = create()(persist((set, get) => ({
    notifications: [],
    unreadCount: 0,
    isConnected: false,
    isLoading: false,
    error: null,
    fetchNotifications: async () => {
        set({ isLoading: true, error: null });
        const isPlatform = useAuthStore.getState().user?.userType === 'PLATFORM';
        try {
            if (isPlatform) {
                const data = await api.get('/platform/notifications?limit=50');
                const notifications = (data.items || []).map((n) => ({
                    id: String(n.id),
                    type: n.event_type || 'system',
                    title: n.title || humanize(n.event_type || 'system'),
                    body: n.body || '',
                    data: n.data || n,
                    read: Boolean(n.read_at),
                    created_at: n.created_at || new Date().toISOString(),
                    channel: 'inapp',
                    status: (n.delivery || []).find((entry) => entry.status === 'failed')
                        ? 'failed'
                        : 'sent',
                }));
                set({
                    notifications,
                    unreadCount: typeof data.unread_count === 'number'
                        ? data.unread_count
                        : notifications.filter((n) => !n.read).length,
                });
                return;
            }
            const data = await api.get('/notifications/inbox?limit=50');
            const notifications = (data.items || []).map((n) => ({
                id: String(n.id),
                type: n.event_type || 'system',
                title: n.title || humanize(n.event_type || 'system'),
                body: n.body || '',
                href: n.href || null,
                data: n,
                read: Boolean(n.read_at),
                created_at: n.created_at || new Date().toISOString(),
                channel: 'inapp',
                status: 'sent',
            }));
            set({
                notifications,
                unreadCount: notifications.filter((n) => !n.read).length,
            });
        }
        catch (err) {
            set({ error: err.message || 'Failed to fetch notifications' });
        }
        finally {
            set({ isLoading: false });
        }
    },
    markAsRead: async (notificationId) => {
        const target = get().notifications.find((n) => n.id === notificationId);
        if (!target || target.read)
            return;
        set((state) => ({
            notifications: state.notifications.map((n) => n.id === notificationId ? { ...n, read: true } : n),
            unreadCount: Math.max(0, state.unreadCount - 1),
        }));
        const platform = useAuthStore.getState().user?.userType === 'PLATFORM';
        try {
            await api.post(platform
                ? `/platform/notifications/${notificationId}/read`
                : `/notifications/inbox/${notificationId}/read`);
        }
        catch {
            // Keep the optimistic state; the next refresh reconciles it.
        }
    },
    markAllAsRead: async () => {
        set((state) => ({
            notifications: state.notifications.map((n) => ({ ...n, read: true })),
            unreadCount: 0,
        }));
        const platform = useAuthStore.getState().user?.userType === 'PLATFORM';
        try {
            await api.post(platform ? '/platform/notifications/read-all' : '/notifications/inbox/read-all');
        }
        catch {
            // Keep the optimistic state; the next refresh reconciles it.
        }
    },
    deleteNotification: async (notificationId) => {
        set((state) => {
            const notifications = state.notifications.filter((n) => n.id !== notificationId);
            return {
                notifications,
                unreadCount: notifications.filter((n) => !n.read).length,
            };
        });
        if (useAuthStore.getState().user?.userType === 'PLATFORM') {
            try {
                await api.delete(`/platform/notifications/${notificationId}`);
            }
            catch {
                // Keep the optimistic state; the next refresh reconciles it.
            }
        }
    },
    connectWebSocket: () => {
        const socket = getSocket();
        if (!socket)
            return;
        if (socketHandlersBound) {
            set({ isConnected: socket.connected });
            return;
        }
        socketHandlersBound = true;
        socket.on('connect', () => {
            set({ isConnected: true, error: null });
        });
        socket.on('disconnect', () => {
            set({ isConnected: false });
        });
        socket.on('connect_error', (err) => {
            set({ isConnected: false, error: err.message || 'WebSocket connection error' });
        });
        socket.on('notification', (notification) => {
            get().addNotification({
                id: notification.message_id || notification.id || Date.now().toString(),
                type: notification.event_type || notification.action || 'system',
                title: notification.title || humanize(notification.event_type || 'system'),
                body: notification.message || notification.body || '',
                data: notification,
                read: false,
                created_at: notification.timestamp || new Date().toISOString(),
            });
        });
    },
    disconnectWebSocket: () => {
        disconnectSocket();
        socketHandlersBound = false;
        set({ isConnected: false });
    },
    addNotification: (notification) => {
        set((state) => {
            if (state.notifications.some((n) => n.id === notification.id))
                return {};
            return {
                notifications: [notification, ...state.notifications],
                unreadCount: state.unreadCount + 1,
            };
        });
    },
    clearError: () => {
        set({ error: null });
    },
}), {
    name: 'cbs-notification-storage',
    storage: createJSONStorage(() => localStorage),
    partialize: ((state) => ({
        notifications: state.notifications.slice(0, 50),
        unreadCount: state.notifications.filter((n) => !n.read).length,
    })),
}));
