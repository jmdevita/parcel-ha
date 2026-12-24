"""parcel-ha's plugin for ha-agent-qa: the fake Parcel API's tools, the test
dashboard, and what the agent needs to know about Parcel data."""

from __future__ import annotations

from ha_agent_qa import Plugin, check, tool

NOTES = """Parcel data comes from a fake Parcel API you control with set_deliveries and \
load_scenario. set_api_failure makes every API call fail with an HTTP status, to test \
error handling and recovery; clear it with 0 when done. All three refresh Home \
Assistant for you.

The parcelapp.add_parcel service (and the card's add field) adds the parcel to the fake \
API: it is in the sensors after the next refresh_and_settle, as information received \
with no events. While set_api_failure is on the fake refuses every add, so the \
integration's error can be seen.

parcelapp.edit_parcel and parcelapp.delete_parcel succeed too, but the fake API does not \
apply them: the parcel stays as it was after a refresh. That is the fake's limit, not a \
fault in the integration. Check the service's response, its notification and its errors.

Dates in set_deliveries may use relative tokens so they stay valid on any day: \
"{{now-3d|%d.%m.%Y %H:%M}}", "{{now+2h|%Y-%m-%dT%H:%M:%SZ}}" (units m, h, d; \
strftime format after the bar). A delivery looks like: {"carrier_code": "dhl", \
"description": "...", "status_code": 2, "tracking_number": "...", \
"date_expected": "<ISO>", "date_expected_end": "<ISO or null>", \
"events": [{"event": "...", "date": "<carrier text>", "location": "..."}]}. \
Events are newest first. status_code: 0 delivered, 1 frozen, 2 in transit, \
3 pickup, 4 out for delivery, 6 failed attempt, 7 exception, 8 info received.

A carrier's date is ambiguous only when day and month are both 12 or below and \
differ: 03.08.2025 is 3 Aug or 8 Mar, but 27.08.2026 can only be 27 Aug and \
12/25/2026 only 25 Dec. The integration settles an ambiguous date from the \
parcel's other events, or by the one reading in the last two weeks; failing \
both it guesses, sets date_guessed and the card shows the carrier's text. Don't \
invent a second reading for a date that has only one.

In view_card, expanding a parcel row shows its latest event, that event's date and \
the expected time."""


class ParcelPlugin(Plugin):
    card_tag = "parcelapp-card"

    def dashboard(self) -> dict:
        return {"views": [{"title": "Parcels", "path": "parcels", "cards": [
            {"type": "custom:parcelapp-card", "title": "Parcels"},
            {"type": "custom:parcelapp-card", "title": "Parcels (incl. delivered)", "delivered": "7_days"},
        ]}]}

    def prompt_notes(self) -> str:
        return NOTES

    # Refresh: settled once HA has asked the fake API for deliveries again.

    async def before_refresh(self, ctx) -> int:
        return len(await ctx.fetch("GET", f"{ctx.url('fake')}/_admin/requests"))

    async def is_settled(self, ctx, marker: int) -> bool:
        requests = await ctx.fetch("GET", f"{ctx.url('fake')}/_admin/requests")
        return any(r["path"].startswith("/external/deliveries/") for r in requests[marker:])

    # Tools

    @tool
    async def list_scenarios(self, ctx):
        """Names of the prepared delivery scenarios."""
        return await ctx.fetch("GET", f"{ctx.url('fake')}/_admin/scenarios")

    @tool
    async def load_scenario(self, ctx, name: str):
        """Replace all deliveries with a prepared scenario and refresh Home Assistant. Returns what the integration should show for each parcel that states it ("expected"): test those first and take them as given.

        Args:
            name: a name from list_scenarios
        """
        result = await ctx.fetch("POST", f"{ctx.url('fake')}/_admin/scenario/{name}")
        ctx.data_source(f"scenario {name}")
        await ctx.refresh()
        return result

    @tool
    async def set_deliveries(self, ctx, deliveries: list[dict]):
        """Replace all deliveries with this list and refresh Home Assistant. Returns the list as the fake API serves it, with date tokens filled in.

        Args:
            deliveries: delivery objects in the Parcel API's shape
        """
        result = await ctx.fetch("POST", f"{ctx.url('fake')}/_admin/deliveries", deliveries)
        ctx.data_source("set_deliveries", made_by_agent=True)  # its FAILs are marked in the report
        await ctx.refresh()
        served = await ctx.fetch("GET", f"{ctx.url('fake')}/_admin/deliveries")
        return {**result, "as_served": served["deliveries"]}

    @tool
    async def set_api_failure(self, ctx, status: int = 0):
        """Make every Parcel API call fail with this HTTP status, for example 401, 429 (sent with Retry-After: 60) or 500, then refresh Home Assistant. Pass 0 to make the API work again. The deliveries are kept, so they come back once the failure is cleared.

        Args:
            status: HTTP status for every call, or 0 to clear the failure
        """
        if status:
            ctx.expect_errors(True)  # errors logged while it fails are on purpose, not a failed run
        result = await ctx.fetch("POST", f"{ctx.url('fake')}/_admin/fail", {"status": status or None})
        await ctx.refresh()
        if not status:
            ctx.expect_errors(False)
        return result

    # Checks

    @check
    async def sensors_available(self, ctx):
        """No parcel sensor is unavailable at the end of the run."""
        bad = [s["entity_id"] for s in await ctx.sensors() if s["state"] == "unavailable"]
        assert not bad, f"unavailable: {', '.join(bad)}"
