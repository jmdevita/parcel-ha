"""Websocket API for the Parcel dashboard card."""

from datetime import date, datetime, timedelta
from typing import Any

from dateutil.parser import ParserError, parse
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .utils import dateparse

# Short, stable keys for the API's status codes; the card turns them into labels.
STATUS_KEYS = {
    0: "delivered",
    1: "frozen",
    2: "in_transit",
    3: "pickup",
    4: "out_for_delivery",
    5: "not_found",
    6: "failed_attempt",
    7: "exception",
    8: "info_received",
}


def _carrier_name(carrier_codes: dict[str, Any], code: str | None) -> str | None:
    """Return the display name for a carrier code.

    The carrier list maps a code either to a plain name or to an object
    with a ``name`` key, depending on its age.
    """
    entry = carrier_codes.get(code)
    if isinstance(entry, dict):
        entry = entry.get("name")
    return entry if isinstance(entry, str) and entry else None


def _clock(raw: Any) -> str | None:
    """Return HH:MM from an ISO-like date string, if it carries a time."""
    if not isinstance(raw, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("  ", " ")[:19])
    except ValueError:
        return None
    if "T" not in raw and ":" not in raw:
        return None
    return parsed.strftime("%H:%M")


def _past_date(raw: Any, today: date) -> date | None:
    """Read a carrier's event date as a day that is not in the future.

    Carriers write event dates in their own formats, some without a year and
    some ambiguous between day-first and month-first. Of the readings that are
    not in the future, the one closest to today is taken.
    """
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.replace("  ", " ").strip()
    candidates: list[date] = []
    try:
        candidates.append(datetime.fromisoformat(text[:19]).date())
    except ValueError:
        default = datetime(today.year, today.month, today.day)
        for dayfirst in (True, False):
            try:
                candidates.append(
                    parse(text, dayfirst=dayfirst, fuzzy=True, default=default).date()
                )
            except (ParserError, ValueError, OverflowError, TypeError):
                continue
    # One day of slack for carriers in a timezone ahead of this one.
    limit = today + timedelta(days=1)
    past: list[date] = []
    for candidate in candidates:
        if candidate > limit:
            # A date without a year was read as this year; it was last year.
            try:
                candidate = candidate.replace(year=candidate.year - 1)
            except ValueError:
                continue
        if candidate <= limit:
            past.append(min(candidate, today))
    return max(past) if past else None


def _from_timestamp(raw: Any) -> datetime | None:
    """Return a local datetime from an epoch timestamp."""
    try:
        return dt_util.as_local(dt_util.utc_from_timestamp(raw))
    except (ValueError, TypeError, OSError, OverflowError):
        return None


def build_delivery(
    item: dict[str, Any],
    carrier_codes: dict[str, Any],
    entry_id: str,
    today: date | None = None,
) -> dict[str, Any]:
    """Turn one delivery from the API into the shape the card renders."""
    status_code = item.get("status_code")
    events = item.get("events") or []
    latest = events[0] if events and isinstance(events[0], dict) else {}

    start = _from_timestamp(item.get("timestamp_expected"))
    end = _from_timestamp(item.get("timestamp_expected_end"))
    if start is not None:
        expected_date = start.date()
        expected_time = start.strftime("%H:%M")
        expected_time_end = end.strftime("%H:%M") if end is not None else None
    else:
        expected_date = dateparse(item.get("date_expected"))
        expected_time = _clock(item.get("date_expected"))
        expected_time_end = _clock(item.get("date_expected_end"))

    # The API has no delivered-on field; the latest event of a delivered
    # parcel is the delivery itself.
    delivered_date = None
    if status_code == 0:
        delivered_date = _past_date(latest.get("date"), today or dt_util.now().date())

    carrier_code = item.get("carrier_code")
    return {
        "entry_id": entry_id,
        "description": item.get("description") or "",
        "tracking_number": str(item.get("tracking_number") or ""),
        "carrier_code": carrier_code,
        "carrier": _carrier_name(carrier_codes, carrier_code),
        "status_code": status_code,
        "status": STATUS_KEYS.get(status_code, "unknown"),
        "expected_date": expected_date.isoformat() if expected_date else None,
        "expected_time": expected_time,
        "expected_time_end": expected_time_end,
        "delivered_date": delivered_date.isoformat() if delivered_date else None,
        "event": latest.get("event") or None,
        "event_date": latest.get("date") or None,
        "event_location": latest.get("location") or None,
    }


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/deliveries",
        vol.Optional("entry_id"): str,
    }
)
@callback
def websocket_deliveries(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the deliveries the integration already holds; no API call is made."""
    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    if "entry_id" in msg:
        entries = [entry for entry in entries if entry.entry_id == msg["entry_id"]]
    if not entries:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "No loaded Parcel account found"
        )
        return

    today = dt_util.now().date()
    deliveries: list[dict[str, Any]] = []
    for entry in entries:
        data = entry.runtime_data.data or {}
        carrier_codes = data.get("carrier_codes") or {}
        deliveries.extend(
            build_delivery(item, carrier_codes, entry.entry_id, today)
            for item in data.get("deliveries") or []
            if isinstance(item, dict)
        )

    connection.send_result(
        msg["id"],
        {"deliveries": deliveries, "today": today.isoformat()},
    )


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    """Register the websocket commands."""
    websocket_api.async_register_command(hass, websocket_deliveries)
