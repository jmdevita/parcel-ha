"""Integration for Parcel tracking sensor."""

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    RETURN_CODES,
    DELIVERY_STATUS_CODES,
    Shipment,
    EMPTY_SHIPMENT,
    EMPTY_ATTRIBUTES,
)
from .coordinator import ParcelConfigEntry, ParcelUpdateCoordinator
from .dates import expected_day, latest_event_date, read_event_dates

PLATFORMS = [Platform.SENSOR]
_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ParcelConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Parcel sensor platform from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            RecentShipment(coordinator),
            ActiveShipment(coordinator),
            CollectionShipment(coordinator),
            RawShipmentData(coordinator),
            NormalizedShipmentData(coordinator),
        ],
    )


class RecentShipment(CoordinatorEntity, RestoreEntity, SensorEntity):
    """Representation of a sensor that fetches the top value from an API."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ParcelUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._hass_custom_attributes = {}
        self._attr_translation_key = "recent_shipment"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_recent_shipment"
        self._globalid = "Parcel_Recent_Shipment"
        self._attr_icon = "mdi:package"
        self._attr_state = None

    async def async_added_to_hass(self) -> None:
        """Restore last known state when added to hass."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            self._attr_state = last_state.state
            if last_state.attributes:
                self._hass_custom_attributes = dict(last_state.attributes)
        # Setup has already fetched (or loaded cached) data, so apply it now
        # rather than requesting another refresh, which would use an API call.
        if self.coordinator.data:
            self._handle_coordinator_update()

    @property
    def device_info(self):
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.config_entry.entry_id)},
            "name": "Parcel App",
            "manufacturer": "Parcel App",
            "model": "Cloud API",
            "entry_type": "service",
        }

    @property
    def state(self) -> Any:
        """Return the current state of the sensor."""
        return self._attr_state

    @property
    def extra_state_attributes(self):
        """Return the state attributes of the sensor."""
        return self._hass_custom_attributes

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        parcel_api_data = self.coordinator.data

        if parcel_api_data["deliveries"] == []:
            self._attr_state = "No parcels for now.."
            self._attr_icon = "mdi:close-circle"
            self._hass_custom_attributes = EMPTY_ATTRIBUTES.copy()
        elif parcel_api_data["deliveries"]:
            data = parcel_api_data["deliveries"]
            carrier_codes = parcel_api_data["carrier_codes"]
            try:
                description = data[0]["description"]
            except KeyError:
                description = "No description"
            try:
                tracking_number = data[0]["tracking_number"]
            except KeyError:
                tracking_number = "Unknown"
            try:
                date_expected = expected_day(data[0]["date_expected"])
            except KeyError:
                date_expected = "Unknown"
            try:
                date_expected_end = expected_day(data[0]["date_expected_end"])
            except KeyError:
                date_expected_end = None
            try:
                timestamp_expected_raw = data[0]["timestamp_expected"]
                timestamp_expected = datetime.fromtimestamp(timestamp_expected_raw)
            except (KeyError, TypeError):
                timestamp_expected = None
            try:
                timestamp_expected_end_raw = data[0]["timestamp_expected_end"]
                timestamp_expected_end = datetime.fromtimestamp(timestamp_expected_end_raw)
            except (KeyError, TypeError):
                timestamp_expected_end = None
            try:
                data[0]["events"][0]["date"]
                latest = latest_event_date(
                    data[0]["events"], frozen=data[0].get("status_code") == 1
                )
                event_date = latest.day if latest else None
            except (KeyError, IndexError, TypeError):
                event_date = "Unknown"
            try:
                event_location = data[0]["events"][0]["location"]
            except (KeyError, IndexError):
                event_location = "Unknown"
            try:
                status = DELIVERY_STATUS_CODES[data[0]["status_code"]]
                self._attr_state = status
            except (KeyError, IndexError, TypeError):
                status = "Unknown"
                self._attr_state = status
            try:
                carrier = carrier_codes[data[0]["carrier_code"]]
            except KeyError:
                carrier = "Unknown"
            try:
                extra_information = data[0]["extra_information"]
            except KeyError:
                extra_information = None
            attributes = {
                "full_description": description,
                "tracking_number": tracking_number,
                "date_expected": date_expected,
                "date_expected_end": date_expected_end,
                "timestamp_expected": timestamp_expected,
                "timestamp_expected_end": timestamp_expected_end,
                "event_date": event_date,
                "event_location": event_location,
                "status": status,
                "carrier": carrier,
                "extra_information": extra_information,
            }
            self._hass_custom_attributes = attributes

        self.async_write_ha_state()


