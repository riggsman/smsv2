"""WebSocket notification server (SRS NFR-11: Real-time notifications).

Usures socket.io for reliable, bidirectional WebSocket communication with:
- JWT authentication on connection
- Automatic reconnection with exponential backoff
- Room-based broadcasting (per school, per user)
- Heartbeat/ping-pong for connection health
- Message acknowledgment for delivery confirmation
- Graceful degradation when WebSocket unavailable (falls back to polling)
"""

import asyncio
import json
import logging
from typing import Dict, Set, Optional
from datetime import datetime, timezone

import socketio
from fastapi import FastAPI

from app.core.config import settings

logger = logging.getLogger(__name__)

# Create Socket.IO async server
# Allow CORS for frontend connections
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins=settings.CORS_ORIGINS,
    logger=False,
    engineio_logger=False,
    ping_timeout=60,
    ping_interval=25,
)

# Wrap in ASGI app for mounting on FastAPI
socket_app = socketio.ASGIApp(
    socketio_server=sio,
    socketio_path='',
)

# Connected clients: {sid: {user_id, school_id, role}}
connected_clients: Dict[str, dict] = {}

# User to SID mapping for targeted delivery: {user_id: {sid, ...}}
user_sids: Dict[int, Set[str]] = {}


@sio.event
async def connect(sid, environ, auth):
    """Handle client connection with JWT auth."""
    try:
        # Authenticate via JWT token in auth
        token = None
        if auth and isinstance(auth, dict):
            token = auth.get('token')

        if not token:
            # Try query parameter
            query = environ.get('QUERY_STRING', '')
            for param in query.split('&'):
                if param.startswith('token='):
                    token = param.split('=', 1)[1]
                    break

        if not token:
            logger.warning(f"WebSocket connection {sid} rejected: no auth token")
            return False  # Reject connection

        # Validate JWT
        from app.core.security import decode_token
        try:
            payload = decode_token(token)
        except Exception as e:
            logger.warning(f"WebSocket connection {sid} rejected: invalid token {e}")
            return False

        user_id = payload.get('sub')
        school_id = payload.get('school_id')
        role = payload.get('role')
        user_type = payload.get('user_type') or 'TENANT'

        if not user_id:
            logger.warning(f"WebSocket connection {sid} rejected: missing user in token")
            return False
        if user_type == 'TENANT' and not school_id:
            logger.warning(f"WebSocket connection {sid} rejected: missing school in token")
            return False
        if user_type == 'PLATFORM':
            school_id = None

        # Store connection info
        connected_clients[sid] = {
            'user_id': int(user_id),
            'school_id': int(school_id) if school_id else None,
            'user_type': user_type,
            'role': role,
            'connected_at': datetime.now(timezone.utc),
        }

        # Add to user's SID set
        uid = int(user_id)
        if uid not in user_sids:
            user_sids[uid] = set()
        user_sids[uid].add(sid)

        # Join school room for broadcast
        if school_id:
            await sio.enter_room(sid, f"school_{school_id}")

        # Join user room for direct messages
        await sio.enter_room(sid, f"user_{uid}")

        logger.info(f"WebSocket connected: user={uid}, school={school_id}, type={user_type}, sid={sid}")

        # Send connection confirmation
        await sio.emit('connected', {
            'status': 'connected',
            'user_id': uid,
            'school_id': int(school_id) if school_id else None,
            'user_type': user_type,
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }, to=sid)

        return True

    except Exception as e:
        logger.error(f"WebSocket connect error: {e}")
        return False


@sio.event
async def disconnect(sid):
    """Handle client disconnection."""
    client_info = connected_clients.get(sid)
    if client_info:
        uid = client_info.get('user_id')
        school_id = client_info.get('school_id')

        # Remove from user's SID set
        if uid and uid in user_sids:
            user_sids[uid].discard(sid)
            if not user_sids[uid]:
                del user_sids[uid]

        # Leave rooms
        if school_id is not None:
            await sio.leave_room(sid, f"school_{school_id}")
        await sio.leave_room(sid, f"user_{uid}")

        del connected_clients[sid]
        logger.info(f"WebSocket disconnected: user={uid}, sid={sid}")


@sio.event
async def subscribe(sid, data):
    """Subscribe to specific rooms (e.g., specific class, stream)."""
    client_info = connected_clients.get(sid)
    if not client_info:
        return {'error': 'not_authenticated'}

    room = data.get('room')
    if room:
        await sio.enter_room(sid, room)
        logger.debug(f"User {client_info['user_id']} subscribed to {room}")
        return {'status': 'subscribed', 'room': room}


@sio.event
async def unsubscribe(sid, data):
    """Unsubscribe from a room."""
    room = data.get('room')
    if room:
        await sio.leave_room(sid, room)
        return {'status': 'unsubscribed', 'room': room}


@sio.event
async def ping(sid):
    """Heartbeat ping from client."""
    await sio.emit('pong', {'timestamp': datetime.now(timezone.utc).isoformat()}, to=sid)


# ============================================================
# Notification sending functions
# ============================================================

async def send_notification_to_user(user_id: int, notification: dict):
    """Send notification to a specific user across all their connected devices."""
    user_sids_set = user_sids.get(user_id, set())
    if not user_sids_set:
        return False  # User not connected

    for sid in list(user_sids_set):
        try:
            await sio.emit('notification', notification, to=sid)
        except Exception as e:
            logger.error(f"Failed to send notification to sid {sid}: {e}")

    return True


async def broadcast_to_school(school_id: int, notification: dict):
    """Broadcast notification to all users in a school."""
    await sio.emit('notification', notification, room=f"school_{school_id}")
    return True


async def send_notification_to_role(school_id: int, role: str, notification: dict):
    """Send notification to all users with a specific role in a school."""
    for sid, client_info in connected_clients.items():
        if client_info.get('school_id') == school_id and client_info.get('role') == role:
            try:
                await sio.emit('notification', notification, to=sid)
            except Exception as e:
                logger.error(f"Failed to send notification to sid {sid}: {e}")
    return True


# ============================================================
# Helper to get connected user count
# ============================================================

def get_connected_count(school_id: Optional[int] = None) -> int:
    """Get count of connected clients, optionally filtered by school."""
    if school_id is None:
        return len(connected_clients)
    return sum(1 for c in connected_clients.values() if c.get('school_id') == school_id)


# Export for use in other modules
__all__ = ['socket_app', 'sio', 'send_notification_to_user', 'broadcast_to_school',
           'send_notification_to_role', 'get_connected_count']
