import asyncio
import base64
import html
import json
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol

import httpx

from backend.app.core.config import Settings, get_settings
from backend.app.core.logging import get_logger

logger = get_logger(__name__)

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
_BARE_URL_RE = re.compile(r"(?<!href=[\"'])(https?://[^\s<]+)")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")


def _format_inline_markdown(escaped_text: str) -> str:
    text = _MD_LINK_RE.sub(
        r'<a href="\2" style="color:#4f46e5;text-decoration:underline;font-weight:600;">\1</a>',
        escaped_text,
    )
    text = _BOLD_RE.sub(r"<strong style='color:#0f172a;'>\1</strong>", text)
    text = _ITALIC_RE.sub(r"<em>\1</em>", text)
    # Linkify bare URLs that are not already inside an anchor tag
    parts = re.split(r"(<a\b[^>]*>.*?</a>)", text)
    for idx in range(0, len(parts), 2):
        parts[idx] = _BARE_URL_RE.sub(
            r'<a href="\1" style="color:#4f46e5;text-decoration:underline;">\1</a>',
            parts[idx],
        )
    return "".join(parts)


def _render_html_email(
    body_markdown: str,
    company_name: str = "Hiring AI",
    role_title: str | None = None,
) -> str:
    blocks: list[str] = []
    for raw_block in body_markdown.strip().split("\n\n"):
        block = raw_block.strip()
        if not block:
            continue
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if all(ln.startswith(("- ", "* ", "• ")) for ln in lines):
            items = "".join(
                f"<li style='margin:0 0 8px 0;'>{_format_inline_markdown(html.escape(ln[2:].strip()))}</li>"
                for ln in lines
            )
            blocks.append(f"<ul style='margin:0 0 18px 0;padding-left:20px;color:#334155;'>{items}</ul>")
        else:
            joined = "<br/>".join(_format_inline_markdown(html.escape(ln)) for ln in lines)
            blocks.append(
                f"<p style='margin:0 0 16px 0;line-height:1.68;color:#334155;font-size:15px;'>{joined}</p>"
            )

    body_html = "".join(blocks)
    safe_company = html.escape(company_name or "Hiring AI")
    role_badge = (
        f"<div style='display:inline-block;margin-top:6px;padding:4px 10px;border-radius:999px;"
        f"background:#eef2ff;color:#4338ca;font-size:12px;font-weight:600;'>{html.escape(role_title)}</div>"
        if role_title
        else ""
    )

    return (
        "<!doctype html><html><body style='margin:0;padding:32px 16px;background:#f8fafc;"
        "font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Inter,Arial,sans-serif;'>"
        "<div style='max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;"
        "border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(15,23,42,0.05);'>"
        "<div style='padding:24px 32px;background:linear-gradient(135deg,#0f172a 0%,#1e1b4b 100%);'>"
        f"<div style='font-size:18px;font-weight:700;color:#ffffff;letter-spacing:-0.01em;'>{safe_company} Recruiting</div>"
        f"{role_badge}"
        "</div>"
        f"<div style='padding:32px;'>{body_html}</div>"
        "<div style='padding:18px 32px;background:#f8fafc;border-top:1px solid #e2e8f0;"
        "font-size:12px;color:#64748b;display:flex;justify-content:space-between;'>"
        f"<span>Sent by {safe_company} Talent Team via Hiring AI</span>"
        "</div>"
        "</div></body></html>"
    )


def _format_from_header(email_from: str, display_name: str) -> str:
    if "<" in email_from and ">" in email_from:
        return email_from
    clean_name = re.sub(r'["<>]', "", display_name).strip() or "Hiring AI Recruiting"
    return f"{clean_name} <{email_from}>"


class EmailProvider(Protocol):
    async def send(
        self,
        to_email: str,
        subject: str,
        body_markdown: str,
        company_name: str = "Hiring AI",
        role_title: str | None = None,
        ics_attachment: str | None = None,
    ) -> None: ...


class ConsoleEmailProvider:
    async def send(
        self,
        to_email: str,
        subject: str,
        body_markdown: str,
        company_name: str = "Hiring AI",
        role_title: str | None = None,
        ics_attachment: str | None = None,
    ) -> None:
        logger.info(
            "email_dispatched_console",
            to=to_email,
            subject=subject,
            company=company_name,
            has_ics=ics_attachment is not None,
        )


class SMTPEmailProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _send_sync(
        self,
        to_email: str,
        subject: str,
        body_markdown: str,
        company_name: str = "Hiring AI",
        role_title: str | None = None,
        ics_attachment: str | None = None,
    ) -> None:
        if not self.settings.smtp_host:
            raise RuntimeError("SMTP_HOST is not configured")
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = _format_from_header(self.settings.email_from, f"{company_name} Recruiting")
        msg["To"] = to_email
        msg.set_content(body_markdown)
        msg.add_alternative(
            _render_html_email(body_markdown, company_name=company_name, role_title=role_title),
            subtype="html",
        )
        if ics_attachment:
            msg.add_attachment(
                ics_attachment.encode("utf-8"),
                maintype="text",
                subtype="calendar",
                filename="interview.ics",
            )
        if self.settings.smtp_port == 465:
            with smtplib.SMTP_SSL(self.settings.smtp_host, 465, timeout=20) as server:
                server.ehlo()
                if self.settings.smtp_username and self.settings.smtp_password:
                    clean_password = self.settings.smtp_password.replace(" ", "")
                    server.login(self.settings.smtp_username, clean_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=20) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                if self.settings.smtp_username and self.settings.smtp_password:
                    clean_password = self.settings.smtp_password.replace(" ", "")
                    server.login(self.settings.smtp_username, clean_password)
                server.send_message(msg)

    async def send(
        self,
        to_email: str,
        subject: str,
        body_markdown: str,
        company_name: str = "Hiring AI",
        role_title: str | None = None,
        ics_attachment: str | None = None,
    ) -> None:
        await asyncio.to_thread(
            self._send_sync, to_email, subject, body_markdown, company_name, role_title, ics_attachment
        )


class ResendEmailProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def send(
        self,
        to_email: str,
        subject: str,
        body_markdown: str,
        company_name: str = "Hiring AI",
        role_title: str | None = None,
        ics_attachment: str | None = None,
    ) -> None:
        if not self.settings.resend_api_key:
            raise RuntimeError("RESEND_API_KEY is not configured")
        from_header = _format_from_header(
            self.settings.email_from,
            f"{company_name} Recruiting" if company_name else f"{self.settings.app_name} Recruiting",
        )
        payload: dict[str, object] = {
            "from": from_header,
            "to": [to_email],
            "subject": subject,
            "text": body_markdown,
            "html": _render_html_email(body_markdown, company_name=company_name, role_title=role_title),
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {self.settings.resend_api_key}"},
                json=payload,
            )
            if not resp.is_success:
                raise RuntimeError(f"Resend API error ({resp.status_code}): {resp.text[:300]}")


class GmailAPIEmailProvider:
    """
    Deterministic Gmail REST API sender over HTTPS (port 443).
    Sends from the authorized Gmail account to ANY recipient with automatic OAuth2 token refresh.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.token_path = Path(settings.gmail_token_file)

    async def _get_access_token(self) -> str:
        if self.settings.gmail_token_json:
            token_data = json.loads(self.settings.gmail_token_json)
            from_env = True
        elif self.token_path.exists():
            token_data = json.loads(self.token_path.read_text(encoding="utf-8"))
            from_env = False
        else:
            raise RuntimeError(
                f"Gmail OAuth token not configured (set GMAIL_TOKEN_JSON or provide '{self.token_path}')."
            )
        refresh_token = token_data.get("refresh_token")
        client_id = token_data.get("client_id")
        client_secret = token_data.get("client_secret")

        if not (refresh_token and client_id and client_secret):
            raise RuntimeError(
                "Gmail token is missing refresh credentials. "
                "Run: uv run python -m backend.scripts.auth_gmail"
            )

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            if not resp.is_success:
                raise RuntimeError(
                    "Gmail OAuth refresh token has expired or been revoked. "
                    "Re-authorize by running: uv run python -m backend.scripts.auth_gmail"
                )
            refreshed = resp.json()
            access_token = str(refreshed["access_token"])
            if not from_env:
                token_data["token"] = access_token
                self.token_path.write_text(json.dumps(token_data, indent=2), encoding="utf-8")
            return access_token

    async def send(
        self,
        to_email: str,
        subject: str,
        body_markdown: str,
        company_name: str = "Hiring AI",
        role_title: str | None = None,
        ics_attachment: str | None = None,
    ) -> None:
        access_token = await self._get_access_token()

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["To"] = to_email
        if self.settings.email_from and "resend.dev" not in self.settings.email_from:
            msg["From"] = _format_from_header(self.settings.email_from, f"{company_name} Recruiting")
        msg.set_content(body_markdown)
        msg.add_alternative(
            _render_html_email(body_markdown, company_name=company_name, role_title=role_title),
            subtype="html",
        )
        if ics_attachment:
            msg.add_attachment(
                ics_attachment.encode("utf-8"),
                maintype="text",
                subtype="calendar",
                filename="interview.ics",
            )

        raw_b64 = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"raw": raw_b64},
            )
            if not resp.is_success:
                raise RuntimeError(f"Gmail API error ({resp.status_code}): {resp.text[:300]}")
        logger.info("email_dispatched_gmail_api", to=to_email, subject=subject)


def get_email_provider(settings: Settings | None = None) -> EmailProvider:
    cfg = settings or get_settings()
    if cfg.email_provider == "gmail_api":
        return GmailAPIEmailProvider(cfg)
    if cfg.email_provider == "smtp":
        return SMTPEmailProvider(cfg)
    if cfg.email_provider == "resend":
        return ResendEmailProvider(cfg)
    return ConsoleEmailProvider()
