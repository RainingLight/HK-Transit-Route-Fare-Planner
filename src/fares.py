"""Accurate fare resolution for HK transit.

Two fare sources:
  1. Bus / tram / ferry — GTFS fare tables (opt-hk/hk_gtfs.zip).  The feed uses
     per-route stop-pair fares: fare_rules maps (route_id, origin_id,
     destination_id) -> fare_id, where origin_id/destination_id are GTFS
     *stop_id* values (verified: they match stops.txt stop_id).  Lookups are O(1).
  2. MTR heavy rail — station-pair octopus fares (data/mtr/fares.csv), keyed by
     MTR station id; MTR station codes map code -> station id.

All heavy data is loaded once and cached.
"""
import csv
import io
import os
import zipfile
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GTFS_ZIP = os.path.join(ROOT, "opt-hk", "hk_gtfs.zip")
MTR_DIR = os.path.join(ROOT, "data", "mtr")
FARES_CSV = os.path.join(MTR_DIR, "fares.csv")
STATIONS_CSV = os.path.join(MTR_DIR, "stations.csv")


def _read_gtfs(filename):
    with zipfile.ZipFile(GTFS_ZIP) as z:
        with z.open(filename) as f:
            text = io.TextIOWrapper(f, encoding="utf-8-sig")
            return list(csv.DictReader(text))


@lru_cache(maxsize=1)
def load_bus_fare_table():
    """Return dict[(route_id, from_stop_id, to_stop_id)] -> price (HKD)."""
    price = {}
    for r in _read_gtfs("fare_attributes.txt"):
        try:
            price[r["fare_id"]] = float(r["price"])
        except (KeyError, ValueError):
            continue

    table = {}
    for r in _read_gtfs("fare_rules.txt"):
        fid = r.get("fare_id")
        if fid in price:
            table[(r["route_id"], r["origin_id"], r["destination_id"])] = price[fid]
    return table


def bus_fare(route_id, from_stop_id, to_stop_id):
    """Exact bus/tram/ferry fare for a route between two GTFS stop ids.

    Returns float HKD, or None if no exact fare rule exists.
    """
    if not route_id or not from_stop_id or not to_stop_id:
        return None
    table = load_bus_fare_table()
    v = table.get((route_id, from_stop_id, to_stop_id))
    if v is None:
        v = table.get((route_id, to_stop_id, from_stop_id))
    return v


@lru_cache(maxsize=1)
def load_route_short_names():
    """route_id -> route_short_name (for backward-compatible get_fare_by_route)."""
    out = {}
    for r in _read_gtfs("routes.txt"):
        out[r["route_id"]] = (r.get("route_short_name") or "").strip()
    return out


@lru_cache(maxsize=1)
def _route_modal_fares():
    """route_short_name -> modal (most common) fare price for that route number."""
    short_names = load_route_short_names()
    price = {}
    for r in _read_gtfs("fare_attributes.txt"):
        try:
            price[r["fare_id"]] = float(r["price"])
        except (KeyError, ValueError):
            continue
    from collections import Counter, defaultdict
    acc = defaultdict(list)
    for r in _read_gtfs("fare_rules.txt"):
        fid = r.get("fare_id")
        if fid not in price:
            continue
        sn = short_names.get(r["route_id"])
        if sn:
            acc[sn].append(price[fid])
    out = {}
    for sn, prices in acc.items():
        prices = [p for p in prices if p > 0]
        if prices:
            out[sn] = Counter(prices).most_common(1)[0][0]
    return out


def get_fare_by_route(route_short_name):
    """Backward-compatible representative fare for a route short name.

    Returns the modal (most common) fare for that route number, or None.
    Prefer the exact `bus_fare()` / `mtr_fare()` in new code.
    """
    clean = str(route_short_name).split()[0] if route_short_name else ""
    return _route_modal_fares().get(clean)


# ---- MTR ----

