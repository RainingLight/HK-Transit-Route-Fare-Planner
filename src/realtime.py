"""Real-time transit arrival info (MTR + KMB/LWB bus), with short-TTL caching
and graceful fallback to None when the network/API is unavailable.

Endpoints (public, keyless):
  * MTR heavy rail: https://rt.data.gov.hk/v1/transport/mtr/getSchedule.php
  * KMB/LWB bus ETA: https://data.etabus.gov.hk/v1/transport/kmb/stop-eta/{stop_id}

Both are optional annotations: the app falls back to scheduled times when a
call returns None or an empty list.
"""
import datetime
import json
import ssl
import time
import urllib.parse
import urllib.request

UA = {"User-Agent": "OTP-optimizer/1.0 (Hong Kong transit course project)"}
TTL = 30  # seconds

# data.etabus.gov.hk presents a self-signed/intercepted chain in some
# environments; the ETA payload is public and read-only, so we skip strict
# verification for that host only.
_UNVERIFIED_CTX = ssl._create_unverified_context()

_cache = {}  # key -> (expiry_epoch, value)


def _cached(key, fn):
    now = time.time()
    hit = _cache.get(key)
    if hit and hit[0] > now:
        return hit[1]
    val = fn()
    _cache[key] = (now + TTL, val)
    return val


def _get_json(url, verify=True):
    req = urllib.request.Request(url, headers=UA)
    ctx = None if verify else _UNVERIFIED_CTX
    with urllib.request.urlopen(req, timeout=12, context=ctx) as r:
        return json.loads(r.read().decode("utf-8"))


def _minutes_until(iso_or_hhmm):
    """Return minutes until a timestamp; accept ISO8601 or 'YYYY-MM-DD HH:MM:SS'."""
    if not iso_or_hhmm:
        return None
    s = str(iso_or_hhmm).strip()
    try:
        if "T" in s:
            dt = datetime.datetime.fromisoformat(s)
        else:
            dt = datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        dt = dt.replace(tzinfo=None)
        now = datetime.datetime.now()
        return max(0, int(round((dt - now).total_seconds() / 60.0)))
    except Exception:  # noqa: BLE001
        return None


def mtr_arrivals(line, station_code):
    """Next trains at an MTR station.

    Returns list of dicts: {seq, dest, plat, ttnt_minutes, time}, or None.
    `line` and `station_code` are MTR codes (e.g. 'TWL', 'CEN').
    """
    if not line or not station_code:
        return None

    def fetch():
        url = ("https://rt.data.gov.hk/v1/transport/mtr/getSchedule.php?"
               + urllib.parse.urlencode({"line": line, "sta": station_code, "lang": "tc"}))
        j = _get_json(url)
        node = (j.get("data") or {}).get(f"{line}-{station_code}")
        if not node:
            return None
        out = []
        for direction in ("UP", "DOWN"):
            for t in node.get(direction, []) or []:
                if t.get("valid") != "Y":
                    continue
                out.append({
                    "seq": t.get("seq"),
                    "dest": t.get("dest"),
                    "plat": t.get("plat"),
                    "ttnt_minutes": _minutes_until(t.get("time")) if t.get("ttnt") is None else int(float(t.get("ttnt") or 0)),
                    "time": t.get("time"),
                })
        out.sort(key=lambda x: (x["ttnt_minutes"] if x["ttnt_minutes"] is not None else 999))
        return out or None

    try:
        return _cached(f"mtr:{line}:{station_code}", fetch)
    except Exception:  # noqa: BLE001
        return None


def bus_eta(stop_id):
    """Next buses (KMB/LWB) at a GTFS stop id.

    Returns list of dicts: {route, dir, dest, eta_minutes, eta}, or None.
    `stop_id` is the GTFS stop id (matches KMB ETA stop ids for KMB stops).
    """
    if not stop_id:
        return None

    def fetch():
        url = f"https://data.etabus.gov.hk/v1/transport/kmb/stop-eta/{stop_id}"
        j = _get_json(url, verify=False)
        out = []
        for t in (j.get("data") or []):
            eta = t.get("eta")
            out.append({
                "route": t.get("route"),
                "dir": t.get("dir"),
                "dest": t.get("dest_tc") or t.get("dest_en") or "",
                "eta_minutes": _minutes_until(eta),
                "eta": eta,
            })
        out.sort(key=lambda x: (x["eta_minutes"] if x["eta_minutes"] is not None else 999))
        return out or None

    try:
        return _cached(f"bus:{stop_id}", fetch)
    except Exception:  # noqa: BLE001
        return None
