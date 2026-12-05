"""Tests for reading Parcel's and the carriers' dates, and the normalized sensor."""

import copy
from datetime import date, datetime
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.parcelapp.coordinator import ParcelUpdateCoordinator
from custom_components.parcelapp.dates import (
    expected_day,
    latest_event_date,
    read_event_date,
    read_event_dates,
    read_expected,
)
from custom_components.parcelapp.sensor import (
    NormalizedShipmentData,
    normalize_deliveries,
)

NOW = datetime(2026, 12, 5, 10, 0)


def _iso(raw, now=NOW):
    result = read_event_date(raw, None, now)
    return result.isoformat() if result else None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Formats from issue #51 and from users' accounts
        ("Tuesday, May 13 1:31 PM", "2026-05-13T13:31:00"),
        ("Wednesday, April 30 ", "2026-04-30"),
        ("May 13, 2026 13:31", "2026-05-13T13:31:00"),
        ("05.13.2026 13:31", "2026-05-13T13:31:00"),
        ("24.03.2026 12:02", "2026-03-24T12:02:00"),
        ("04.12.2026 15:51", "2026-12-04T15:51:00"),
        ("Friday, 4 December 2:20 pm", "2026-12-04T14:20:00"),
        ("December 4, 2026 07:14", "2026-12-04T07:14:00"),
        ("March  31 2026  10:33", "2026-03-31T10:33:00"),
        ("15:51 04.12.2026", "2026-12-04T15:51:00"),
        ("04/12/26", "2026-12-04"),
        # Dotted without a year, German style included
        ("04.12 15:51", "2026-12-04T15:51:00"),
        ("25.11 10:00", "2026-11-25T10:00:00"),
        ("25.11.", "2026-11-25"),
        ("4.12. 15:51", "2026-12-04T15:51:00"),
        ("2026/12/04 15:51", "2026-12-04T15:51:00"),
        # Already ISO
        ("2026-12-04 15:51:00", "2026-12-04T15:51:00"),
        ("2026-12-04", "2026-12-04"),
        ("20261204", "2026-12-04"),
        # Zones are ignored: the time stays as the carrier wrote it
        ("2026-12-04T15:51:00+11:00", "2026-12-04T15:51:00"),
        ("Fri, 04 Dec 2026 15:51:00 +0100", "2026-12-04T15:51:00"),
        ("Dec 4, 2026 10:00 GMT+8", "2026-12-04T10:00:00"),
        ("Dec 4, 2026 10:00 CST", "2026-12-04T10:00:00"),
        ("Dec 4, 2026 10:00 IST", "2026-12-04T10:00:00"),
        ("May 13, 2026 01:31 PM est", "2026-05-13T13:31:00"),
    ],
)
def test_read_event_date(raw, expected):
    assert _iso(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "   ",
        "--//--",
        "Delivered",
        "10:33",
        "Today 10:33",
        "Thursday",
        "December 2026",
        "4. Dezember 2026 15:51",
        "4 décembre 2026",
        "99999999999999999999",
        12345,
    ],
)
def test_unreadable_event_dates(raw):
    assert read_event_date(raw, None, NOW) is None


def test_same_day_event_from_a_timezone_ahead():
    """23:30 on the 5th, read at 10:00 on the 5th, is the 5th, not 12 May."""
    result = read_event_date("05.12.2026 23:30", None, NOW)
    assert result.isoformat() == "2026-12-05T23:30:00"
    assert not result.guessed


def test_recent_reading_is_not_a_guess():
    """04.12 is 4 Dec or 12 Apr; only 4 Dec is recent, so it's no guess."""
    assert not read_event_date("04.12.2026", None, NOW).guessed


def test_ambiguous_old_date_is_a_guess():
    """04.11 is 4 Nov or 11 Apr; neither is recent, so the closer is a guess."""
    result = read_event_date("04.11.2026", None, NOW)
    assert result.value == date(2026, 11, 4)
    assert result.guessed


