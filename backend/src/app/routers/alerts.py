from fastapi import APIRouter, Response

from app.clients.notifier import get_notifier
from app.config import get_settings
from app.engine import alerts
from app.errors import ApiError
from app.store import get_store

router = APIRouter()


@router.post("/alerts/subscribe", status_code=201)
def subscribe(req: alerts.SubscribeRequest) -> dict:
    """Create a commute alert. On AWS this also creates (or widens) the SNS email subscription,
    and the user must click the confirmation link AWS emails them."""
    notifier = get_notifier()
    sub = alerts.subscribe(req, get_store(), notifier)
    return {**sub, "channel": notifier.kind}


# Declared before /alerts/{sub_id} so "outbox" is not captured as an id.
@router.get("/alerts/outbox")
def outbox() -> list[dict]:
    """Last 20 'sent' messages. Local/demo only: on AWS real emails go out through SNS."""
    if get_settings().is_aws:
        raise ApiError(404, "not_found", "The outbox exists only in local mode.")
    return get_store().query("OUTBOX", limit=20, newest_first=True)


@router.get("/alerts/{sub_id}")
def get_alert(sub_id: str) -> dict:
    store, notifier = get_store(), get_notifier()
    sub = alerts.get_subscription(sub_id, store)
    return {**alerts.public_view(sub, alerts.status_of(sub, store, notifier)), "channel": notifier.kind}


@router.delete("/alerts/{sub_id}", status_code=204)
def delete_alert(sub_id: str) -> Response:
    alerts.unsubscribe(sub_id, get_store(), get_notifier())
    return Response(status_code=204)


@router.post("/alerts/{sub_id}/test")
async def test_alert(sub_id: str) -> dict:
    """Send this subscription's alert right now (demo button). One per minute per subscription."""
    store, notifier = get_store(), get_notifier()
    sub = alerts.get_subscription(sub_id, store)
    if store.get("COOLDOWN", f"TEST#{sub_id}") is not None:
        raise ApiError(429, "too_many_requests", "A test alert was just sent. Please wait a minute.")
    status = alerts.status_of(sub, store, notifier)
    if status in ("pending_confirmation", "missing"):
        raise ApiError(
            409,
            "subscription_not_confirmed",
            "Confirm the subscription first: click 'Confirm subscription' in the email from AWS Notifications."
            if status == "pending_confirmation"
            else "This email subscription no longer exists in SNS (unconfirmed for 3 days or unsubscribed "
            "from the email link). Unsubscribe here and subscribe again.",
        )
    store.put("COOLDOWN", f"TEST#{sub_id}", {}, ttl_seconds=alerts.TEST_COOLDOWN_S)
    result = await alerts.send_alert(sub, store, notifier)
    return {**result, "status": status}