class ActiveShipment(CoordinatorEntity, RestoreEntity, SensorEntity):
    """Representation of a sensor that manipulates the data from the API, presents the next parcel due, and presents multiple attributes."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "parcels"

    def __init__(self, coordinator: ParcelUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._hass_custom_attributes = {}
        self._attr_translation_key = "active_shipment"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_active_shipment"
        self._globalid = "Parcel_Active_Shipment"
        self._attr_icon = "mdi:package"
        self._attr_state = None

    async def async_added_to_hass(self) -> None:
        """Restore last known state when added to hass."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._attr_state = int(last_state.state)
            except (ValueError, TypeError):
                self._attr_state = last_state.state
            if last_state.attributes:
                self._hass_custom_attributes = dict(last_state.attributes)
        # Setup has already fetched (or loaded cached) data, so apply it now
        # rather than requesting another refresh, which would use an API call.
        if self.coordinator.data:
            self._handle_coordinator_update()

    @property
    def device_info(self):
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.config_entry.entry_id)},
            "name": "Parcel App",
            "manufacturer": "Parcel App",
            "model": "Cloud API",
            "entry_type": "service",
        }

    @property
    def state(self) -> Any:
        """Return the current state of the sensor."""
        return self._attr_state

    @property
    def extra_state_attributes(self):
        """Return the state attributes of the sensor."""
        return self._hass_custom_attributes

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        parcel_api_data = self.coordinator.data
        shipments = []
        active_shipments = []
        traceable_active_shipments = []
        delivered_today_shipments = []
        today = dt_util.now().date()

        if parcel_api_data["deliveries"] == []:
            self._attr_state = 0
            self._attr_icon = "mdi:close-circle"
            self._hass_custom_attributes = EMPTY_ATTRIBUTES.copy()
            self._hass_custom_attributes["delivered_today"] = 0
            self._hass_custom_attributes["status_text"] = "No parcels for now.."
        elif parcel_api_data["deliveries"]:
            data = parcel_api_data["deliveries"]
            carrier_codes = parcel_api_data["carrier_codes"]
            for item in data:
                # These are the mandatory properties
                carrier_code = item["carrier_code"]
                description = item["description"]
                status_code = item["status_code"]
                tracking_number = item["tracking_number"]
                # These are the optional properties
                # Events _should_ be present
                try:
                    events = item["events"]
                except KeyError:
                    events = "None"
                # Extra information is rarely present, so don't raise a KeyError
                try:
                    extra_information = item["extra_information"]
                except KeyError:
                    extra_information = None
                # Parcel's expected date. Delivered and collectable parcels often
                # have none, so their latest event (the delivery) stands in.
                if "date_expected" in item:
                    date_expected = expected_day(item["date_expected"])
                elif status_code in [0, 3]:
                    latest = latest_event_date(events)
                    # A carrier in a timezone ahead can already be on
                    # tomorrow; that delivery happened today here.
                    date_expected = min(latest.day, today) if latest else None
                else:
                    date_expected = None
                date_expected_end = expected_day(item.get("date_expected_end"))
                try:
                    timestamp_expected_raw = item["timestamp_expected"]
                    try:
                        timestamp_expected = datetime.fromtimestamp(
                            timestamp_expected_raw
                        )
                    except (ValueError, TypeError, OSError, OverflowError):
                        timestamp_expected = None
                except KeyError:
                    timestamp_expected = None
                try:
                    timestamp_expected_end_raw = item["timestamp_expected_end"]
                    try:
                        timestamp_expected_end = datetime.fromtimestamp(
                            timestamp_expected_end_raw
                        )
                    except (ValueError, TypeError, OSError, OverflowError):
                        timestamp_expected_end = None
                except KeyError:
                    timestamp_expected_end = None
                new_shipment = Shipment(
                    carrier_code=carrier_code,
                    description=description,
                    status_code=status_code,
                    tracking_number=tracking_number,
                    extra_information=extra_information,
                    date_expected=date_expected,
                    date_expected_end=date_expected_end,
                    timestamp_expected=timestamp_expected,
                    timestamp_expected_end=timestamp_expected_end,
                    events=events,
                )
                shipments.append(new_shipment)
                # Build the active shipments list, but remove any delivered parcels, including collectable ones
                # Maybe frozen parcels should not be treated as active either?
                if new_shipment.status_code not in [0,3]:
                    # if new_shipment.date_expected is None:
                    active_shipments.append(new_shipment)
                    if new_shipment.date_expected is not None:
                        # Build a list of active shipments that have a date_expected key which is today or in the future
                        if today <= new_shipment.date_expected:                     
                            traceable_active_shipments.append(new_shipment)
                elif new_shipment.status_code == 0:
                    if new_shipment.date_expected is not None:
                        if new_shipment.date_expected == today:
                            delivered_today_shipments.append(new_shipment)
                    
            # catch if there are no active shipments
            if len(traceable_active_shipments) == 0:
                if len(active_shipments) == 0:
                    days_until_next_delivery = -1
                else:
                    # Treat as unknown but something IS coming
                    days_until_next_delivery = -2
                next_traceable_shipment = EMPTY_SHIPMENT
            else:
                try:
                    # sort the traceable active shipments list so the next shipment is first
                    traceable_active_shipments.sort(key=lambda x: x.date_expected)
                    next_traceable_shipment = traceable_active_shipments[0]
                    next_delivery_date = next_traceable_shipment.date_expected
                    days_until_next_delivery = (next_delivery_date - today).days
                except ValueError:
                    # Treat as unknown but something IS coming
                    next_traceable_shipment = EMPTY_SHIPMENT
                    days_until_next_delivery = -3
            # Set the icon based upon the days until next delivery
            if days_until_next_delivery == -3:
                icon = "mdi:close-circle"
            elif days_until_next_delivery == -2:
                icon = "mdi:help-circle"
            elif days_until_next_delivery == -1:
                icon = "mdi:shopping"
            elif days_until_next_delivery == 0:
                icon = "mdi:package"
            elif days_until_next_delivery > 9:
                icon = "mdi:numeric-9-plus-circle"
            else:
                icon = "mdi:numeric-" + str(days_until_next_delivery) + "-circle"
            self._attr_icon = icon
            # Count the number of parcels arriving today
            arriving_today = sum(
                shipment.date_expected == today
                for shipment in traceable_active_shipments
            )
            # Set up the verbose text
            if arriving_today > 0:
                if arriving_today == 1:
                    verbose = "1 parcel"
                else:
                    verbose = str(arriving_today) + " parcels"
            elif days_until_next_delivery > 0:
                if days_until_next_delivery == 1:
                    verbose = "in 1 day"
                else:
                    verbose = "in " + str(days_until_next_delivery) + " days"
            elif days_until_next_delivery == -2:
                if len(active_shipments) == 1:
                    verbose = "1 active parcel"
                else:
                    verbose = str(len(active_shipments)) + " active parcels"
            else:
                verbose = "No parcels for now.."
            try:
                description = next_traceable_shipment.description
            except KeyError:
                description = "No description"
            try:
                tracking_number = next_traceable_shipment.tracking_number
            except KeyError:
                tracking_number = "Unknown"
            # This would've been caught earlier, but for consistency
            try:
                date_expected = next_traceable_shipment.date_expected
            except KeyError:
                date_expected = "Unknown"
            # Catch the error codes before returning the days_until_delivery
            if days_until_next_delivery < 0:
                days_until_next_delivery = RETURN_CODES[days_until_next_delivery]
            # Retrieve further details of the next shipment if they exist
            next_traceable_shipment_events = next_traceable_shipment.events
            if len(next_traceable_shipment_events) > 0:
                try:
                    event = next_traceable_shipment.events[0]["event"]
                except KeyError:
                    event = "Unknown"
                try:
                    next_traceable_shipment.events[0]["date"]
                    latest = latest_event_date(
                        next_traceable_shipment.events,
                        frozen=next_traceable_shipment.status_code == 1,
                    )
                    event_date = latest.day if latest else None
                except KeyError:
                    event_date = "Unknown"
                try:
                    event_location = next_traceable_shipment.events[0]["location"]
                except KeyError:
                    event_location = "Unknown"
            else:
                event = "Unknown"
                event_date = "Unknown"
                event_location = "Unknown"
            try:
                next_delivery_status = DELIVERY_STATUS_CODES[
                    next_traceable_shipment.status_code
                ]
            except (KeyError, TypeError):
                next_delivery_status = "Unknown"
            try:
                next_delivery_carrier = carrier_codes[
                    next_traceable_shipment.carrier_code
                ]
            except KeyError:
                next_delivery_carrier = "Unknown"
            delivered_today = len(delivered_today_shipments)
          # Set the attributes
            self._attr_state = len(active_shipments)
            self._hass_custom_attributes = {
                "status_text": verbose,
                "number_of_active_parcels": len(active_shipments),
                "parcels_arriving_today": arriving_today,
                "full_description": description,
                "tracking_number": tracking_number,
                "extra_information": next_traceable_shipment.extra_information,
                "date_expected": date_expected,
                "date_expected_end": next_traceable_shipment.date_expected_end,
                "timestamp_expected": next_traceable_shipment.timestamp_expected,
                "timestamp_expected_end": next_traceable_shipment.timestamp_expected_end,
                "days_until_next_delivery": days_until_next_delivery,
                "event": event,
                "event_date": event_date,
                "event_location": event_location,
                "next_delivery_status": next_delivery_status,
                "next_delivery_carrier": next_delivery_carrier,
                "delivered_today": delivered_today,
            }

        self.async_write_ha_state()


