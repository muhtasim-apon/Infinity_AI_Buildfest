"""Outgoing SMS / email (spec 14, 16.4). Providers: `console` (development: prints to stdout,
which is the point of the provider), `disabled` (public demo: nothing leaves the system),
`bdbulksms` (SMS only: real messages through BD Bulk SMS, DECISIONS D-042).
Production refuses `console` (see Settings). In CG_ENV=test a Mailbox also captures messages for
the test-only router.

Real SMS goes out in a background task. OTPs are only sent for accounts that exist, so waiting for
the provider inside the request would make the response slower exactly when the number is
registered: the uniform "otp_sent" reply would leak through its timing. A failed send is logged
with a coarse reason only (never the number, the code or the token); the person can ask again.

Emails are recorded in `email_outbox` first (SYSTEM only, never readable by users or admins) so a
message is never sent twice (`dedupe_key`) and a failure is visible.
"""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass, field

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.core.logging import get_logger
from app.core.messages import render_email, render_sms_otp
from app.db.session import system_scope
from app.domain.phone import mask_phone
from app.services.sms import PROVIDER as SMS_GATEWAY_PROVIDER
from app.services.sms import BdBulkSmsGateway

_log = get_logger("cg.notify")


@dataclass
class Mailbox:
    """Test-only capture of what would have been sent. Never created outside CG_ENV=test."""

    sms: dict[str, list[str]] = field(default_factory=dict)
    links: dict[str, list[str]] = field(default_factory=dict)

    def last_code(self, phone: str) -> str:
        return self.sms[phone][-1]

    def last_link(self, email: str) -> str:
        return self.links[email.lower()][-1]


class Notifier:
    def __init__(
        self,
        settings: Settings,
        engine: AsyncEngine,
        sms_gateway: BdBulkSmsGateway | None = None,
    ) -> None:
        self._settings = settings
        self._engine = engine
        self.mailbox: Mailbox | None = Mailbox() if settings.cg_env == "test" else None
        wants_gateway = settings.sms_provider == SMS_GATEWAY_PROVIDER
        if sms_gateway is None and wants_gateway and settings.sms_api_token.strip():
            sms_gateway = BdBulkSmsGateway(
                settings.sms_api_token,
                settings.sms_api_url,
                frozenset(settings.outbound_allowlist),
            )
        self._sms_gateway = sms_gateway
        self._pending: set[asyncio.Task[None]] = set()

    async def send_sms_otp(self, phone: str, code: str, locale: str = "bn") -> None:
        body = render_sms_otp(code, locale)
        if self.mailbox is not None:
            self.mailbox.sms.setdefault(phone, []).append(code)
        provider = self._settings.sms_provider
        if provider == "console":
            sys.stdout.write(f"[sms:console] to={mask_phone(phone)} :: {body}\n")
            sys.stdout.flush()
        elif provider == SMS_GATEWAY_PROVIDER:
            self._dispatch_sms(phone, body)
        _log.info("sms_otp_dispatched", provider=provider)

    def _dispatch_sms(self, phone: str, body: str) -> None:
        if self._sms_gateway is None:  # no token: production refuses to start, dev just warns
            _log.warning("sms_otp_not_sent", provider=SMS_GATEWAY_PROVIDER, reason="no_token")
            return
        task = asyncio.create_task(self._deliver_sms(self._sms_gateway, phone, body))
        self._pending.add(task)  # keep a reference: the event loop only holds weak ones
        task.add_done_callback(self._pending.discard)

    @staticmethod
    async def _deliver_sms(gateway: BdBulkSmsGateway, phone: str, body: str) -> None:
        try:
            result = await gateway.send(phone, body)
        except Exception as exc:  # a background task must never fail silently
            _log.error(
                "sms_otp_failed", provider=SMS_GATEWAY_PROVIDER, reason="exception",
                error_type=type(exc).__name__,
            )  # fmt: skip
            return
        if result.sent:
            _log.info("sms_otp_delivered", provider=SMS_GATEWAY_PROVIDER)
        else:
            _log.warning("sms_otp_failed", provider=SMS_GATEWAY_PROVIDER, reason=result.reason)

    async def drain(self) -> None:
        """Wait for SMS still being sent (shutdown and tests)."""
        if self._pending:
            await asyncio.gather(*self._pending, return_exceptions=True)

    async def aclose(self) -> None:
        await self.drain()
        if self._sms_gateway is not None:
            await self._sms_gateway.aclose()

    async def send_email(
        self,
        *,
        user_id: str | None,
        tenant_id: str,
        to_email: str,
        kind: str,
        dedupe_key: str | None = None,
        **context: object,
    ) -> None:
        mail = render_email(kind, allow_http_localhost=not self._settings.is_production, **context)
        provider = self._settings.email_provider
        status = "suppressed" if provider == "disabled" else "sent"
        async with system_scope(self._engine) as db:
            result = await db.execute(
                text(
                    "INSERT INTO email_outbox (tenant_id, user_id, to_email, kind, subject, "
                    "body_text, body_html, dedupe_key, status, sent_at) VALUES (:t, "
                    "CAST(:uid AS uuid), :to, :kind, :subject, :bt, :bh, :dk, :st, "
                    "CASE WHEN :st = 'sent' THEN now() END) ON CONFLICT (dedupe_key) DO NOTHING "
                    "RETURNING id"
                ),
                {
                    "t": tenant_id, "uid": user_id, "to": to_email, "kind": kind,
                    "subject": mail.subject, "bt": mail.text, "bh": mail.html, "dk": dedupe_key,
                    "st": status,
                },
            )  # fmt: skip
            fresh = result.first() is not None
        if not fresh:
            return  # already queued/sent: never send twice
        if self.mailbox is not None and "link" in context:
            self.mailbox.links.setdefault(to_email.lower(), []).append(str(context["link"]))
        if provider == "console":
            sys.stdout.write(f"[email:console] to={to_email} :: {mail.subject}\n{mail.text}\n")
            sys.stdout.flush()
        _log.info("email_dispatched", provider=provider, kind=kind)
