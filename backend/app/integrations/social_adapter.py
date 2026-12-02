import re

import httpx

from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


def _strip_markdown(text: str) -> str:
    cleaned = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"_(.*?)_", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
    cleaned = re.sub(r"^\s*[-*]\s+", "• ", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _parse_facebook_error(resp: httpx.Response) -> str:
    try:
        err = resp.json().get("error", {})
        code = err.get("code")
        msg = err.get("message") or resp.text[:250]
        if code == 190:
            return (
                f"Facebook access token has expired or is invalid ({msg}). "
                "Please generate a fresh Page Access Token and update PAGE_TOKEN in .env."
            )
        return f"Facebook Graph API error ({resp.status_code}, code {code}): {msg}"
    except Exception:
        return f"Facebook Graph API error ({resp.status_code}): {resp.text[:250]}"


async def publish_job_to_social(
    title: str,
    company_name: str,
    apply_url: str,
    jd_excerpt: str,
    settings: Settings | None = None,
) -> dict[str, object]:
    """Publish a clean job announcement to Facebook Page or Webhook with strict timeouts."""
    cfg = settings or get_settings()
    clean_excerpt = _strip_markdown(jd_excerpt)[:900]
    message = (
        f"🚀 We're Hiring: {title} at {company_name}!\n\n"
        f"{clean_excerpt}\n\n"
        f"👉 Apply directly here: {apply_url}"
    )

    if cfg.webhook_job_post_url:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                cfg.webhook_job_post_url,
                json={
                    "title": title,
                    "company_name": company_name,
                    "apply_url": apply_url,
                    "message": message,
                },
            )
            resp.raise_for_status()
        return {"channel": "webhook", "published": True}

    if cfg.facebook_page_id and cfg.facebook_page_token:
        async with httpx.AsyncClient(timeout=15.0) as client:
            page_token = cfg.facebook_page_token
            token_resp = await client.get(
                f"https://graph.facebook.com/v20.0/{cfg.facebook_page_id}",
                params={"fields": "access_token", "access_token": cfg.facebook_page_token},
            )
            if token_resp.is_success:
                exchanged = token_resp.json().get("access_token")
                if exchanged:
                    page_token = exchanged
            else:
                # If token is expired (code 190), fail fast with a clean message
                try:
                    if token_resp.json().get("error", {}).get("code") == 190:
                        raise RuntimeError(_parse_facebook_error(token_resp))
                except RuntimeError:
                    raise
                except Exception:
                    pass

            post_resp = await client.post(
                f"https://graph.facebook.com/v20.0/{cfg.facebook_page_id}/feed",
                data={"message": message, "access_token": page_token},
            )
            if not post_resp.is_success:
                friendly = _parse_facebook_error(post_resp)
                logger.error("facebook_post_failed", status=post_resp.status_code, detail=friendly)
                raise RuntimeError(friendly)

            post_id = post_resp.json().get("id")
        logger.info("facebook_post_published", page_id=cfg.facebook_page_id, post_id=post_id)
        return {"channel": "facebook", "published": True, "post_id": post_id}

    logger.info("social_publish_simulated", title=title, apply_url=apply_url)
    return {"channel": "simulated", "published": True, "apply_url": apply_url}
