"""Fixtures for testing."""

import pytest
import logging

from homeassistant.helpers.translation import async_load_integrations

from custom_components.parcelapp.const import DOMAIN

logger = logging.getLogger(__name__)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
async def loaded_translations(hass, enable_custom_integrations):
    """Cache the translations, as Home Assistant does when it sets the integration up.

    Without this, a translated exception's text is only its key.
    """
    hass.config.components.add(DOMAIN)
    await async_load_integrations(hass, {DOMAIN})
