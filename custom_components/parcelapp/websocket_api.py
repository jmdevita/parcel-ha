"""Websocket API for the Parcel dashboard card."""

from datetime import date, datetime
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .dates import read_event_dates, read_expected

# Codes the integration adds to the carrier list for its own sensors; not
# carriers a parcel can be added with.
INTERNAL_CARRIER_CODES = {"pholder", "none"}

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
    now: datetime | None = None,
) -> dict[str, Any]:
    """Turn one delivery from the API into the shape the card renders."""
    status_code = item.get("status_code")
    events = item.get("events") or []
    latest = events[0] if events and isinstance(events[0], dict) else {}
    if now is None:
        now = dt_util.now().replace(tzinfo=None)
        if today is not None:
            now = datetime.combine(today, now.time())
    today = today or now.date()
    dates = read_event_dates(events, now, frozen=status_code == 1)
    latest_date = dates[0] if dates else None

    start = _from_timestamp(item.get("timestamp_expected"))
    end = _from_timestamp(item.get("timestamp_expected_end"))
    if start is not None:
        expected_date = start.date()
        expected_time = start.strftime("%H:%M")
        expected_time_end = end.strftime("%H:%M") if end is not None else None
    else:
        expected = read_expected(item.get("date_expected"))
        expected_end = read_expected(item.get("date_expected_end"))
        expected_date = expected.date() if isinstance(expected, datetime) else expected
        expected_time = expected.strftime("%H:%M") if isinstance(expected, datetime) else None
        expected_time_end = (
            expected_end.strftime("%H:%M") if isinstance(expected_end, datetime) else None
        )

    # The API has no delivered-on field; the latest event of a delivered
    # parcel is the delivery itself. A guess is fine here: at worst the
    # parcel leaves the card a little early or late. A carrier ahead of this
    # timezone can be on tomorrow already, which counts as today.
    delivered_date = None
    if status_code == 0 and latest_date is not None:
        delivered_date = min(latest_date.day, today)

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
        # The carrier's own text, shown when the date can't be read for sure.
        "event_date": latest.get("date") or None,
        # The same date in ISO 8601, only when it isn't a guess.
        "event_at": (
            latest_date.isoformat()
            if latest_date is not None and not latest_date.guessed
            else None
        ),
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
            msg["id"],
            websocket_api.ERR_NOT_FOUND,
            "No loaded Parcel account found",
            translation_domain=DOMAIN,
            translation_key="no_loaded_account",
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


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/carriers",
        vol.Optional("entry_id"): str,
    }
)
@callback
def websocket_carriers(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return Parcel's supported carriers, for the card's carrier picker.

    Uses the list the integration already keeps; no API call is made.
    """
    carrier_codes: dict[str, Any] = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        if "entry_id" in msg and entry.entry_id != msg["entry_id"]:
            continue
        data = entry.runtime_data.data or {}
        carrier_codes.update(data.get("carrier_codes") or {})

    carriers = [
        {"code": code, "name": _carrier_name(carrier_codes, code) or code}
        for code in carrier_codes
        if isinstance(code, str) and code and code not in INTERNAL_CARRIER_CODES
    ]
    carriers.sort(key=lambda carrier: carrier["name"].casefold())
    connection.send_result(msg["id"], {"carriers": carriers})


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    """Register the websocket commands."""
    websocket_api.async_register_command(hass, websocket_deliveries)
    websocket_api.async_register_command(hass, websocket_carriers)
