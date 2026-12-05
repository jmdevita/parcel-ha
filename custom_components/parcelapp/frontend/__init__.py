"""Serve the bundled dashboard card and load it in the frontend."""

import hashlib
import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

URL_BASE = "/parcelapp_static"
CARD_FILE = "parcelapp-card.js"
CARD_PATH = Path(__file__).parent / CARD_FILE
CARD_URL = f"{URL_BASE}/{CARD_FILE}"


def _card_version() -> str:
    """Return a short hash of the card file, used to bust the browser cache."""
    return hashlib.sha256(CARD_PATH.read_bytes()).hexdigest()[:8]


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Make the card available to dashboards without a manual resource entry."""
    if hass.http is None:
        _LOGGER.debug("HTTP is not set up; the Parcel card is not served")
        return

    # Only the card file is served, not the rest of this package.
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(CARD_PATH), cache_headers=False)]
    )

    if "frontend" not in hass.config.components:
        _LOGGER.debug("Frontend is not set up; the Parcel card is not loaded")
        return

    # Imported here so the integration still loads on installs without a frontend.
    from homeassistant.components.frontend import add_extra_js_url

    version = await hass.async_add_executor_job(_card_version)
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")
