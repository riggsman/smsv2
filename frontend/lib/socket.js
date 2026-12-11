/**
 * WebSocket client for real-time notifications and messaging (SRS NFR-11)
 * Connects to the FastAPI Socket.IO server at /ws
 */
import { io } from 'socket.io-client';
import { useAuthStore } from '@/lib/store/auth';
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
const SOCKET_URL = API_URL.replace(/\/api\/v1\/?$/, '');
let socket = null;
let connectionFailureReported = false;
function socketMessage(err) {
    if (err instanceof Error)
        return err.message || 'Connection failed';
    if (typeof err === 'string' && err.trim())
        return err;
    return 'Connection failed';
}
/**
 * Get or create the Socket.IO client instance.
 * Uses the same origin as the current page (relative URL for same-origin).
 */
export function getSocket() {
    if (!socket) {
        socket = io(SOCKET_URL, {
            transports: ['websocket', 'polling'],
            auth: (cb) => cb({ token: useAuthStore.getState().accessToken || '' }),
            reconnection: true,
            reconnectionAttempts: 10,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000,
            timeout: 20000,
        });
        socket.on('connect', () => {
            connectionFailureReported = false;
            if (socket) {
                console.log('[Socket.IO] Connected:', socket.id);
            }
        });
        socket.on('disconnect', () => {
            console.log('[Socket.IO] Disconnected');
        });
        // A refused notification socket is expected when the API is down.
        // console.error opens the Next.js error overlay, so keep this as a warning.
        const reportConnectionFailure = (err) => {
            if (connectionFailureReported)
                return;
            connectionFailureReported = true;
            console.warn('[Socket.IO] Notifications are offline:', socketMessage(err));
        };
        socket.on('connect_error', reportConnectionFailure);
        socket.on('error', reportConnectionFailure);
    }
    return socket;
}
/**
 * Disconnect the WebSocket connection.
 */
export function disconnectSocket() {
    if (socket) {
        socket.disconnect();
        socket = null;
    }
    connectionFailureReported = false;
}
/**
 * Check if the socket is connected.
 */
export function isSocketConnected() {
    if (socket == null)
        return false;
    return socket.connected;
}
export default socket;
