import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncGenerator
from typing import Any

import redis.asyncio as aioredis

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


class JobEventBus:
    """
    Hybrid SSE event bus:
    - Uses Redis Pub/Sub when TASK_BACKEND=arq (multi-container production)
    - Uses in-memory asyncio.Queue when TASK_BACKEND=inline (zero-Docker local dev)
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)

    @staticmethod
    def _channel(job_id: str) -> str:
        return f"hiring_ai:job_events:{job_id}"

    async def publish(self, job_id: str, event_type: str, payload: dict[str, Any]) -> None:
        event = {"type": event_type, "payload": payload}
        settings = get_settings()
        if settings.task_backend == "arq":
            try:
                client = aioredis.from_url(settings.redis_url, decode_responses=True)
                try:
                    await client.publish(self._channel(job_id), json.dumps(event))
                finally:
                    await client.aclose()
                return
            except Exception as exc:
                logger.warning("redis_pubsub_publish_fallback", error=str(exc))

        for queue in list(self._subscribers.get(job_id, [])):
            await queue.put(event)

    async def subscribe(self, job_id: str) -> AsyncGenerator[str, None]:
        settings = get_settings()
        if settings.task_backend == "arq":
            try:
                client = aioredis.from_url(settings.redis_url, decode_responses=True)
                pubsub = client.pubsub()
                await pubsub.subscribe(self._channel(job_id))
                try:
                    yield json.dumps({"type": "connected", "payload": {"job_id": job_id, "mode": "redis"}})
                    while True:
                        msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=20.0)
                        if msg and msg.get("data"):
                            yield str(msg["data"])
                        else:
                            yield json.dumps({"type": "heartbeat", "payload": {}})
                finally:
                    await pubsub.unsubscribe(self._channel(job_id))
                    await pubsub.aclose()
                    await client.aclose()
                return
            except Exception as exc:
                logger.warning("redis_pubsub_subscribe_fallback", error=str(exc))

        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers[job_id].append(queue)
        try:
            yield json.dumps({"type": "connected", "payload": {"job_id": job_id, "mode": "inline"}})
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield json.dumps(event)
                except TimeoutError:
                    yield json.dumps({"type": "heartbeat", "payload": {}})
        finally:
            if queue in self._subscribers.get(job_id, []):
                self._subscribers[job_id].remove(queue)


event_bus = JobEventBus()
