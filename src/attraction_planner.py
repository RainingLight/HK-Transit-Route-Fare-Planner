"""Plan a multi-attraction trip using the supplied travel-time matrix."""

import csv
import json
import math
from functools import lru_cache
from pathlib import Path
from time import monotonic

import pandas as pd

import otp_query


DATA_DIR = Path(__file__).resolve().parent
UNREACHABLE_MINUTES = 999
DETAIL_QUERY_BUDGET = 6.0
DETAIL_QUERY_TIMEOUT = 5.0


@lru_cache(maxsize=1)
def load_matrix():
    try:
        return pd.read_csv(DATA_DIR / "travel_matrix.csv", index_col=0)
    except FileNotFoundError:
        return None


def travel_minutes(matrix, origin, destination):
    try:
        minutes = float(matrix.loc[origin, destination])
    except (KeyError, TypeError, ValueError):
        return None
    if math.isfinite(minutes) and 0 <= minutes < UNREACHABLE_MINUTES:
        return minutes
    return None


def optimal_order(matrix, start, waypoints, end):
    """Exact shortest visiting order for the chosen waypoints (start → all → end).

    Solved with the Held-Karp DP: O(2^n · n²) instead of O(n!) brute force.
    Returns the ordered list of waypoints, or None when no complete order exists.
    """
    pts = list(dict.fromkeys(w for w in (waypoints or []) if w not in (start, end)))
    if not pts:
        return [] if travel_minutes(matrix, start, end) is not None else None
    n = len(pts)
    inf = float("inf")
    leg = [[travel_minutes(matrix, a, b) for b in pts] for a in pts]
    from_start = [travel_minutes(matrix, start, w) for w in pts]
    to_end = [travel_minutes(matrix, w, end) for w in pts]

    size = 1 << n
    dp = [[inf] * n for _ in range(size)]
    prev = [[-1] * n for _ in range(size)]
    for j in range(n):
        if from_start[j] is not None:
            dp[1 << j][j] = from_start[j]
    for mask in range(size):
        for j in range(n):
            base = dp[mask][j]
            if base == inf:
                continue
            for k in range(n):
                if mask & (1 << k) or leg[j][k] is None:
                    continue
                cand = base + leg[j][k]
                nm = mask | (1 << k)
                if cand < dp[nm][k]:
                    dp[nm][k] = cand
                    prev[nm][k] = j

    full = size - 1
    best, best_j = inf, -1
    for j in range(n):
        if dp[full][j] != inf and to_end[j] is not None:
            cand = dp[full][j] + to_end[j]
            if cand < best:
                best, best_j = cand, j
    if best_j < 0:
        return None

    order = []
    mask, j = full, best_j
    while j != -1:
        order.append(pts[j])
        nxt = prev[mask][j]
        mask ^= 1 << j
        j = nxt
    order.reverse()
    return order


def fixed_plan_route(pois, start, waypoints, end, budget, per_visit):
    """Visit every user-selected waypoint in the optimal order, then check the budget.

    Returns {stops, time, legs, fits, over, budget, unreachable, score}.
    """
    matrix = load_matrix()
    if matrix is None:
        return None
    by_name = {poi["name_en"]: poi for poi in pois if poi.get("name_en")}
    if start not in by_name or end not in by_name:
        return None

    order = optimal_order(matrix, start, waypoints, end)
    if order is None:
        return None
    stops = [start] + order + [end]
    legs = []
    for a, b in zip(stops, stops[1:]):
        t = travel_minutes(matrix, a, b)
        if t is None:
            return None
        legs.append((a, b, t))
    total = sum(t for _, _, t in legs) + len(stops) * per_visit
    score = sum(int(by_name[name].get("priority") or 0) for name in stops)
    return {"stops": stops, "time": total, "legs": legs,
            "fits": total <= budget, "over": max(0.0, total - budget),
            "budget": budget, "unreachable": False, "score": score}


@lru_cache(maxsize=1)
def load_leg_details():
    try:
        with (DATA_DIR / "leg_details.json").open(encoding="utf-8") as source:
            details = json.load(source)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return details if isinstance(details, dict) else {}


@lru_cache(maxsize=1)
def load_leg_modes():
    try:
        with (DATA_DIR / "leg_modes.csv").open(encoding="utf-8", newline="") as source:
            return {(row["from"], row["to"]): row["modes"] or "" for row in csv.DictReader(source)}
    except FileNotFoundError:
        return {}


def fetch_leg_details(origin, destination, date, time, timeout):
    try:
        itineraries = otp_query.query_transit_route(
            float(origin["lat"]), float(origin["lon"]),
            float(destination["lat"]), float(destination["lon"]),
            date, time, modes=otp_query.MODE_FASTEST, num_itineraries=1, timeout=timeout,
        )
    except (otp_query.OTPTimeout, otp_query.OTPUnreachable, KeyError, TypeError, ValueError):
        return None
    return itineraries[0] if itineraries else None


def enrich_plan(plan, pois, date, time):
    """Attach cached transport details, with a bounded OTP fallback."""
    by_name = {poi["name_en"]: poi for poi in pois if poi.get("name_en")}
    details = load_leg_details()
    modes = load_leg_modes()
    deadline = monotonic() + DETAIL_QUERY_BUDGET
    enriched_legs = []
    for origin, destination, minutes in plan["legs"]:
        itinerary = details.get(f"{origin}||{destination}")
        remaining = deadline - monotonic()
        if itinerary is None and remaining > 0:
            itinerary = fetch_leg_details(
                by_name[origin], by_name[destination], date, time, min(remaining, DETAIL_QUERY_TIMEOUT),
            )
        enriched_legs.append({
            "from": origin,
            "to": destination,
            "matrix_min": minutes,
            "itin": itinerary,
            "modes": modes.get((origin, destination), ""),
        })
    return {**plan, "legs": enriched_legs}


def plan_route(pois, start, waypoints, end, budget, per_visit, date, time):
    plan = fixed_plan_route(pois, start, waypoints, end, budget, per_visit)
    if plan is None:
        return None, None
    return plan, enrich_plan(plan, pois, date, time)
