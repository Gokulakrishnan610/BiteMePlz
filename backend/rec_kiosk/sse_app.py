"""
Live updates server (Server-Sent Events) for /api/events/stream.

Why a separate tiny async app instead of a Django view:
- A Django sync streaming view under ASGI never sends anything (Django buffers
  the whole infinite generator) and every open page leaks a thread and a Redis
  connection. That breaks after a few hundred students.
- Here each open page costs only a small asyncio task and a queue. Each worker
  process holds ONE Redis connection (pattern subscription) and fans messages
  out in memory, so 5,000 open pages need 2 Redis connections, not 5,000.
- Streams close themselves after STREAM_MAX_SECONDS; the browser's EventSource
  reconnects automatically (with the `retry` delay below, plus jitter). That
  keeps workers healthy and spreads load.

Run:  uvicorn rec_kiosk.sse_app:app --workers 2 --host 127.0.0.1 --port 8102
No Django and no database are used here: the JWT is checked with PyJWT only.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time
import uuid
from urllib.parse import parse_qs

import jwt
import redis.asyncio as aioredis

log = logging.getLogger('sse')

PREFIX = 'rec_kiosk:events:'
REDIS_URL = os.environ.get('REDIS_URL', 'redis://127.0.0.1:6379/0')
JWT_SECRET = os.environ.get('JWT_SECRET', '')
KEEPALIVE_SECONDS = int(os.environ.get('SSE_KEEPALIVE_SECONDS', '20'))
STREAM_MAX_SECONDS = int(os.environ.get('SSE_STREAM_MAX_SECONDS', '600'))
MAX_STREAMS_PER_WORKER = int(os.environ.get('SSE_MAX_STREAMS_PER_WORKER', '6000'))
MAX_SHOPS_PER_STREAM = 20
QUEUE_SIZE = 100


class Hub:
    """One Redis pattern subscription per process, fanned out to local queues."""

    def __init__(self) -> None:
        self.listeners: dict[str, set[asyncio.Queue]] = {}
        self.redis = None
        self.task: asyncio.Task | None = None
        self.streams = 0

    def add(self, channels: list[str], q: asyncio.Queue) -> None:
        for ch in channels:
            self.listeners.setdefault(ch, set()).add(q)

    def remove(self, channels: list[str], q: asyncio.Queue) -> None:
        for ch in channels:
            subs = self.listeners.get(ch)
            if subs is not None:
                subs.discard(q)
                if not subs:
                    self.listeners.pop(ch, None)

    async def start(self) -> None:
        if self.task is None:
            self.task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        backoff = 1
        while True:
            try:
                self.redis = aioredis.from_url(REDIS_URL, decode_responses=True,
                                               health_check_interval=30, socket_keepalive=True)
                pubsub = self.redis.pubsub(ignore_subscribe_messages=True)
                await pubsub.psubscribe(PREFIX + '*')
                log.info('SSE hub subscribed to Redis')
                backoff = 1
                async for msg in pubsub.listen():
                    if msg.get('type') != 'pmessage':
                        continue
                    subs = self.listeners.get(msg.get('channel'))
                    if not subs:
                        continue
                    data = msg.get('data')
                    for q in list(subs):
                        try:
                            q.put_nowait(data)
                        except asyncio.QueueFull:
                            pass  # slow client: drop, it reconnects and re-fetches
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning('SSE hub Redis error: %s (retry in %ss)', exc, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 15)


hub = Hub()


def _user_id_from_token(token: str | None) -> str | None:
    if not token or not JWT_SECRET:
        return None
    try:
        claims = jwt.decode(token.strip(), JWT_SECRET, algorithms=['HS256'])
    except Exception:
        return None
    if claims.get('token_type') not in (None, 'access'):
        return None
    uid = claims.get('user_id')
    return str(uid) if uid else None


def _channels_from_query(query: bytes, headers: dict) -> list[str]:
    params = parse_qs(query.decode('latin-1'))
    shop_ids = []
    for raw in (params.get('shop_ids', [''])[0] or '').split(','):
        raw = raw.strip()
        if not raw:
            continue
        try:
            shop_ids.append(str(uuid.UUID(raw)))
        except ValueError:
            continue
    channels = [f'{PREFIX}shop:{sid}' for sid in shop_ids[:MAX_SHOPS_PER_STREAM]]
    token = params.get('token', [None])[0]
    if not token:
        auth = headers.get('authorization', '')
        if auth.lower().startswith('bearer '):
            token = auth[7:]
    uid = _user_id_from_token(token)
    if uid:
        channels.append(f'{PREFIX}user:{uid}')
    channels.append(f'{PREFIX}shop:global')
    if not shop_ids and not uid:
        channels.append(f'{PREFIX}shop:public')
    return channels


def _event(event_type: str, data: dict) -> bytes:
    return f'event: {event_type}\ndata: {json.dumps(data)}\n\n'.encode()


async def _send_plain(send, status: int, body: bytes) -> None:
    await send({'type': 'http.response.start', 'status': status,
                'headers': [(b'content-type', b'text/plain'), (b'cache-control', b'no-store')]})
    await send({'type': 'http.response.body', 'body': body})


async def app(scope, receive, send):
    if scope['type'] == 'lifespan':
        while True:
            message = await receive()
            if message['type'] == 'lifespan.startup':
                await hub.start()
                await send({'type': 'lifespan.startup.complete'})
            elif message['type'] == 'lifespan.shutdown':
                await send({'type': 'lifespan.shutdown.complete'})
                return

    if scope['type'] != 'http':
        return
    path = scope.get('path', '')
    if path == '/healthz':
        await _send_plain(send, 200, b'ok')
        return
    if path.rstrip('/') != '/api/events/stream':
        await _send_plain(send, 404, b'not found')
        return
    if scope.get('method') not in ('GET', 'HEAD'):
        await _send_plain(send, 405, b'method not allowed')
        return
    if hub.streams >= MAX_STREAMS_PER_WORKER:
        # Browser falls back to polling after a few errors.
        await _send_plain(send, 503, b'busy')
        return

    await hub.start()
    headers = {k.decode('latin-1').lower(): v.decode('latin-1') for k, v in scope.get('headers', [])}
    channels = _channels_from_query(scope.get('query_string', b''), headers)
    q: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_SIZE)
    hub.add(channels, q)
    hub.streams += 1

    disconnected = asyncio.Event()

    async def watch_disconnect():
        while True:
            msg = await receive()
            if msg['type'] == 'http.disconnect':
                disconnected.set()
                return

    watcher = asyncio.create_task(watch_disconnect())
    try:
        await send({'type': 'http.response.start', 'status': 200, 'headers': [
            (b'content-type', b'text/event-stream'),
            (b'cache-control', b'no-cache, no-transform'),
            (b'x-accel-buffering', b'no'),
        ]})
        retry_ms = 3000 + random.randint(0, 4000)
        await send({'type': 'http.response.body', 'more_body': True,
                    'body': f'retry: {retry_ms}\n\n'.encode() + _event('connected', {
                        'channels': len(channels), 'transport': 'sse'})})
        deadline = time.monotonic() + STREAM_MAX_SECONDS + random.randint(0, 120)
        while not disconnected.is_set() and time.monotonic() < deadline:
            getter = asyncio.ensure_future(q.get())
            stopper = asyncio.ensure_future(disconnected.wait())
            done, pending = await asyncio.wait({getter, stopper}, timeout=KEEPALIVE_SECONDS,
                                               return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            if getter in done:
                raw = getter.result()
                try:
                    payload = json.loads(raw)
                    event_type = payload.pop('type', 'message')
                    if event_type == 'ping':
                        continue
                    chunk = _event(event_type, payload)
                except Exception:
                    continue
            elif disconnected.is_set():
                break
            else:
                chunk = b': keepalive\n\n'
            await send({'type': 'http.response.body', 'body': chunk, 'more_body': True})
        if not disconnected.is_set():
            await send({'type': 'http.response.body', 'body': b'', 'more_body': False})
    except (OSError, RuntimeError):
        pass  # client went away mid-write
    finally:
        watcher.cancel()
        hub.remove(channels, q)
        hub.streams -= 1
