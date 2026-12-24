"""Tests that user-facing strings come from the translation files (issue #56)."""

import json
import re
import string
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.parcelapp import services
from custom_components.parcelapp.const import DOMAIN

COMPONENT = Path(services.__file__).parent
EN = json.loads((COMPONENT / "translations" / "en.json").read_text())
ENTRY_ID = "test_entry_translations"
SENSORS = {
    "recent_shipment": "Recent Shipment",
    "active_shipment": "Active Shipment",
    "collection_shipment": "Collection Shipment",
    "raw_shipment_data": "Raw Shipment Data",
    "normalized_shipment_data": "Normalized Shipment Data",
}


def _placeholders(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


@pytest.mark.parametrize(
    ("service", "schema"),
    [
        ("add_parcel", services.ADD_PARCEL_SCHEMA),
        ("delete_parcel", services.DELETE_PARCEL_SCHEMA),
        ("edit_parcel", services.EDIT_PARCEL_FIELDS),
        ("detect_carrier", services.DETECT_CARRIER_SCHEMA),
    ],
)
def test_every_service_field_is_translated(service, schema):
    """A field whose name differs from its translation key stays in English."""
    fields = {str(key) for key in schema.schema}
    described = yaml.safe_load((COMPONENT / "services.yaml").read_text())
    assert set(EN["services"][service]["fields"]) == fields
    assert set(described[service]["fields"]) == fields


def test_edit_parcel_accepts_old_field_names():
    call = {"device_id": "x", "parcel_name": "Shoes", "tracking_number": "1"}
    new = services.EDIT_PARCEL_SCHEMA({**call, "old_number": "2", "old_type": "ups"})
    assert services.EDIT_PARCEL_SCHEMA({**call, "oldNumber": "2", "oldType": "ups"}) == new


@pytest.mark.parametrize("status", [400, 401, 403, 404, 418, 429, 500, 503])
@pytest.mark.parametrize(
    ("operation", "auth_type"),
    [("add", "api_key"), ("delete", "account_token"), ("edit", "account_token")],
)
def test_http_errors_are_translated(status, operation, auth_type):
    err = services.get_http_error(status, operation, auth_type, "Shoes", "123")
    message = EN["exceptions"][err.translation_key]["message"]
    assert _placeholders(message) <= set(err.translation_placeholders)


def test_error_keys_in_code_match_en_json():
    """Every key used in the code exists, and no message is left unused."""
    code = (COMPONENT / "services.py").read_text()
    used = set(re.findall(r'_error\(\s*"(\w+)"', code))
    for name in ("coordinator.py", "websocket_api.py"):
        used |= set(
            re.findall(r'translation_key="(\w+)"', (COMPONENT / name).read_text())
        )
    used |= {
        services.get_http_error(status, operation, auth_type).translation_key
        for status in (400, 401, 404, 418, 429, 500)
        for operation, auth_type in (
            ("add", "api_key"),
            ("delete", "account_token"),
            ("edit", "account_token"),
        )
    }
    assert used == set(EN["exceptions"])


async def test_service_error_carries_translation_key(hass, loaded_translations):
    """The key and values reach the frontend, which shows the user's language."""
    await services.async_register_services(hass)
    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            DOMAIN,
            "delete_parcel",
            {"device_id": "x", "tracking_number": "1", "type": "ups"},
            blocking=True,
        )
    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "config_entry_not_found"


@pytest.mark.parametrize("action", ["add", "delete", "edit"])
async def test_notifications(hass, action):
    await async_setup_component(hass, "persistent_notification", {})
    with patch(
        "homeassistant.components.persistent_notification.async_create"
    ) as create:
        await services.async_create_notification(hass, action, "123", "Shoes")
    message, title, notification_id = create.call_args.args[1:4]
    assert title.startswith("Parcel ")
    assert "123" in message and "{" not in message
    assert ("Shoes" in message) is (action != "delete")
    assert notification_id == f"parcelapp_{action}_123"


# --------------------------------------------------------------------- card

CARD = (COMPONENT / "frontend" / "parcelapp-card.js").read_text()


def test_card_english_matches_en_json():
    """The card's built-in fallback is a copy of the English translations."""
    built_in = json.loads(re.search(r"const ENGLISH = (\{.*?\n\});", CARD, re.S)[1])
    assert built_in == {
        key: text for key, text in EN["common"].items() if key.startswith("card_")
    }


def test_card_uses_only_known_texts():
    """A mistyped key would break the card when it renders."""
    code = CARD.split("class ParcelAppCard", 1)[1]
    for key in re.findall(r'(?:_t|label)\((?:f\.\w+, )?"(\w+)"', code):
        assert f"card_{key}" in EN["common"], key


# ------------------------------------------------------------------ sensors


async def _setup(hass, aioclient_mock):
    aioclient_mock.get(
        "https://api.parcel.app/external/supported_carriers.json", json={}
    )
    aioclient_mock.get(
        "https://api.parcel.app/external/deliveries/?filter_mode=recent",
        json={"success": True, "deliveries": []},
    )
    entry = hass.config_entries.async_get_entry(ENTRY_ID)
    if entry is None:
        entry = MockConfigEntry(domain=DOMAIN, data={"api_key": "k"}, entry_id=ENTRY_ID)
        entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(ENTRY_ID)
    await hass.async_block_till_done()


async def test_sensor_names(hass, aioclient_mock):
    await _setup(hass, aioclient_mock)
    registry = er.async_get(hass)
    names = {
        e.unique_id.removeprefix(f"{ENTRY_ID}_"): e.original_name
        for e in er.async_entries_for_config_entry(registry, ENTRY_ID)
    }
    assert names == SENSORS


async def test_existing_entity_ids_are_kept(hass, aioclient_mock):
    """Sensors registered before names were translated keep their entity IDs."""
    entry = MockConfigEntry(domain=DOMAIN, data={"api_key": "k"}, entry_id=ENTRY_ID)
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key in SENSORS:
        registry.async_get_or_create(
            "sensor",
            DOMAIN,
            f"{ENTRY_ID}_{key}",
            config_entry=entry,
            suggested_object_id=f"parcel_{key}",
        )
    await _setup(hass, aioclient_mock)

    for key in SENSORS:
        assert (
            registry.async_get_entity_id("sensor", DOMAIN, f"{ENTRY_ID}_{key}")
            == f"sensor.parcel_{key}"
        )
    state = hass.states.get("sensor.parcel_active_shipment")
    assert state.state == "0"


async def test_untranslated_language_falls_back_to_english(hass):
    """A language without a file, or missing a string, shows English."""
    strings = await async_get_translations(hass, "xx", "exceptions", [DOMAIN])
    assert (
        strings[f"component.{DOMAIN}.exceptions.config_entry_not_found.message"]
        == EN["exceptions"]["config_entry_not_found"]["message"]
    )
