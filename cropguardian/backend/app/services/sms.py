"""Real SMS through BD Bulk SMS (Green Web), DECISIONS D-042.

API, checked 2026-12-12 against the provider's public demo token: POST the form fields `to`,
`message` and `token` to https://api.bdbulksms.net/api.php?json. The reply is always HTTP 200 with a
JSON array holding one object per recipient, whose `status` is "SENT" or "FAILED". Its `statusmsg`
echoes the phone number or the token back, so it is never logged or returned: callers only get a
coarse reason.

The token travels in the POST body, never in the URL (URLs end up in proxy and provider logs).
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from app.core.http import (
    AllowListedClient,
    CircuitBreaker,
    CircuitOpenError,
    HTTPError,
    OutboundBlockedError,
)

PROVIDER = "bdbulksms"


@dataclass(frozen=True)
class SmsResult:
    sent: bool
    reason: str  # coarse and free of personal data: safe to log


HTTP_OK = 200
# word in the provider's (lower-cased) statusmsg -> reason we may log; first match wins
_FAILURE_REASONS = (
    ("token", "invalid_token"),
    ("number", "invalid_number"),
    ("balance", "no_balance"),
    ("credit", "no_balance"),
)


def _first_item(body: str) -> dict[str, object] | None:
    try:
        data = json.loads(body)
    except ValueError:
        return None
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0]
    return None


def classify_reply(status_code: int, body: str) -> SmsResult:
    """Turn the provider's reply into a result without keeping any of its free text (pure)."""
    if status_code != HTTP_OK:
        return SmsResult(False, f"http_{status_code}")
    item = _first_item(body)
    if item is None:
        return SmsResult(False, "bad_response")
    if item.get("status") == "SENT":
        return SmsResult(True, "sent")
    message = str(item.get("statusmsg", "")).lower()
    reason = next((r for word, r in _FAILURE_REASONS if word in message), "rejected")
    return SmsResult(False, reason)


class BdBulkSmsGateway:
    def __init__(
        self,
        token: str,
        url: str,
        allowlist: frozenset[str],
        client: AllowListedClient | None = None,
    ) -> None:
        if not token.strip():
            raise ValueError("SMS token is required")
        self._token = token.strip()
        self._url = url.split("?", 1)[0] + "?json"  # ?json selects the JSON reply format
        self._client = client or AllowListedClient(
            allowlist,
            connect_timeout=5.0,
            read_timeout=10.0,
            breaker=CircuitBreaker(threshold=5, reset_seconds=60.0),
        )

    async def send(self, phone_e164: str, body: str) -> SmsResult:
        """Never raises for delivery problems: the caller logs the reason and moves on."""
        try:
            response = await self._client.request(
                "POST", self._url, data={"to": phone_e164, "message": body, "token": self._token}
            )
        except OutboundBlockedError:
            return SmsResult(False, "blocked")
        except CircuitOpenError:
            return SmsResult(False, "circuit_open")
        except HTTPError:
            return SmsResult(False, "network")
        return classify_reply(response.status_code, response.text)

    async def aclose(self) -> None:
        await self._client.aclose()
