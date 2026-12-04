"""Core OTP routing query module.

Wraps the OpenTripPlanner GraphQL endpoint with:
  * extended itinerary fields (stop ids, agency, intermediate stops),
  * transport-mode selection (transit / walk / bicycle),
  * a short TTL cache so repeated identical queries return instantly,
  * a backward-compatible `get_travel_time_minutes(...)` helper.

Uses only the standard library (urllib), so it runs with any Python.
"""
import json
import time
import urllib.error
import urllib.request

OTP_ENDPOINT = "http://localhost:8080/otp/gtfs/v1"


class OTPUnreachable(Exception):
    """Raised when the OTP engine cannot be reached (not started / wrong port)."""


class OTPTimeout(Exception):
    """Raised when the OTP engine is reachable but a query took too long."""


PLAN_QUERY = """
query PlanTrip($fromLat: Float!, $fromLon: Float!, $toLat: Float!, $toLon: Float!,
               $date: String!, $time: String!, $modes: [TransportMode!],
               $numItineraries: Int!, $walkReluctance: Float, $searchWindow: Long) {
  plan(from: { lat: $fromLat, lon: $fromLon }, to: { lat: $toLat, lon: $toLon },
       date: $date, time: $time, transportModes: $modes,
       numItineraries: $numItineraries, walkReluctance: $walkReluctance,
       searchWindow: $searchWindow) {
    itineraries {
      duration
      startTime
      endTime
      legs {
        mode
        startTime
        endTime
        duration
        from { name lat lon stop { gtfsId code } }
        to { name lat lon stop { gtfsId code } }
        route { gtfsId shortName longName }
        agency { gtfsId name }
        intermediateStops { name lat lon }
        legGeometry { points }
      }
    }
  }
}
"""

# Default modes: walk + transit (covers bus, MTR, ferry, tram)
MODE_TRANSIT = [{"mode": "WALK"}, {"mode": "TRANSIT"}]
MODE_WALK = [{"mode": "WALK"}]
MODE_BICYCLE = [{"mode": "BICYCLE"}]
# MTR heavy rail + walking (SUBWAY covers the MTR metro feed; RAIL added for safety)
MODE_MTR_WALK = [{"mode": "WALK"}, {"mode": "SUBWAY"}, {"mode": "RAIL"}]
# Bus + walking only (no MTR); BUS covers KMB/CTB/LWB/NLB/GMB
MODE_BUS_WALK = [{"mode": "WALK"}, {"mode": "BUS"}]
# Fastest: combine all transit modes (bus + MTR + ferry) with walking
MODE_FASTEST = [{"mode": "WALK"}, {"mode": "TRANSIT"}]

_cache = {}          # key -> (expiry, value)
_CACHE_TTL = 60      # seconds


def _post(query, variables, timeout=120):
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        OTP_ENDPOINT, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def check_otp(timeout=3):
    """Return (ok: bool, detail: str) describing OTP engine availability.

    A successful connection (even an HTTP error status) means the engine is up;
    a URLError (e.g. connection refused) means it is not running.
    """
    try:
        urllib.request.urlopen(urllib.request.Request(OTP_ENDPOINT), timeout=timeout)
        return True, ""
    except urllib.error.HTTPError:
        return True, ""  # engine responded, so it is up
    except urllib.error.URLError as e:
        return False, str(getattr(e, "reason", e) or e)
    except Exception as e:  # noqa: BLE001
        return False, str(e)


def _strip_feed_id(gtfs_id):
    """'1:101119' -> '101119'."""
    if gtfs_id and ":" in gtfs_id:
        return gtfs_id.split(":", 1)[1]
    return gtfs_id


def query_transit_route(from_lat, from_lon, to_lat, to_lon, date, time_str,
                        modes=None, num_itineraries=5, walk_reluctance=2.0,
                        search_window=1800, timeout=120):
    """Query OTP for itineraries between two points.

    Returns the raw list of itineraries, or None when OTP is reachable but has
    no plan (empty result / GraphQL error).  Raises `OTPTimeout` when the query
    times out and `OTPUnreachable` when the engine cannot be connected to.

    Note: `walk_reluctance` was lowered from 10.0 to 2.0 because high values
    made cross-harbour queries pathologically slow (120s+ timeouts); a bounded
    30-minute `search_window` keeps routing responsive.
    """
    modes = modes or MODE_TRANSIT
    key = (
        round(from_lat, 4), round(from_lon, 4),
        round(to_lat, 4), round(to_lon, 4),
        date, time_str, json.dumps(modes, sort_keys=True),
        num_itineraries,
    )
    now = time.time()
    hit = _cache.get(key)
    if hit and hit[0] > now:
        return hit[1]

    variables = {
        "fromLat": from_lat, "fromLon": from_lon,
        "toLat": to_lat, "toLon": to_lon,
        "date": date, "time": time_str,
        "modes": modes, "numItineraries": num_itineraries,
        "walkReluctance": walk_reluctance,
        "searchWindow": search_window,
    }
    try:
        data = _post(PLAN_QUERY, variables, timeout=timeout)
    except urllib.error.HTTPError:
        # OTP responded with an error status; the engine is up, treat as no route.
        _cache[key] = (now + _CACHE_TTL, None)
        return None
    except TimeoutError as e:
        raise OTPTimeout(str(e) or "timed out") from e
    except urllib.error.URLError as e:
        raise OTPUnreachable(str(getattr(e, "reason", e) or e)) from e
    except Exception as e:  # noqa: BLE001
        raise OTPUnreachable(str(e)) from e

    result = None
    if "errors" not in data:
        result = data.get("data", {}).get("plan", {}).get("itineraries")

    _cache[key] = (now + _CACHE_TTL, result)
    return result


def get_travel_time_minutes(from_lat, from_lon, to_lat, to_lon, date, time_str):
    """Backward-compatible helper: duration of the first itinerary in minutes."""
    try:
        itineraries = query_transit_route(from_lat, from_lon, to_lat, to_lon, date, time_str)
    except (OTPUnreachable, OTPTimeout):
        return None
    if not itineraries:
        return None
    return round(itineraries[0]["duration"] / 60.0, 1)


# Re-export for the app to parse legs without re-implementing feed-id stripping
strip_feed_id = _strip_feed_id


if __name__ == "__main__":
    print("Testing route query (Tsim Sha Tsui -> Central)...")
    minutes = get_travel_time_minutes(22.29282, 114.17152, 22.28227, 114.15821,
                                      "2026-11-13", "09:00:00")
    print(f"Fastest duration: {minutes} minutes")
