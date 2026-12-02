import asyncio
import base64
import secrets
import time
from typing import Any

import httpx

from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


def _emit_langfuse_generation(
    settings: Settings,
    workflow_name: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    output_text: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Fire-and-forget async OpenTelemetry OTLP trace export to Langfuse Cloud over HTTPS."""
    if (
        settings.app_env == "test"
        or not settings.langfuse_public_key
        or not settings.langfuse_secret_key
    ):
        return

    end_ns = time.time_ns()
    start_ns = max(0, end_ns - int(latency_ms * 1_000_000))
    trace_id = secrets.token_hex(16)
    span_id = secrets.token_hex(8)
    auth_raw = f"{settings.langfuse_public_key}:{settings.langfuse_secret_key}".encode()
    auth_header = f"Basic {base64.b64encode(auth_raw).decode('ascii')}"
    url = f"{settings.langfuse_host.rstrip('/')}/api/public/otel/v1/traces"

    attributes = [
        {"key": "gen_ai.system", "value": {"stringValue": str((metadata or {}).get("provider", "llm"))}},
        {"key": "gen_ai.request.model", "value": {"stringValue": model}},
        {"key": "gen_ai.usage.input_tokens", "value": {"intValue": str(prompt_tokens)}},
        {"key": "gen_ai.usage.output_tokens", "value": {"intValue": str(completion_tokens)}},
        {"key": "langfuse.observation.type", "value": {"stringValue": "generation"}},
        {"key": "langfuse.observation.input", "value": {"stringValue": user_prompt[:3000]}},
        {"key": "langfuse.observation.output", "value": {"stringValue": output_text[:3000]}},
        {"key": "langfuse.trace.name", "value": {"stringValue": workflow_name}},
    ]

    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": settings.app_name}},
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "hiring-platform.llm_gateway"},
                        "spans": [
                            {
                                "traceId": trace_id,
                                "spanId": span_id,
                                "name": workflow_name,
                                "kind": 3,
                                "startTimeUnixNano": str(start_ns),
                                "endTimeUnixNano": str(end_ns),
                                "attributes": attributes,
                            }
                        ],
                    }
                ],
            }
        ]
    }

    async def _send() -> None:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    url,
                    headers={"Authorization": auth_header, "Content-Type": "application/json"},
                    json=payload,
                )
                if not resp.is_success:
                    logger.warning("langfuse_otel_export_failed", status=resp.status_code)
        except Exception as exc:
            logger.warning("langfuse_otel_export_error", error=str(exc))

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_send())
    except RuntimeError:
        pass


def emit_langfuse_generation(
    workflow_name: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    output_text: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    settings: Settings | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    _emit_langfuse_generation(
        settings=settings or get_settings(),
        workflow_name=workflow_name,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        output_text=output_text,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
        metadata=metadata,
    )
