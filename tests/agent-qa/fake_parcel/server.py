"""A fake Parcel API for local end-to-end testing.

Serves the endpoints the integration calls, from deliveries you can replace at
any time through the /_admin endpoints. Standard library only.

Dates in loaded scenarios may use relative tokens, so a scenario stays valid
whatever day it is run:

    "{{now-3d|%d.%m.%Y %H:%M}}"   three days ago, formatted with strftime
    "{{now+2h|%Y-%m-%dT%H:%M:%SZ}}"
    "{{now|%A, %B %-d, %Y %-I:%M %p}}"

Units: m (minutes), h (hours), d (days). Times are computed in the zone given
by FAKE_PARCEL_TZ (default UTC), which is the carrier's "local" time.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

SCENARIO_DIR = Path(os.environ.get("FAKE_PARCEL_SCENARIOS", Path(__file__).parent.parent / "scenarios"))
TZ = ZoneInfo(os.environ.get("FAKE_PARCEL_TZ", "UTC"))
CARRIERS = {
    "ups": "UPS",
    "fedex": "FedEx",
    "usps": "USPS",
    "dhl": "DHL",
    "auspost": "Australia Post",
    "royalmail": "Royal Mail",
    "postnl": "PostNL",
    "cainiao": "Cainiao",
}

TOKEN = re.compile(r"\{\{now(?:([+-]\d+)([mhd]))?(?:\|([^}]*))?\}\}")
UNITS = {"m": "minutes", "h": "hours", "d": "days"}

_lock = threading.Lock()
_state: dict = {"deliveries": [], "scenario": None, "requests": [], "fail": None}


def render(value):
    """Replace relative-date tokens anywhere in a JSON value."""
    if isinstance(value, str):
        def sub(match: re.Match) -> str:
            offset, unit, fmt = match.groups()
            moment = datetime.now(TZ)
            if offset:
                moment += timedelta(**{UNITS[unit]: int(offset)})
            return moment.strftime(fmt or "%Y-%m-%dT%H:%M:%S%z")

        return TOKEN.sub(sub, value)
    if isinstance(value, list):
        return [render(v) for v in value]
    if isinstance(value, dict):
        return {k: render(v) for k, v in value.items()}
    return value


def load_scenario(name: str) -> list:
    path = SCENARIO_DIR / f"{name}.json"
    if not path.resolve().is_relative_to(SCENARIO_DIR.resolve()) or not path.exists():
        raise FileNotFoundError(name)
    data = json.loads(path.read_text())
    return data["deliveries"] if isinstance(data, dict) else data


def split_expectations(deliveries: list) -> tuple[list, list]:
    """A scenario's deliveries may carry "qa_expect": what the integration should
    show for that parcel. The API never serves it; the agent gets it instead."""
    served, expected = [], []
    for item in deliveries:
        item = dict(item)
        expect = item.pop("qa_expect", None)
        served.append(item)
        if expect:
            expected.append({"tracking_number": item.get("tracking_number"),
                             "description": item.get("description"), "expect": expect})
    return served, expected


class Handler(BaseHTTPRequestHandler):
    server_version = "FakeParcel/1"

    def _send(self, status: int, body, headers: dict | None = None) -> None:
        raw = json.dumps(body, indent=2).encode() if not isinstance(body, bytes) else body
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if "json" in (self.headers.get("Content-Type") or ""):
            return json.loads(raw or b"null")
        return raw.decode(errors="replace")

    def _record(self, body=None) -> None:
        with _lock:
            _state["requests"].append(
                {
                    "time": datetime.now(TZ).isoformat(timespec="seconds"),
                    "method": self.command,
                    "path": self.path,
                    "body": body,
                }
            )
            del _state["requests"][:-200]

    def log_message(self, fmt, *args):  # quieter, one line per request
        sys.stderr.write(f"{self.command} {self.path} -> {args[1] if len(args) > 1 else ''}\n")

    # Parcel API ---------------------------------------------------------

    def do_GET(self):
        path = urlparse(self.path).path
        if path.startswith("/_admin"):
            return self._admin_get(path)
        self._record()
        if _state["fail"]:
            status = int(_state["fail"])
            return self._send(status, {"success": False, "error_message": "fake failure"},
                              {"Retry-After": "60"} if status == 429 else None)
        if path == "/external/supported_carriers.json":
            return self._send(200, CARRIERS)
        if path == "/external/deliveries/":
            if not self.headers.get("api-key"):
                return self._send(401, {"success": False, "error_message": "missing api-key"})
            with _lock:
                deliveries = json.loads(json.dumps(_state["deliveries"]))
            return self._send(200, {"success": True, "deliveries": deliveries})
        return self._send(404, {"success": False, "error_message": f"unknown path {path}"})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self._body()
        if path.startswith("/_admin"):
            return self._admin_post(path, body)
        self._record(body)
        if _state["fail"]:
            status = int(_state["fail"])
            return self._send(status, {"success": False, "error_message": "fake failure"},
                              {"Retry-After": "60"} if status == 429 else None)
        if path == "/external/add-delivery/":
            return self._add_delivery(body)
        if path in ("/delete-ajax.php", "/edit-ajax.php"):
            return self._send(200, b"OK")
        return self._send(404, {"success": False, "error_message": f"unknown path {path}"})

    def _add_delivery(self, body):
        """Store the parcel, so the next deliveries request serves it: newly
        added, with no events yet (status 8, information received)."""
        if not self.headers.get("api-key"):
            return self._send(401, {"success": False, "error_message": "missing api-key"})
        body = body if isinstance(body, dict) else {}
        missing = [k for k in ("tracking_number", "carrier_code", "description") if not str(body.get(k) or "").strip()]
        if missing:
            return self._send(400, {"success": False, "error_message": f"missing {', '.join(missing)}"})
        delivery = {"carrier_code": body["carrier_code"], "description": body["description"], "status_code": 8,
                    "tracking_number": str(body["tracking_number"]), "date_expected": None, "events": []}
        with _lock:
            _state["deliveries"] = [d for d in _state["deliveries"]
                                    if d.get("tracking_number") != delivery["tracking_number"]] + [delivery]
        return self._send(200, {"success": True})

    # Admin --------------------------------------------------------------

    def _admin_get(self, path: str):
        with _lock:
            if path == "/_admin/deliveries":
                return self._send(200, {"scenario": _state["scenario"], "deliveries": _state["deliveries"]})
            if path == "/_admin/requests":
                return self._send(200, _state["requests"])
        if path == "/_admin/scenarios":
            return self._send(200, sorted(p.stem for p in SCENARIO_DIR.glob("*.json")))
        return self._send(404, {"error": "unknown admin path"})

    def _admin_post(self, path: str, body):
        try:
            if path == "/_admin/deliveries":
                deliveries = body["deliveries"] if isinstance(body, dict) else body
                with _lock:
                    _state["deliveries"] = render(deliveries)
                    _state["scenario"] = "custom"
                return self._send(200, {"ok": True, "count": len(deliveries)})
            if path.startswith("/_admin/scenario/"):
                name = path.rsplit("/", 1)[1]
                deliveries, expected = split_expectations(render(load_scenario(name)))
                with _lock:
                    _state["deliveries"] = deliveries
                    _state["scenario"] = name
                return self._send(200, {"ok": True, "scenario": name, "count": len(deliveries),
                                        "expected": expected})
            if path == "/_admin/fail":
                # {"status": 429} makes every API call fail; {"status": null} clears it
                with _lock:
                    _state["fail"] = (body or {}).get("status")
                return self._send(200, {"ok": True, "fail": _state["fail"]})
            if path == "/_admin/requests/clear":
                with _lock:
                    _state["requests"].clear()
                return self._send(200, {"ok": True})
        except FileNotFoundError as err:
            return self._send(404, {"error": f"no scenario {err}"})
        except (KeyError, TypeError, ValueError) as err:
            return self._send(400, {"error": str(err)})
        return self._send(404, {"error": "unknown admin path"})


def main() -> None:
    initial = os.environ.get("FAKE_PARCEL_SCENARIO", "default")
    try:
        _state["deliveries"] = render(load_scenario(initial))
        _state["scenario"] = initial
    except FileNotFoundError:
        pass
    port = int(os.environ.get("PORT", "8090"))
    print(f"Fake Parcel API on :{port}, scenario={_state['scenario']}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
