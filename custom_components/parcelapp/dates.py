"""Read the dates Parcel and the carriers send.

There are two kinds:

- Expected delivery dates (``date_expected``, ``date_expected_end``) come from
  Parcel itself and are ISO 8601 as far as we've seen. ``read_expected`` reads
  them, and other text only when it can't be read two ways.
- Event dates (``events[].date``) are the carrier's own text, in whatever
  format the carrier uses: ``04.12.2026 15:51``, ``Friday, 4 December 2:20 pm``,
  ``December 4, 2026 07:14`` and so on. ``read_event_dates`` reads all of one
  parcel's events together, because a date like ``04.12.2026`` can be 4 Dec or
  12 Apr, and another event on the same parcel can settle which.

Event times are kept as the carrier wrote them, without a timezone, and any
zone in the text is ignored, numeric offsets and ``Z`` included. Most carriers
give no zone at all and Parcel doesn't say which one they use, so converting
only the times that do name one would mix converted and unconverted times on
the same parcel, with no way to tell them apart. Showing every time as the
carrier wrote it is consistent. Named zones would be unreliable anyway: the
same abbreviation means different zones in different countries (``CST``,
``IST``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import re
from typing import Any

from dateutil.parser import ParserError, parse

from homeassistant.util import dt as dt_util

# How far ahead of now an event may be and still count as past, for carriers
# in a timezone ahead of Home Assistant's.
FUTURE_SLACK = timedelta(days=1)

# How far back an ambiguous date can be and still be read as recent.
RECENT = timedelta(days=14)

# Two defaults that differ in every field, to tell which fields a string
# actually contained. Both years are leap years so "February 29" parses, and
# the days are more than a week apart so a weekday name can't move both to the
# same day.
_PROBE_A = datetime(2000, 1, 1, 0, 0)
_PROBE_B = datetime(2004, 2, 15, 1, 1)

# A numeric day and month, in either order, with an optional year:
# 04.12.2026, 12/04/26, 4-12. Year-first dates (2026/12/04) don't match.
_NUMERIC = re.compile(
    r"(?<![\d./-])(\d{1,2})[./-](\d{1,2})(?:[./-](\d{4}|\d{2}))?(?![./-]?\d)"
)

# A time of day such as 10:00 or 9:30:15.
_TIME = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")

# The start of an ISO 8601 date or date and time. Anything after it, such as
# an offset or the end of a delivery window, is left out.
_ISO_PREFIX = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?")


@dataclass(frozen=True)
class EventDate:
    """An event date read from a carrier's text.

    ``value`` is a ``datetime`` when the text had a time of day and a ``date``
    when it didn't, in the carrier's local time. ``guessed`` is True when the
    day and month could be read either way and nothing on the parcel said
    which, so the reading closest to now was taken.
    """

    value: datetime | date
    guessed: bool = False

    @property
    def day(self) -> date:
        """Return the calendar day of the event."""
        return self.value.date() if isinstance(self.value, datetime) else self.value

    def isoformat(self) -> str:
        """Return the event date in ISO 8601."""
        return self.value.isoformat()


def _now() -> datetime:
    """Return Home Assistant's current local time, without a timezone."""
    return dt_util.now().replace(tzinfo=None)


