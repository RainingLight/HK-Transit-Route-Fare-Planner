"""Unified Chinese/English geocoding index for origin/destination selection.

Sources (all coordinates pre-resolved):
  * MTR stations   data/mtr/stations.csv   (name_en + name_zh)
  * Attractions    data/attractions.csv     (name_en + name_zh)
  * GTFS bus stops opt-hk/hk_gtfs.zip stops.txt (name_en only)

The index is built once and cached; `search()` does case-insensitive
prefix/substring matching over both English and Chinese names.
"""
import csv
import io
import os
import re
import zipfile
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GTFS_ZIP = os.path.join(ROOT, "opt-hk", "hk_gtfs.zip")
MTR_STATIONS_CSV = os.path.join(ROOT, "data", "mtr", "stations.csv")
ATTRACTIONS_CSV = os.path.join(ROOT, "data", "attractions.csv")

_AGENCY_TAG = re.compile(r"\[[^\]]*\]\s*")

# Simplified -> Traditional mapping for HK place names.  Not exhaustive, but
# covers the characters that actually differ in the MTR/attraction/stop corpus,
# so mainland-style pinyin-free Simplified input still matches Traditional data.
_S2T = str.maketrans({
    "环": "環", "铜": "銅", "锣": "鑼", "湾": "灣", "门": "門", "龙": "龍",
    "车": "車", "东": "東", "凤": "鳳", "岛": "島", "庙": "廟", "会": "會",
    "观": "觀", "场": "場", "广": "廣", "园": "園", "铁": "鐵", "电": "電",
    "马": "馬", "鱼": "魚", "渔": "漁", "长": "長", "头": "頭", "乐": "樂",
    "滩": "灘", "钟": "鐘", "银": "銀", "线": "線", "运": "運", "动": "動",
    "学": "學", "馆": "館", "艺": "藝", "术": "術", "医": "醫", "桥": "橋",
    "楼": "樓", "阁": "閣", "屿": "嶼", "镇": "鎮", "边": "邊", "远": "遠",
    "后": "後", "发": "發", "达": "達", "路": "路", "州": "州",
})

# Extra aliases for attractions whose common name differs from the OSM name.
# Keyed by osm_id; each alias is an (english, chinese) pair added to the index.
ATTRACTION_ALIASES = {
    "26412045": [("Victoria Peak", "太平山")],  # The Peak / 山頂
}


def _to_traditional(s):
    """Best-effort Simplified -> Traditional conversion; identity if already TC."""
    return s.translate(_S2T)


def clean_stop_name(raw):
    """'[CTB] HIU TSUI ST /<BR>...[KMB] HIU TSUI ST' -> 'HIU TSUI ST'."""
    if not raw:
        return ""
    # take the first variant, strip agency tags and <BR> markers
    first = raw.split("|")[0]
    first = _AGENCY_TAG.sub("", first)
    first = first.replace("<BR>", " ").replace("<br>", " ")
    return re.sub(r"\s+", " ", first).strip()


@lru_cache(maxsize=1)
def build_index():
    """Return a list of dicts: {key, name_en, name_zh, lat, lon, type, id}."""
    entries = []

    def add(key, name_en, name_zh, lat, lon, typ, rid):
        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            return
        entries.append({
            "key": (name_en + " " + name_zh).lower(),
            "name_en": name_en,
            "name_zh": name_zh,
            "lat": lat,
            "lon": lon,
            "type": typ,
            "id": rid,
        })

    # MTR stations
    if os.path.exists(MTR_STATIONS_CSV):
        with open(MTR_STATIONS_CSV, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                add("mtr", r["name_en"], r["name_zh"], r["lat"], r["lon"], "mtr", r["code"])

    # Attractions
    if os.path.exists(ATTRACTIONS_CSV):
        with open(ATTRACTIONS_CSV, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                add("attraction", r["name_en"], r["name_zh"], r["lat"], r["lon"], "attraction", r["osm_id"])
                for alias_en, alias_zh in ATTRACTION_ALIASES.get(r["osm_id"], ()):
                    add("attraction", alias_en, alias_zh, r["lat"], r["lon"], "attraction", r["osm_id"])

    # GTFS stops (bus/tram/ferry)
    if os.path.exists(GTFS_ZIP):
        with zipfile.ZipFile(GTFS_ZIP) as z:
            with z.open("stops.txt") as f:
                text = io.TextIOWrapper(f, encoding="utf-8-sig")
                for r in csv.DictReader(text):
                    if (r.get("location_type") or "0") != "0":
                        continue  # skip parent stations (already covered by MTR)
                    name = clean_stop_name(r.get("stop_name", ""))
                    if name:
                        add("stop", name, "", r["stop_lat"], r["stop_lon"], "stop", r["stop_id"])

    # de-duplicate by (type, id, name) keeping first occurrence; including the
    # name keeps alias entries (same osm_id, different name) from being dropped.
    seen, out = set(), []
    for e in entries:
        k = (e["type"], e["id"], e["key"])
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


def search(query, limit=10):
    """Return up to `limit` matching entries, prefix matches ranked first.

    The query is matched as-is and, when it contains Simplified Chinese, also
    after a best-effort Traditional conversion, so `中环` finds `中環`.
    """
    q = (query or "").strip().lower()
    if not q:
        return []
    queries = [q]
    q_trad = _to_traditional(q)
    if q_trad != q:
        queries.append(q_trad)
    prefix, substring = [], []
    for qq in queries:
        for e in build_index():
            k = e["key"]
            if k.startswith(qq):
                prefix.append(e)
            elif qq in k:
                substring.append(e)
    # de-duplicate while keeping first occurrence (key includes name, so aliases stay)
    seen = set()
    prefix = [e for e in prefix if not (e["type"], e["id"], e["key"]) in seen and not seen.add((e["type"], e["id"], e["key"]))]
    substring = [e for e in substring if not (e["type"], e["id"], e["key"]) in seen and not seen.add((e["type"], e["id"], e["key"]))]
    prefix.sort(key=lambda e: (len(e["name_en"] or e["name_zh"]), e["key"]))
    substring.sort(key=lambda e: (len(e["name_en"] or e["name_zh"]), e["key"]))
    result = prefix + substring
    return result[:limit]
