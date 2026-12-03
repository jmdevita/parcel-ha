"""Tests for the websocket API and frontend registration behind the card."""

import json
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.parcelapp.const import DOMAIN
from custom_components.parcelapp.frontend import CARD_URL, URL_BASE
from custom_components.parcelapp.websocket_api import build_delivery

DELIVERIES_URL = "https://api.parcel.app/external/deliveries/?filter_mode=recent"
CARRIERS_URL = "https://api.parcel.app/external/supported_carriers.json"
FIXTURES = Path(__file__).parent / "fixtures"


async def _setup(hass, aioclient_mock, entry_id="entry_1"):
    aioclient_mock.get(
        CARRIERS_URL, json={"usps": {"name": "USPS"}, "dhl": "DHL Express"}
    )
    aioclient_mock.get(
        DELIVERIES_URL, json=json.loads((FIXTURES / "multi.json").read_text())
    )
    entry = MockConfigEntry(domain=DOMAIN, data={"api_key": "k"}, entry_id=entry_id)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.mark.asyncio
async def test_deliveries_command_returns_all_parcels(
    hass, aioclient_mock, hass_ws_client
):
    """The card gets every delivery, with status keys and carrier names."""
    await _setup(hass, aioclient_mock)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "type": "parcelapp/deliveries"})
    response = await client.receive_json()

    assert response["success"] is True
    result = response["result"]
    assert len(result["today"]) == 10
    by_number = {item["tracking_number"]: item for item in result["deliveries"]}
    assert len(by_number) == 4

    out = by_number["4567891011"]
    assert out["status"] == "out_for_delivery"
    assert out["carrier"] == "USPS"
    assert out["expected_date"] == "2023-03-07"
    assert out["expected_time"] == "09:00"
    assert out["event"] == "Postmark Mailpiece by Carrier"
    assert out["event_location"] == "The Moon"
    assert out["entry_id"] == "entry_1"

    assert by_number["23456789"]["status"] == "delivered"
    assert by_number["23456789"]["carrier"] == "DHL Express"
    # Unknown carrier code and no events: fields are empty, not an error.
    missing = by_number["345678910"]
    assert missing["status"] == "not_found"
    assert missing["carrier"] is None
    assert missing["event"] is None
    assert missing["expected_date"] is None


@pytest.mark.asyncio
async def test_deliveries_command_makes_no_api_call(
    hass, aioclient_mock, hass_ws_client
):
    """Reading deliveries for the card never spends an API request."""
    await _setup(hass, aioclient_mock)
    calls_before = aioclient_mock.call_count
    client = await hass_ws_client(hass)

    for msg_id in (1, 2, 3):
        await client.send_json({"id": msg_id, "type": "parcelapp/deliveries"})
        assert (await client.receive_json())["success"] is True

    assert aioclient_mock.call_count == calls_before


@pytest.mark.asyncio
async def test_deliveries_command_unknown_entry(hass, aioclient_mock, hass_ws_client):
    """Asking for an account that is not loaded gives a clear error."""
    await _setup(hass, aioclient_mock)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "parcelapp/deliveries", "entry_id": "nope"}
    )
    response = await client.receive_json()

    assert response["success"] is False
    assert response["error"]["code"] == "not_found"


def test_build_delivery_prefers_timestamps_for_the_window():
    """Epoch timestamps give the date and the delivery window times."""
    item = {
        "carrier_code": "ups",
        "description": "Lamp",
        "status_code": 2,
        "tracking_number": 123,
        "timestamp_expected": 1741352400,
        "timestamp_expected_end": 1741359600,
        "events": [],
    }
    result = build_delivery(item, {"ups": "UPS"}, "e")

    assert result["tracking_number"] == "123"
    assert result["status"] == "in_transit"
    assert result["expected_date"] is not None
    assert result["expected_time"] is not None
    assert result["expected_time_end"] is not None
    assert result["expected_time"] != result["expected_time_end"]


def test_build_delivery_tolerates_bad_values():
    """Odd or missing values never raise."""
    result = build_delivery(
        {"status_code": 99, "timestamp_expected": "soon", "events": ["x"]}, {}, "e"
    )

    assert result["status"] == "unknown"
    assert result["expected_date"] is None
    assert result["description"] == ""
    assert result["event"] is None


@pytest.mark.asyncio
async def test_card_file_is_served(hass, aioclient_mock, hass_client):
    """The bundled card is reachable over HTTP once the integration is set up."""
    await _setup(hass, aioclient_mock)
    client = await hass_client()

    response = await client.get(CARD_URL)

    assert response.status == 200
    assert "parcelapp-card" in await response.text()
    # The Python side of the frontend package is not exposed.
    assert (await client.get(f"{URL_BASE}/__init__.py")).status == 404