class CollectionShipment(CoordinatorEntity, RestoreEntity, SensorEntity):
    """Representation of a sensor that reports any parcels currently ready for collection."""

    _attr_has_entity_name = True
    # Disabled by default
    _attr_entity_registry_enabled_default = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "parcels"

    def __init__(self, coordinator: ParcelUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._hass_custom_attributes = {}
        self._attr_translation_key = "collection_shipment"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_collection_shipment"
        self._globalid = "Parcel_Collection_Shipment"
        self._attr_icon = "mdi:package-up"
        self._attr_state = None

    async def async_added_to_hass(self) -> None:
        """Restore last known state when added to hass."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            try:
                self._attr_state = int(last_state.state)
            except (ValueError, TypeError):
                self._attr_state = last_state.state
            if last_state.attributes:
                self._hass_custom_attributes = dict(last_state.attributes)
        # Setup has already fetched (or loaded cached) data, so apply it now
        # rather than requesting another refresh, which would use an API call.
        if self.coordinator.data:
            self._handle_coordinator_update()

    @property
    def device_info(self):
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.config_entry.entry_id)},
            "name": "Parcel App",
            "manufacturer": "Parcel App",
            "model": "Cloud API",
            "entry_type": "service",
        }

    @property
    def state(self) -> Any:
        """Return the current state of the sensor."""
        return self._attr_state

    @property
    def extra_state_attributes(self):
        """Return the state attributes of the sensor."""
        return self._hass_custom_attributes

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        parcel_api_data = self.coordinator.data
        collectable_shipments = [] 

        if parcel_api_data["deliveries"]:
            data = parcel_api_data["deliveries"]
            for item in data:
                # These are the mandatory properties
                carrier_code = item["carrier_code"]
                description = item["description"]
                status_code = item["status_code"]
                tracking_number = item["tracking_number"]
                # These are the optional properties
                # Events _should_ be present
                try:
                    events = item["events"]
                except KeyError:
                    events = "None"
                # The collection location _should_ be the location in the latest event
                try:
                    location = events[0]["location"]
                except (KeyError, IndexError, TypeError):
                    location = "Unknown"
                # The collection date/time _should_ be the date in the latest event
                # For this version this will only return the datetime as given by the carrier
                try:
                    delivered = events[0]["date"]
                except (KeyError, IndexError, TypeError):
                    delivered = "Unknown"
                if status_code == 3:
                    new_shipment = {
                        "description": description,
                        "location": location,
                        "delivered": delivered,
                    }
                    collectable_shipments.append(new_shipment)
            collectables = len(collectable_shipments)
            self._attr_state = collectables
            icon = "mdi:package-up"
            if 0 < collectables < 10:
                icon = "mdi:numeric-" + str(collectables) + "-circle"
            elif 10 <= collectables:
                icon = "mdi:numeric-9-plus-circle"
            self._attr_icon = icon
            self._hass_custom_attributes = {                
                "collectable_shipments": collectable_shipments,
            }
        else:
            self._attr_state = 0
            self._hass_custom_attributes = {
                "collectable_shipments": collectable_shipments,
            }

        self.async_write_ha_state()


class RawShipmentData(CoordinatorEntity, RestoreEntity, SensorEntity):
    """Representation of a sensor that fetches the raw data from the API."""

    _attr_has_entity_name = True
    # Disabled by default
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: ParcelUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._hass_custom_attributes = {}
        self._attr_translation_key = "raw_shipment_data"
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_raw_shipment_data"
        self._globalid = "Parcel_Raw_Shipment_Data"
        self._attr_icon = "mdi:package-down"
        self._attr_state = None

    async def async_added_to_hass(self) -> None:
        """Restore last known state when added to hass."""
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is not None:
            self._attr_state = last_state.state
            if last_state.attributes:
                self._hass_custom_attributes = dict(last_state.attributes)
        # Setup has already fetched (or loaded cached) data, so apply it now
        # rather than requesting another refresh, which would use an API call.
        if self.coordinator.data:
            self._handle_coordinator_update()

    @property
    def device_info(self):
        """Return device information."""
        return {
            "identifiers": {(DOMAIN, self.coordinator.config_entry.entry_id)},
            "name": "Parcel App",
            "manufacturer": "Parcel App",
            "model": "Cloud API",
            "entry_type": "service",
        }

    @property
    def state(self) -> Any:
        """Return the current state of the sensor."""
        return self._attr_state

    @property
    def extra_state_attributes(self):
        """Return the state attributes of the sensor."""
        return self._hass_custom_attributes

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        parcel_api_data = self.coordinator.data

        if parcel_api_data:
            self._attr_state = parcel_api_data["utc_timestamp"]
            self._hass_custom_attributes = {
                "success": parcel_api_data["success"],
                "deliveries": parcel_api_data["deliveries"],
                "carrier_codes_updated": parcel_api_data["carrier_codes_updated"],
                "utc_timestamp": parcel_api_data["utc_timestamp"],
            }

        self.async_write_ha_state()


def normalize_deliveries(deliveries, now=None):
    """Return a copy of the deliveries with each event date in ISO 8601.

    The carrier's original string is kept in ``date_raw``. Events whose date
    cannot be read get ``date`` set to None. ``date_guessed`` is True when the
    day and month could be read either way and nothing said which.
    """
    if not isinstance(deliveries, list):
        return deliveries
    normalized = []
    for delivery in deliveries:
        if not isinstance(delivery, dict):
            normalized.append(delivery)
            continue
        delivery = dict(delivery)
        events = delivery.get("events")
        if isinstance(events, list):
            dates = read_event_dates(
                events, now, frozen=delivery.get("status_code") == 1
            )
            delivery["events"] = [
                {
                    **event,
                    "date": parsed.isoformat() if parsed else None,
                    "date_raw": event.get("date"),
                    "date_guessed": parsed.guessed if parsed else False,
                }
                if isinstance(event, dict)
                else event
                for event, parsed in zip(events, dates)
            ]
        normalized.append(delivery)
    return normalized


class NormalizedShipmentData(RawShipmentData):
    """Raw API data with carrier event dates converted to ISO 8601."""

    def __init__(self, coordinator: ParcelUpdateCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_translation_key = "normalized_shipment_data"
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_normalized_shipment_data"
        )
        self._globalid = "Parcel_Normalized_Shipment_Data"

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        parcel_api_data = self.coordinator.data

        if parcel_api_data:
            self._attr_state = parcel_api_data["utc_timestamp"]
            self._hass_custom_attributes = {
                "success": parcel_api_data["success"],
                "deliveries": normalize_deliveries(parcel_api_data["deliveries"]),
                "carrier_codes_updated": parcel_api_data["carrier_codes_updated"],
                "utc_timestamp": parcel_api_data["utc_timestamp"],
            }

        self.async_write_ha_state()