def test_given_order_is_used():
    assert read_event_date("04.11.2026", False, NOW).value == date(2026, 4, 11)
    assert not read_event_date("04.11.2026", True, NOW).guessed


def test_parcel_order_from_a_day_over_12():
    """24.11 settles that this parcel's dates are day-first."""
    dates = read_event_dates(
        [{"date": "04.11.2026"}, {"date": "24.10.2026"}], NOW
    )
    assert [d.value for d in dates] == [date(2026, 11, 4), date(2026, 10, 24)]
    assert not any(d.guessed for d in dates)


def test_parcel_order_from_the_latest_event():
    """The latest event is recent, which settles the older ambiguous ones."""
    dates = read_event_dates(
        [{"date": "03.12.2026"}, {"date": "12.01.2026"}], NOW
    )
    assert [d.value for d in dates] == [date(2026, 12, 3), date(2026, 1, 12)]
    assert not any(d.guessed for d in dates)


def test_parcel_order_only_from_the_latest_event():
    """An older event isn't assumed recent when the latest has a month name."""
    dates = read_event_dates(
        [
            {"date": "December 5 08:00"},
            {"date": "03.12.2026"},
            {"date": "11.03.2026"},
        ],
        NOW,
    )
    assert dates[0].value == datetime(2026, 12, 5, 8, 0)
    # Read alone, 03.12 is still 3 Dec: only that reading is recent
    assert dates[1].value == date(2026, 12, 3)
    assert not dates[1].guessed
    # It doesn't settle the order for the rest
    assert dates[2].guessed


def test_parcel_with_conflicting_orders_reads_each_event_alone():
    """A parcel handed between carriers can mix day-first and month-first."""
    dates = read_event_dates(
        [{"date": "12.13.2026"}, {"date": "24.11.2026"}, {"date": "04.11.2026"}],
        datetime(2026, 12, 14, 10, 0),
    )
    assert dates[0].value == date(2026, 12, 13)
    assert dates[1].value == date(2026, 11, 24)
    assert dates[2].guessed


def test_frozen_parcel_is_not_settled_by_a_recent_reading():
    """A stalled parcel's 03/12 may be 12 March, so it stays a guess."""
    events = [{"date": "03/12/2026 09:00"}, {"date": "02/11/2026"}]
    active = read_event_dates(events, NOW)
    frozen = read_event_dates(events, NOW, frozen=True)

    assert not active[0].guessed
    assert frozen[0].guessed
    assert frozen[1].guessed


def test_frozen_parcel_still_uses_a_day_over_12():
    dates = read_event_dates(
        [{"date": "03.12.2026"}, {"date": "24.11.2026"}], NOW, frozen=True
    )
    assert dates[0].value == date(2026, 12, 3)
    assert not dates[0].guessed


def test_read_event_dates_keeps_positions():
    dates = read_event_dates([{"date": "--//--"}, "not a dict", {"date": "04.12.2026"}], NOW)
    assert dates[0] is None
    assert dates[1] is None
    assert dates[2].value == date(2026, 12, 4)
    assert read_event_dates("None", NOW) == []


def test_latest_event_date():
    assert latest_event_date([{"date": "04.12.2026 15:51"}], NOW).day == date(2026, 12, 4)
    assert latest_event_date([], NOW) is None


def test_missing_year_rolls_back_across_new_year():
    """An event from late December read in early January is from last year."""
    jan = datetime(2026, 1, 3, 8, 0)
    assert _iso("Saturday, December 27 9:00 AM", jan) == "2025-12-27T09:00:00"
    assert _iso("Friday, January 2 9:00 AM", jan) == "2026-01-02T09:00:00"


def test_missing_year_just_after_new_year_in_a_zone_ahead():
    assert _iso("January 1 01:00", datetime(2025, 12, 31, 14, 0)) == "2026-01-01T01:00:00"