def _clean(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    text = " ".join(raw.split())
    return text or None


def _at(value: datetime | date) -> datetime:
    return value if isinstance(value, datetime) else datetime(value.year, value.month, value.day)


def _order(text: str) -> bool | None:
    """Return True if the text is provably day-first, False if month-first."""
    match = _NUMERIC.search(text)
    if match is None:
        return None
    first, second = int(match.group(1)), int(match.group(2))
    if first > 12 >= second:
        return True
    if second > 12 >= first:
        return False
    return None


def _ambiguous(text: str) -> bool:
    """Return True if the day and month could be read either way."""
    match = _NUMERIC.search(text)
    if match is None:
        return False
    first, second = int(match.group(1)), int(match.group(2))
    return first != second and first <= 12 and second <= 12


def _slash_yearless(text: str) -> str:
    """Write a dotted day and month without a year with a slash instead.

    dateutil reads ``25.11`` as a decimal number rather than a date, so
    ``25.11 10:00`` and the German ``25.11.`` would not read at all.
    ``25/11`` reads the same way round as ``25.11`` does.
    """
    match = _NUMERIC.search(text)
    if match is None or match.group(3) is not None or "." not in match.group(0):
        return text
    first, second = int(match.group(1)), int(match.group(2))
    # Not a day and a month (15.51 is a time).
    if max(first, second) > 31 or min(first, second) > 12 or 0 in (first, second):
        return text
    return f"{text[:match.start()]}{first}/{second}{text[match.end():]}"


def _probe(text: str, dayfirst: bool) -> tuple[datetime, datetime] | None:
    """Parse a date twice with different defaults, or None if it isn't a date.

    Fields that differ between the two results were missing from the text.
    """
    text = _slash_yearless(text)
    try:
        probe_a = parse(text, dayfirst=dayfirst, fuzzy=True, ignoretz=True, default=_PROBE_A)
        probe_b = parse(text, dayfirst=dayfirst, fuzzy=True, ignoretz=True, default=_PROBE_B)
    except (ParserError, ValueError, OverflowError, TypeError):
        return None
    # Without a month and day ("10:33", "Today", "December 2026") it isn't a date.
    if probe_a.month != probe_b.month or probe_a.day != probe_b.day:
        return None
    return probe_a, probe_b


def _read(text: str, dayfirst: bool, now: datetime) -> datetime | date | None:
    """Read one interpretation of a carrier's date, or None."""
    probes = _probe(text, dayfirst)
    if probes is None:
        return None
    probe_a, probe_b = probes

    value = probe_a
    if probe_a.year != probe_b.year:
        # The carrier left out the year. Events are in the past, so take the
        # latest year that doesn't put this one in the future; next year is
        # there for New Year in a timezone ahead. Feb 29 skips other years.
        for year in (now.year + 1, now.year, now.year - 1, now.year - 2):
            try:
                candidate = probe_a.replace(year=year)
            except ValueError:
                continue
            if candidate - now <= FUTURE_SLACK:
                value = candidate
                break
        else:
            return None

    has_time = probe_a.hour == probe_b.hour
    return value if has_time else value.date()


def read_event_date(
    raw: Any, dayfirst: bool | None, now: datetime, recent: bool = True
) -> EventDate | None:
    """Read one event date, given the parcel's day/month order if known.

    With ``recent`` False, an ambiguous date is not settled by which reading
    is recent (see ``read_event_dates``).
    """
    text = _clean(raw)
    if text is None:
        return None

    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        pass
    else:
        value = value.replace(tzinfo=None)
        return EventDate(value if re.search(r"[T ]\d", text) else value.date())

    own = _order(text)
    if own is None and _ambiguous(text):
        if dayfirst is not None:
            own = dayfirst
        elif recent:
            own = _recent_order(text, now)
    if own is not None or not _ambiguous(text):
        value = _read(text, bool(own), now)
        return EventDate(value) if value is not None else None

    # Nothing says which way round it is: take the reading closest to now,
    # preferring ones that aren't in the future, and say it's a guess.
    readings = [v for flag in (True, False) if (v := _read(text, flag, now)) is not None]
    if not readings:
        return None
    best = min(readings, key=lambda v: (_at(v) - now > FUTURE_SLACK, abs(_at(v) - now)))
    return EventDate(best, guessed=len(set(readings)) > 1)


def _recent_order(text: str, now: datetime) -> bool | None:
    """Return the order under which an ambiguous date is recent, if only one is.

    The two readings of an ambiguous date are always at least four weeks
    apart (04.12 is 4 Dec or 12 Apr; 11.12 is 11 Dec or 12 Nov), so at most
    one of them falls in the last two weeks. When one does, that's the date:
    a carrier's latest event is almost always recent.
    """
    recent = [
        flag
        for flag in (True, False)
        if (value := _read(text, flag, now)) is not None
        and -RECENT <= _at(value) - now <= FUTURE_SLACK
    ]
    return recent[0] if len(recent) == 1 else None


def read_event_dates(
    events: Any, now: datetime | None = None, frozen: bool = False
) -> list[EventDate | None]:
    """Read every event date of one parcel, in the same order as the events.

    A carrier writes all of a parcel's dates the same way round, so one
    event settles the order for the rest: first an event whose day is over 12,
    otherwise the latest event (the first one with a date) when it can be read
    either way and only one of its readings is recent. If the events disagree
    (a parcel handed between carriers), each is read on its own.

    The recent rule assumes the latest event is recent. That's wrong for a
    parcel with no updates for weeks, whose old date may read as recent the
    other way round (03/12 written month-first in March reads as 3 Dec). So
    it's skipped for ``frozen`` parcels, which Parcel marks when there have
    been no updates for a long time. Parcel doesn't say how long that is, so a
    stalled parcel it still lists as in transit can still be read the wrong
    way round without being marked as a guess.
    """
    if not isinstance(events, list):
        return []
    now = now or _now()
    recent = not frozen
    texts = [_clean(e.get("date")) if isinstance(e, dict) else None for e in events]
    orders = {order for text in texts if text and (order := _order(text)) is not None}
    if len(orders) == 1:
        dayfirst = orders.pop()
    elif not orders:
        # Only the latest event can be assumed recent, so an older one doesn't
        # stand in for it when the latest has a month name.
        latest = next(
            (text for text in texts if text and _probe(text, True) is not None),
            None,
        )
        dayfirst = (
            _recent_order(latest, now)
            if latest and recent and _ambiguous(latest)
            else None
        )
    else:
        dayfirst = None
    return [read_event_date(text, dayfirst, now, recent) for text in texts]


def latest_event_date(
    events: Any, now: datetime | None = None, frozen: bool = False
) -> EventDate | None:
    """Read the date of a parcel's latest event (the first in the list)."""
    dates = read_event_dates(events, now, frozen)
    return dates[0] if dates else None


def read_expected(raw: Any) -> datetime | date | None:
    """Read one of Parcel's expected delivery dates.

    Returns a ``datetime`` when it has a time of day, a ``date`` when it
    doesn't, or None when it can't be read. Any offset is left out, so the
    time is the one Parcel gave.

    Every expected date we've seen is ISO 8601, but Parcel's docs don't
    promise it. Other text is read only when it has a year and can't be read
    two ways (a month name, or a day over 12); anything else is None rather
    than a guess.
    """
    text = _clean(raw)
    if text is None:
        return None
    match = _ISO_PREFIX.match(text)
    if match is not None:
        try:
            value = datetime.fromisoformat(match.group(0))
        except ValueError:
            return None
        return value if len(match.group(0)) > 10 else value.date()
    if _ambiguous(text):
        return None
    # A delivery window ("between 10:00 and 12:00") has two times. Which one
    # is meant can't be told, so the times are dropped and only the day kept.
    window = len(_TIME.findall(text)) > 1
    probes = _probe(_TIME.sub(" ", text) if window else text, bool(_order(text)))
    if probes is None:
        return None
    probe_a, probe_b = probes
    if probe_a.year != probe_b.year:
        return None
    if window or probe_a.hour != probe_b.hour:
        return probe_a.date()
    return probe_a


def expected_day(raw: Any) -> date | None:
    """Return the day of one of Parcel's expected delivery dates."""
    value = read_expected(raw)
    return value.date() if isinstance(value, datetime) else value
