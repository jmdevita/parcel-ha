"""Test that add_parcel forwards the optional postcode and email to the API."""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.parcelapp.const import DOMAIN
from custom_components.parcelapp.services import async_register_services

ADD_URL = "https://api.parcel.app/external/add-delivery/"


async def _call_add(hass, aioclient_mock, options=None, **extra):
    aioclient_mock.post(ADD_URL, json={"success": True}, status=200)
    entry = Mock()
    entry.data = {"api_key": "test_api_key"}
    entry.options = options or {}
    with patch(
        "custom_components.parcelapp.services.async_get_config_entry_from_device_id",
        AsyncMock(return_value=entry),
    ), patch(
        "custom_components.parcelapp.services.async_create_notification",
        AsyncMock(),
    ):
        await async_register_services(hass)
        result = await hass.services.async_call(
            DOMAIN,
            "add_parcel",
            {
                "device_id": "abc",
                "parcel_name": "Shoes",
                "tracking_number": "01234567890123",
                "courier": "dpdpcode",
                **extra,
            },
            blocking=True,
            return_response=True,
        )
    assert result["success"] is True
    _method, _url, payload, _headers = aioclient_mock.mock_calls[-1]
    return payload


@pytest.mark.asyncio
async def test_add_parcel_sends_postcode_and_email(hass, aioclient_mock):
    """Postcode and email end up in the request body, trimmed."""
    payload = await _call_add(
        hass, aioclient_mock, postcode=" 10115 ", email="me@example.com"
    )
    assert payload["carrier_code"] == "dpdpcode"
    assert payload["postcode"] == "10115"
    assert payload["email"] == "me@example.com"


@pytest.mark.asyncio
async def test_add_parcel_without_extra_fields(hass, aioclient_mock):
    """Without postcode or email the request body stays as before."""
    payload = await _call_add(hass, aioclient_mock)
    assert "postcode" not in payload
    assert "email" not in payload


@pytest.mark.asyncio
async def test_add_parcel_uses_default_postcode_from_options(hass, aioclient_mock):
    """Without a postcode in the call, the one from the options is sent."""
    payload = await _call_add(
        hass, aioclient_mock, options={"default_postcode": " 10115 "}
    )
    assert payload["postcode"] == "10115"


@pytest.mark.asyncio
async def test_add_parcel_postcode_in_call_wins_over_default(hass, aioclient_mock):
    """A postcode in the call overrides the default from the options."""
    payload = await _call_add(
        hass,
        aioclient_mock,
        options={"default_postcode": "10115"},
        postcode="50667",
    )
    assert payload["postcode"] == "50667"


@pytest.mark.asyncio
async def test_add_parcel_blank_extra_fields_are_left_out(hass, aioclient_mock):
    """Whitespace-only postcode and email are not sent."""
    payload = await _call_add(hass, aioclient_mock, postcode="   ", email="  ")
    assert "postcode" not in payload
    assert "email" not in payload


@pytest.mark.asyncio
async def test_add_parcel_blank_postcode_falls_back_to_default(hass, aioclient_mock):
    """A blank postcode in the call does not block the default from the options."""
    payload = await _call_add(
        hass,
        aioclient_mock,
        options={"default_postcode": "10115"},
        postcode="   ",
    )
    assert payload["postcode"] == "10115"