def test_february_29_without_year():
    assert _iso("February 29 10:00", datetime(2024, 3, 1, 12)) == "2024-02-29T10:00:00"
    assert _iso("February 29 10:00", datetime(2025, 3, 1, 12)) == "2024-02-29T10:00:00"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-12-29 00:00:00", datetime(2026, 12, 29, 0, 0)),
        ("2023-03-07T09:00:00-05:00", datetime(2023, 3, 7, 9, 0)),
        ("2023-03-05T17:00:00Z", datetime(2023, 3, 5, 17, 0)),
        ("2026-12-04 10:00 - 12:00", datetime(2026, 12, 4, 10, 0)),
        ("2026-12-04", date(2026, 12, 4)),
        ("Unknown", None),
        # Not ISO: read only when it can't be read two ways and has a year
        ("December 29, 2026 14:00", datetime(2026, 12, 29, 14, 0)),
        ("29.12.2026", date(2026, 12, 29)),
        ("12/29/2026", date(2026, 12, 29)),
        ("04.12.2026", None),
        ("December 29", None),
        # A window has two times; only the day is kept
        ("29 Dec 2026 between 10:00 and 12:00", date(2026, 12, 29)),
        ("Dec 29 2026 10:00 - 12:00", date(2026, 12, 29)),
        ("", None),
        (None, None),
    ],
)
def test_read_expected(raw, expected):
    assert read_expected(raw) == expected


def test_expected_day():
    assert expected_day("2026-12-29 15:00:00") == date(2026, 12, 29)
    assert expected_day("2026-12-29") == date(2026, 12, 29)
    assert expected_day("Unknown") is None


def test_normalize_deliveries_keeps_raw_and_does_not_mutate_input():
    deliveries = [
        {
            "carrier_code": "au",
            "events": [
                {"event": "Delivered", "date": "04.12.2026 15:51", "location": "X"},
                {"event": "Label created", "date": "", "location": "Y"},
            ],
        },
        {"carrier_code": "dpd", "events": []},
        {"carrier_code": "none"},
    ]
    original = copy.deepcopy(deliveries)

    result = normalize_deliveries(deliveries, NOW)

    assert deliveries == original
    first = result[0]["events"][0]
    assert first["date_raw"] == "04.12.2026 15:51"
    assert first["date"].endswith("-12-04T15:51:00")
    assert first["date_guessed"] is False
    assert first["event"] == "Delivered"
    assert first["location"] == "X"
    assert result[0]["events"][1] == {
        "event": "Label created",
        "date": None,
        "date_raw": "",
        "date_guessed": False,
        "location": "Y",
    }
    assert result[1]["events"] == []
    assert result[2] == {"carrier_code": "none"}


@pytest.mark.asyncio
async def test_normalized_shipment_data_sensor(hass):
    fixtures_path = Path(__file__).parent / "fixtures"
    with open(fixtures_path / "multi.json") as file:
        data = json.load(file)
    data["carrier_codes_updated"] = "2025-05-14 12:00:00.000000"
    data["utc_timestamp"] = "2025-05-14 12:00:00.000000"
    raw_deliveries = copy.deepcopy(data["deliveries"])

    coordinator = AsyncMock(spec=ParcelUpdateCoordinator)
    coordinator.config_entry = AsyncMock(spec=ParcelUpdateCoordinator)
    coordinator.config_entry.entry_id = "test_entry_12345"
    coordinator.data = data

    sensor = NormalizedShipmentData(coordinator)
    sensor.hass = hass
    sensor.async_write_ha_state = Mock()
    sensor._handle_coordinator_update()

    assert sensor.unique_id == "test_entry_12345_normalized_shipment_data"
    assert sensor.entity_registry_enabled_default is False
    assert sensor.state == "2025-05-14 12:00:00.000000"

    attrs = sensor.extra_state_attributes
    assert attrs["success"] is True
    events = attrs["deliveries"][0]["events"]
    assert events[1]["date"] == "2025-03-24T12:02:00"
    assert events[1]["date_raw"] == "24.03.2025 12:02"
    assert attrs["deliveries"][1]["events"][1]["date"] == "2025-03-31T10:33:00"
    # The coordinator data (shared with the raw sensor) is left untouched
    assert data["deliveries"] == raw_deliveries