@lru_cache(maxsize=1)
def load_mtr_fares():
    """dict[(src_station_id, dest_station_id)] -> octopus adult fare (HKD)."""
    out = {}
    with open(FARES_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                out[(r["src_id"], r["dest_id"])] = float(r["oct_adult_fare"])
            except (KeyError, ValueError):
                continue
    return out


@lru_cache(maxsize=1)
def load_mtr_stations():
    """Return (by_code, by_name) dicts for MTR stations.

    by_code: station code (e.g. 'CEN') -> {'station_id','code','name_en','name_zh',...}
    by_name: lowercase english name -> same record
    """
    by_code, by_name = {}, {}
    with open(STATIONS_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_code[r["code"]] = r
            by_name[(r["name_en"] or "").strip().lower()] = r
    return by_code, by_name


def mtr_fare(from_code, to_code):
    """MTR octopus fare between two station codes (e.g. 'CEN' -> 'ADM')."""
    fares = load_mtr_fares()
    by_code, by_name = load_mtr_stations()
    a = by_code.get(from_code)
    b = by_code.get(to_code)
    if not a or not b:
        return None
    v = fares.get((a["station_id"], b["station_id"]))
    if v is None:
        v = fares.get((b["station_id"], a["station_id"]))
    return v


def mtr_station_by_name(name):
    """Look up an MTR station record by (case-insensitive) english name."""
    _, by_name = load_mtr_stations()
    return by_name.get((name or "").strip().lower())


# ---- OTP itinerary leg integration ----

def _strip_feed(gtfs_id):
    """OTP prefixes stop/route ids with the feed id ('1:101119'); strip it."""
    if gtfs_id and ":" in str(gtfs_id):
        return str(gtfs_id).split(":", 1)[1]
    return gtfs_id or ""


def is_mtr_leg(leg):
    """True when an OTP leg is MTR heavy rail (not feeder bus).

    MTR rail stops carry a 3-letter station code (`stop.code`, e.g. 'CEN');
    bus/tram/ferry stops in hk_gtfs have no code.  Agency name is a fallback
    for feeds where the code field is not populated.
    """
    from_code = ((leg.get("from") or {}).get("stop") or {}).get("code")
    to_code = ((leg.get("to") or {}).get("stop") or {}).get("code")
    if from_code and to_code:
        return True
    agency = (leg.get("agency") or {}).get("name") or ""
    a = agency.upper()
    return ("MTR" in a or "RAIL" in a) and "BUS" not in a


def itinerary_fare(legs):
    """Compute the total HKD fare and a per-segment breakdown for OTP legs.

    Walk/bicycle legs are free and skipped.  Consecutive MTR legs are treated
    as a single journey (MTR fares are per entry-exit pair, not per line), so
    an in-station transfer is not double-counted.
    """
    total = 0.0
    breakdown = []
    legs = legs or []
    i, n = 0, len(legs)
    while i < n:
        leg = legs[i]
        mode = (leg.get("mode") or "").upper()
        if mode in ("WALK", "BICYCLE"):
            i += 1
            continue
        if is_mtr_leg(leg):
            from_code = ((leg.get("from") or {}).get("stop") or {}).get("code") or ""
            # group consecutive MTR legs
            j = i
            while j < n and is_mtr_leg(legs[j]):
                j += 1
            to_code = ((legs[j - 1].get("to") or {}).get("stop") or {}).get("code") or ""
            fare = mtr_fare(from_code, to_code)
            label = "MTR" if not from_code else f"MTR {from_code}->{to_code}"
            breakdown.append({"kind": "mtr", "label": label, "fare": fare,
                              "from": from_code, "to": to_code,
                              "legs": j - i})
            total += fare or 0.0
            i = j
            continue
        # bus / tram / ferry / peak tram
        route_id = _strip_feed((leg.get("route") or {}).get("gtfsId"))
        route_name = (leg.get("route") or {}).get("shortName") or (leg.get("route") or {}).get("longName") or route_id
        from_id = _strip_feed(((leg.get("from") or {}).get("stop") or {}).get("gtfsId"))
        to_id = _strip_feed(((leg.get("to") or {}).get("stop") or {}).get("gtfsId"))
        fare = bus_fare(route_id, from_id, to_id)
        breakdown.append({"kind": "transit", "label": f"{route_name}", "fare": fare,
                          "from": from_id, "to": to_id, "legs": 1})
        total += fare or 0.0
        i += 1
    return total, breakdown
