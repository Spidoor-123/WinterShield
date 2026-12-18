"""Alert delivery: Amazon SNS email on AWS, a store-backed "outbox" locally.

SNS keys an email subscription by (topic, protocol, address), so one address has ONE SNS
subscription however many commutes it follows. Each commute alert is published with a
`subscription_id` message attribute, and the address's FilterPolicy lists the ids it wants:
`{"subscription_id": ["id1", "id2"]}`. Subscribing again with a different FilterPolicy fails
with InvalidParameter, so the second commute updates the policy instead (plan §12.3).
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any, Protocol

from app.config import get_settings
from app.errors import ApiError
from app.store import Store, get_store

log = logging.getLogger("wintershield.notifier")

PENDING = "pending confirmation"  # what SNS reports instead of an ARN before confirmation
OUTBOX_TTL = 7 * 24 * 3600


def _policy(sub_ids: list[str]) -> str:
    return json.dumps({"subscription_id": sub_ids})


def _now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Notifier(Protocol):
    kind: str  # "sns" | "outbox"

    def subscribe(self, email: str, sub_ids: list[str], existing_arn: str | None) -> str | None: ...
    def update_filter(self, arn: str | None, sub_ids: list[str]) -> None: ...
    def unsubscribe(self, arn: str | None) -> None: ...
    def status(self, arn: str | None) -> str: ...
    def publish(self, sub_id: str, email: str, subject: str, body: str) -> dict: ...


class SnsNotifier:
    kind = "sns"

    def __init__(self, topic_arn: str, client: Any = None) -> None:
        if client is None:
            import boto3  # in the Lambda runtime; a dev dependency locally

            client = boto3.client("sns")
        self._sns = client
        self._topic = topic_arn

    @staticmethod
    def _real(arn: str | None) -> bool:
        return bool(arn) and arn != PENDING and arn.startswith("arn:")  # type: ignore[union-attr]

    def subscribe(self, email: str, sub_ids: list[str], existing_arn: str | None) -> str | None:
        """Create the address's SNS subscription, or widen its FilterPolicy if it already exists.
        Returns the subscription ARN (real ARN even while confirmation is pending)."""
        if self._real(existing_arn):
            try:
                self.update_filter(existing_arn, sub_ids)
                return existing_arn
            except Exception as exc:  # deleted (never confirmed / unsubscribed via email link) …
                log.info("Existing SNS subscription unusable (%s); subscribing again", type(exc).__name__)
        try:
            resp = self._sns.subscribe(
                TopicArn=self._topic,
                Protocol="email",
                Endpoint=email,
                Attributes={"FilterPolicy": _policy(sub_ids)},
                ReturnSubscriptionArn=True,
            )
        except Exception as exc:
            log.warning("SNS subscribe failed: %s", exc)
            raise ApiError(502, "alerts_unavailable", "Could not create the email subscription. Try again later.") from exc
        return resp.get("SubscriptionArn")

    def update_filter(self, arn: str | None, sub_ids: list[str]) -> None:
        if not self._real(arn):
            return
        self._sns.set_subscription_attributes(
            SubscriptionArn=arn, AttributeName="FilterPolicy", AttributeValue=_policy(sub_ids)
        )

    def unsubscribe(self, arn: str | None) -> None:
        if not self._real(arn):
            return
        try:
            self._sns.unsubscribe(SubscriptionArn=arn)
        except Exception as exc:  # already gone is fine
            log.info("SNS unsubscribe ignored: %s", exc)

    def status(self, arn: str | None) -> str:
        """confirmed | pending_confirmation | missing (expired unconfirmed or unsubscribed by link)."""
        if not self._real(arn):
            return "pending_confirmation"
        try:
            attrs = self._sns.get_subscription_attributes(SubscriptionArn=arn).get("Attributes", {})
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code == "NotFound":
                return "missing"
            log.warning("SNS status check failed: %s", exc)
            return "unknown"
        return "pending_confirmation" if attrs.get("PendingConfirmation") == "true" else "confirmed"

    def publish(self, sub_id: str, email: str, subject: str, body: str) -> dict:
        resp = self._sns.publish(
            TopicArn=self._topic,
            Subject=subject[:100],
            Message=body,
            MessageAttributes={"subscription_id": {"DataType": "String", "StringValue": sub_id}},
        )
        return {"channel": "sns", "message_id": resp.get("MessageId")}


class OutboxNotifier:
    """Local/demo stand-in for SNS: 'sent' alerts are written to the store's OUTBOX."""

    kind = "outbox"

    def __init__(self, store: Store) -> None:
        self._store = store

    def subscribe(self, email: str, sub_ids: list[str], existing_arn: str | None) -> str | None:
        return None

    def update_filter(self, arn: str | None, sub_ids: list[str]) -> None:
        return None

    def unsubscribe(self, arn: str | None) -> None:
        return None

    def status(self, arn: str | None) -> str:
        return "local"

    def publish(self, sub_id: str, email: str, subject: str, body: str) -> dict:
        msg_id = str(uuid.uuid4())
        at = _now_iso()
        self._store.put(
            "OUTBOX",
            f"{at}#{msg_id}",
            {"id": msg_id, "at": at, "subscription_id": sub_id, "to": email, "subject": subject[:100], "body": body},
            ttl_seconds=OUTBOX_TTL,
        )
        log.info("OUTBOX → %s: %s", email, subject)
        return {"channel": "outbox", "message_id": msg_id}


@lru_cache
def get_notifier() -> Notifier:
    topic = get_settings().alerts_topic_arn
    return SnsNotifier(topic) if topic else OutboxNotifier(get_store())
