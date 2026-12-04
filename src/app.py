"""Interactive Hong Kong transit route & fare planner.

Streamlit app that ties together the modular pieces:
  * src/otp_query.py  — OTP GraphQL routing (cached, transit/walk/bicycle)
  * src/fares.py      — exact bus/MTR fare resolution
  * src/attraction_planner.py — travel-budget planner for multiple attractions
  * src/geocoding.py  — local place search

Layout: left column = inputs, right column = read-only map + results.
UI is i18n-aware (EN / Simplified / Traditional Chinese).
"""
import json
import os
import sys
from base64 import b64encode
from collections import Counter
from datetime import datetime
from html import escape
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import otp_query
import fares as fares_mod
import geocoding
import names
from attraction_planner import plan_route

st.set_page_config(page_title="HK Transit Route & Fare Planner", layout="wide")

# ---- session state ----
DEFAULTS = dict(
    start_lat=None, start_lon=None, start_name=None,
    end_lat=None, end_lon=None, end_name=None,
)
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("lang", "EN")
st.session_state.setdefault("date_w", datetime.now().date())
st.session_state.setdefault("time_w", datetime.now().time())

PLACE_TAG = {"mtr": "🚇", "attraction": "🏛️", "stop": "🚌"}
OTP_START_CMD = "java -Xmx4G -jar otp-shaded-2.8.1.jar --build --serve --bindAddress 127.0.0.1 ."

MODE_OPTIONS = {
    "fastest": otp_query.MODE_FASTEST,
    "bus_walk": otp_query.MODE_BUS_WALK,
    "mtr_walk": otp_query.MODE_MTR_WALK,
    "bicycle": otp_query.MODE_BICYCLE,
    "planner": None,
}

# ---- i18n ----
LANGS = {"EN": "en", "简": "zh_Hans", "繁": "zh_Hant"}
I18N = {
    "title": {
        "en": "🚌 HK Transit Route & Fare Planner",
        "zh_Hans": "🚌 香港公共交通路线与票价查询",
        "zh_Hant": "🚌 香港公共交通路線與票價查詢",
    },
    "caption": {
        "en": "Enter start & end, pick a mode, then query.",
        "zh_Hans": "输入起终点、选择出行方式后查询。",
        "zh_Hant": "輸入起終點、選擇出行方式後查詢。",
    },
    "language": {"en": "Language", "zh_Hans": "语言", "zh_Hant": "語言"},
    "departure": {"en": "🕒 Departure", "zh_Hans": "🕒 出发时间", "zh_Hant": "🕒 出發時間"},
    "date": {"en": "Date", "zh_Hans": "日期", "zh_Hant": "日期"},
    "time": {"en": "Time", "zh_Hans": "时间", "zh_Hant": "時間"},
    "now": {"en": "🕐 Now", "zh_Hans": "🕐 现在", "zh_Hant": "🕐 現在"},
    "mode": {"en": "🚶 Travel Mode", "zh_Hans": "🚶 出行方式", "zh_Hant": "🚶 出行方式"},
    "mode_fastest": {"en": "Fastest (All modes)", "zh_Hans": "最快（全方式）", "zh_Hant": "最快（全方式）"},
    "mode_bus_walk": {"en": "Bus + Walk", "zh_Hans": "巴士 + 步行", "zh_Hant": "巴士 + 步行"},
    "mode_mtr_walk": {"en": "MTR + Walk", "zh_Hans": "港铁 + 步行", "zh_Hant": "港鐵 + 步行"},
    "mode_bicycle": {"en": "Bicycle", "zh_Hans": "自行车", "zh_Hant": "單車"},
    "mode_planner": {"en": "Route Planner", "zh_Hans": "多景点规划", "zh_Hant": "多景點規劃"},
    "plan_section": {"en": "🗺️ Attractions and time budget", "zh_Hans": "🗺️ 景点与时间预算", "zh_Hant": "🗺️ 景點與時間預算"},
    "plan_start": {"en": "Start attraction", "zh_Hans": "起点景点", "zh_Hant": "起點景點"},
    "plan_waypoints": {"en": "Waypoints (optional)", "zh_Hans": "途径点（可选）", "zh_Hant": "途經點（可選）"},
    "plan_end": {"en": "End attraction", "zh_Hans": "终点景点", "zh_Hant": "終點景點"},
    "plan_budget": {"en": "Time budget (min)", "zh_Hans": "时间预算（分钟）", "zh_Hant": "時間預算（分鐘）"},
    "plan_fits": {"en": "✅ Within budget", "zh_Hans": "✅ 预算内可逛完", "zh_Hant": "✅ 預算內可逛完"},
    "plan_over": {"en": "⚠️ Over budget", "zh_Hans": "⚠️ 超出预算", "zh_Hant": "⚠️ 超出預算"},
    "plan_over_by": {"en": "over by {n} min", "zh_Hans": "超出 {n} 分钟", "zh_Hant": "超出 {n} 分鐘"},
    "plan_visit": {"en": "Minutes per visit", "zh_Hans": "每个景点停留（分钟）", "zh_Hant": "每個景點停留（分鐘）"},
    "plan_query": {"en": "🔍 Plan Attraction Route", "zh_Hans": "🔍 规划景点路线", "zh_Hant": "🔍 規劃景點路線"},
    "plan_result": {"en": "Planned Route", "zh_Hans": "规划路线", "zh_Hant": "規劃路線"},
    "plan_total": {"en": "Estimated total", "zh_Hans": "预计总用时", "zh_Hant": "預計總用時"},
    "plan_score": {"en": "Priority score", "zh_Hans": "优先级得分", "zh_Hant": "優先級得分"},
    "plan_segment": {"en": "Segment {n}", "zh_Hans": "第 {n} 段", "zh_Hant": "第 {n} 段"},
    "plan_estimate": {
        "en": "Total includes time at each attraction and travel from the saved time matrix.",
        "zh_Hans": "总用时包含每个景点的停留时间，以及根据预先计算的矩阵估算的交通时间。",
        "zh_Hant": "總用時包含每個景點的停留時間，以及根據預先計算的矩陣估算的交通時間。",
    },
    "plan_no_route": {
        "en": "No route fits this time budget. Try allowing more time or choosing closer attractions.",
        "zh_Hans": "没有符合时间预算的路线。可以增加预算或选择更近的景点。",
        "zh_Hant": "沒有符合時間預算的路線。可以增加預算或選擇更近的景點。",
    },
    "plan_unavailable": {
        "en": "This attraction is available in point-to-point routes.",
        "zh_Hans": "此景点可用于点到点路线查询。",
        "zh_Hant": "此景點可用於點到點路線查詢。",
    },
    "plan_details_unavailable": {
        "en": "Only the estimated travel time is available for these directions.",
        "zh_Hans": "本段仅提供预计交通时间。",
        "zh_Hant": "本段僅提供預計交通時間。",
    },
    "start_end": {"en": "📍 Start & End", "zh_Hans": "📍 起终点", "zh_Hant": "📍 起終點"},
    "start": {"en": "Start", "zh_Hans": "起点", "zh_Hant": "起點"},
    "end": {"en": "End", "zh_Hans": "终点", "zh_Hant": "終點"},
    "search_ph": {
        "en": "e.g. Central / 中環 / Victoria Peak",
        "zh_Hans": "例如 Central / 中環 / Victoria Peak",
        "zh_Hant": "例如 Central / 中環 / Victoria Peak",
    },
    "search_result": {"en": "Matches", "zh_Hans": "搜索结果", "zh_Hant": "搜尋結果"},
    "no_match": {
        "en": "No matches. Try a shorter place name.",
        "zh_Hans": "找不到匹配地点，请试试输入较短的地名。",
        "zh_Hant": "找不到相符地點，請試試輸入較短的地名。",
    },
    "not_set": {"en": "Not set", "zh_Hans": "未设置", "zh_Hant": "未設定"},
    "need_start_end": {
        "en": "Please set both the start and end point first.",
        "zh_Hans": "请先输入起点和终点。",
        "zh_Hant": "請先輸入起點和終點。",
    },
    "current": {"en": "Current:", "zh_Hans": "当前：", "zh_Hant": "當前："},
    "options": {"en": "⚙️ Options", "zh_Hans": "⚙️ 选项", "zh_Hant": "⚙️ 選項"},
    "show_pois": {"en": "Show attractions", "zh_Hans": "显示景点", "zh_Hant": "顯示景點"},
    "poi_attraction": {"en": "Attraction", "zh_Hans": "景点", "zh_Hant": "景點"},
    "poi_address": {"en": "Address", "zh_Hans": "地址", "zh_Hant": "地址"},
    "poi_coordinates": {"en": "Coordinates", "zh_Hans": "坐标", "zh_Hant": "座標"},
    "poi_hours": {"en": "Opening hours", "zh_Hans": "开放时间", "zh_Hant": "開放時間"},
    "poi_description": {"en": "Overview", "zh_Hans": "景点介绍", "zh_Hant": "景點介紹"},
    "poi_website": {"en": "Visit website", "zh_Hans": "查看网站", "zh_Hant": "查看網站"},
    "poi_source": {"en": "Visitor information", "zh_Hans": "景点资料", "zh_Hant": "景點資料"},
    "poi_hours_source": {"en": "Check opening hours", "zh_Hans": "查看开放时间", "zh_Hant": "查看開放時間"},
    "poi_set_start": {"en": "Set as start", "zh_Hans": "设为起点", "zh_Hant": "設為起點"},
    "poi_set_end": {"en": "Set as destination", "zh_Hans": "设为终点", "zh_Hant": "設為終點"},
    "poi_close": {"en": "Close attraction details", "zh_Hans": "关闭景点卡片", "zh_Hant": "關閉景點卡片"},
    "poi_photo_credit": {"en": "Photo by", "zh_Hans": "摄影", "zh_Hant": "攝影"},
    "poi_photo_open": {"en": "Enlarge photo", "zh_Hans": "放大照片", "zh_Hant": "放大照片"},
    "poi_photo_close": {"en": "Close photo", "zh_Hans": "关闭照片", "zh_Hant": "關閉照片"},
    "poi_theme_park": {"en": "Theme park", "zh_Hans": "主题乐园", "zh_Hant": "主題樂園"},
    "poi_waterfront": {"en": "Waterfront", "zh_Hans": "海滨", "zh_Hant": "海濱"},
    "poi_historic": {"en": "Historic site", "zh_Hans": "历史景点", "zh_Hant": "歷史景點"},
    "poi_landmark": {"en": "Landmark", "zh_Hans": "地标", "zh_Hant": "地標"},
    "poi_market": {"en": "Market", "zh_Hans": "市集", "zh_Hant": "市集"},
    "poi_entertainment": {"en": "Entertainment", "zh_Hans": "休闲娱乐", "zh_Hant": "休閒娛樂"},
    "query": {"en": "🔍 Find Best Route", "zh_Hans": "🔍 查询最佳路线", "zh_Hant": "🔍 查詢最佳路線"},
    "querying": {
        "en": "Calculating (RAPTOR, usually 5–20s)…",
        "zh_Hans": "正在计算（RAPTOR，通常需 5–20 秒）…",
        "zh_Hant": "正在計算（RAPTOR，通常需 5–20 秒）…",
    },
    "no_route": {
        "en": "No route found. The points may be unreachable by transit at this time; try adjusting start/end, time or mode.",
        "zh_Hans": "未找到可用的路线。可能是起终点之间没有可达的公共交通，或该日期/时段无服务，请尝试调整起终点、时间或出行方式。",
        "zh_Hant": "未找到可用路線。可能是起終點之間沒有可達的公共交通，或該日期/時段無服務，請嘗試調整起終點、時間或出行方式。",
    },
    "otp_down": {
        "en": "⚠️ **OTP engine not running.** Start it in `opt-hk`:\n\n```\n{cmd}\n```\n\nReason: `{detail}`",
        "zh_Hans": "⚠️ **OTP 引擎未启动或无法连接。** 请先在 `opt-hk` 目录启动：\n\n```\n{cmd}\n```\n\n原因：`{detail}`",
        "zh_Hant": "⚠️ **OTP 引擎未啟動或無法連接。** 請先在 `opt-hk` 目錄啟動：\n\n```\n{cmd}\n```\n\n原因：`{detail}`",
    },
    "otp_timeout": {
        "en": "OTP is up but the query timed out. Please retry or adjust the points.",
        "zh_Hans": "OTP 引擎在线但本次查询超时，请重试或调整起终点。",
        "zh_Hant": "OTP 引擎在線但本次查詢超時，請重試或調整起終點。",
    },
    "route_results": {"en": "Routes", "zh_Hans": "路线结果", "zh_Hant": "路線結果"},
    "results_by_fare": {"en": "Lowest fare first", "zh_Hans": "票价从低到高", "zh_Hant": "票價從低到高"},
    "results_fastest": {"en": "Fastest first", "zh_Hans": "最快优先", "zh_Hant": "最快優先"},
    "fastest": {"en": "Fastest", "zh_Hans": "最快", "zh_Hant": "最快"},
    "cheapest": {"en": "Lowest fare", "zh_Hans": "最低票价", "zh_Hant": "最低票價"},
    "plan_n": {"en": "Option {n}", "zh_Hans": "方案 {n}", "zh_Hant": "方案 {n}"},
    "fare_detail": {"en": "Fare breakdown", "zh_Hans": "费用明细", "zh_Hant": "費用明細"},
    "trip": {"en": "Itinerary", "zh_Hans": "行程", "zh_Hant": "行程"},
    "stops_full": {"en": "View all {n} stops", "zh_Hans": "查看全部 {n} 站", "zh_Hant": "查看全部 {n} 站"},
    "sm_walk": {"en": "Walk", "zh_Hans": "步行", "zh_Hant": "步行"},
    "sm_bicycle": {"en": "Bicycle", "zh_Hans": "骑行", "zh_Hant": "踩單車"},
    "sm_mtr": {"en": "MTR", "zh_Hans": "港铁", "zh_Hant": "港鐵"},
    "sm_bus": {"en": "Bus", "zh_Hans": "巴士", "zh_Hant": "巴士"},
    "sm_tram": {"en": "Tram", "zh_Hans": "电车", "zh_Hant": "電車"},
    "sm_ferry": {"en": "Ferry", "zh_Hans": "渡轮", "zh_Hant": "渡輪"},
    "sm_transit": {"en": "Transit", "zh_Hans": "公共交通", "zh_Hant": "公共交通"},
    "minutes": {"en": "min", "zh_Hans": "分钟", "zh_Hant": "分鐘"},
    "leg_duration": {"en": "about {n} min", "zh_Hans": "约 {n} 分钟", "zh_Hant": "約 {n} 分鐘"},
    "leg_duration_short": {"en": "under 1 min", "zh_Hans": "不到 1 分钟", "zh_Hant": "不到 1 分鐘"},
    "leg_duration_unknown": {"en": "duration unavailable", "zh_Hans": "耗时未知", "zh_Hant": "耗時未知"},
    "eta": {"en": "Estimated arrival", "zh_Hans": "预计到达", "zh_Hant": "預計到達"},
    "depart": {"en": "Depart", "zh_Hans": "出发", "zh_Hant": "出發"},
    "start_marker": {"en": "Start", "zh_Hans": "起点", "zh_Hant": "起點"},
    "end_marker": {"en": "End", "zh_Hans": "终点", "zh_Hant": "終點"},
    "tbd": {"en": "TBD", "zh_Hans": "待定", "zh_Hant": "待定"},
}


def t(key, **fmt):
    s = I18N.get(key, {}).get(LANG, key)
    if fmt:
        try:
            s = s.format(**fmt)
        except (KeyError, IndexError, ValueError):
            pass
    return s


def refresh_otp_status():
    ok, detail = otp_query.check_otp(timeout=2)
    st.session_state["otp_ok"] = ok
    st.session_state["otp_detail"] = detail
    return ok, detail


def get_otp_status():
    if "otp_ok" not in st.session_state:
        return refresh_otp_status()
    return st.session_state["otp_ok"], st.session_state.get("otp_detail", "")


@st.cache_data(show_spinner=False)
def load_model_pois():
    """These names are the keys used by the travel matrix and cached legs."""
    pois = pd.read_csv(os.path.join(BASE_DIR, "pois.csv"), dtype=str, keep_default_na=False).to_dict("records")
    details_path = os.path.join(BASE_DIR, "poi_details.json")
    if os.path.exists(details_path):
        with open(details_path, encoding="utf-8") as details_file:
            details = json.load(details_file).get("details", {})
        for poi in pois:
            poi.update(details.get(poi.get("id"), {}))
    return pois


@st.cache_data(show_spinner=False)
def load_map_pois():
    pois = load_model_pois()

    details_path = os.path.join(BASE_DIR, "poi_details.json")
    if not os.path.exists(details_path):
        return pois
    with open(details_path, encoding="utf-8") as details_file:
        visitor_info = json.load(details_file)
    details = visitor_info.get("details", {})
    return [
        *({**poi, **details.get(poi.get("id"), {})} for poi in pois),
        *visitor_info.get("map_only", []),
    ]


POI_CARD_CSS = """
<style>
.st-key-poi_card { position: relative; }
.st-key-poi_card .st-key-poi_close {
    position: absolute; inset-block-start: .4rem; inset-inline-end: .4rem;
    z-index: 1; width: fit-content;
}
.st-key-poi_close button { min-width: 2.5rem; min-height: 2.5rem; }
.st-key-poi_close button p { font-size: 1.45rem; line-height: 1; }
.hk-poi-card header { display: flex; align-items: center; gap: .9rem; padding-inline-end: 2.5rem; }
.hk-poi-card .hk-poi-emblem {
    flex: 0 0 2.8rem; height: 2.8rem; display: grid; place-items: center;
    background: #a74811; color: #fff; border-radius: 14px; font-size: 1.3rem;
}
.hk-poi-card .hk-poi-photo-trigger {
    position: relative; flex: 0 0 3.75rem; padding: 0; border: 0;
    border-radius: 14px; background: transparent; cursor: zoom-in;
}
.hk-poi-photo-trigger::after {
    content: '+'; position: absolute; right: 3px; bottom: 3px; display: grid;
    place-items: center; width: 1.05rem; height: 1.05rem; border-radius: 50%;
    background: #251a16dd; color: #fff; font-size: .85rem; line-height: 1;
    pointer-events: none;
}
.hk-poi-photo-trigger:focus-visible, .hk-poi-photo-close:focus-visible {
    outline: 2px solid #ba733f; outline-offset: 3px;
}
.hk-poi-card .hk-poi-photo {
    display: block; width: 3.75rem; height: 3.75rem; border-radius: 14px;
    object-fit: cover; background: #eadac2;
}
.hk-poi-photo-preview[popover] {
    position: fixed; inset: 0; margin: auto; width: fit-content; height: fit-content;
    max-width: calc(100vw - 2rem); max-height: calc(100dvh - 2rem);
    padding: 0; border: 0; border-radius: 14px; overflow: hidden; background: #171310;
    box-shadow: 0 16px 64px #0008;
}
.hk-poi-photo-preview::backdrop { background: #18130edd; }
.hk-poi-photo-preview .hk-poi-photo-full {
    display: block; width: auto; height: auto; object-fit: contain;
    max-width: min(54rem, calc(100vw - 2rem)); max-height: calc(100dvh - 2rem);
}
.hk-poi-photo-close {
    position: absolute; top: .7rem; right: .7rem; display: grid; place-items: center;
    width: 2.25rem; height: 2.25rem; padding: 0; border: 1px solid #ffffff80;
    border-radius: 50%; background: #251a16e6; color: #fff; font-size: 1.5rem;
    line-height: 1; cursor: pointer;
}
.hk-poi-card .hk-poi-title {
    margin: .25rem 0 0; padding: 0; font-size: 1.35rem;
    line-height: 1.25; font-weight: 700; color: inherit; overflow-wrap: anywhere;
}
.hk-poi-card .hk-poi-category {
    display: inline-block; padding: .13rem .55rem; border-radius: 999px;
    background: #f4e4cb; color: #693c16; font-size: .79rem; font-weight: 600;
}
.hk-poi-card dl {
    margin: 1rem 0 0; padding-top: .9rem; border-top: 1px solid #eadac2;
    display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 12rem), 1fr));
    gap: .85rem 1.15rem;
}
.hk-poi-card dt {
    margin-bottom: .22rem; color: #61584e; font-size: .78rem; font-weight: 650;
}
.hk-poi-card dd { margin: 0; font-size: .94rem; line-height: 1.45; overflow-wrap: anywhere; }
.hk-poi-card .hk-poi-coordinate {
    display: inline-block; padding: .1rem .45rem; background: #fff; border: 1px solid #eadac2;
    border-radius: 6px; color: #252932; font-variant-numeric: tabular-nums;
}
.hk-poi-card .hk-poi-hours-multiline { grid-column: 1 / -1; min-width: 0; }
.hk-poi-card .hk-poi-hours-multiline dd { white-space: pre; overflow-x: auto; }
.hk-poi-card .hk-poi-description dd { white-space: pre-line; }
.hk-poi-card .hk-poi-description { grid-column: 1 / -1; }
.hk-poi-card .hk-poi-links { display: flex; align-items: center; flex-wrap: wrap; gap: .45rem 1rem; margin-top: .9rem; }
.hk-poi-card .hk-poi-links a {
    color: #843607; font-size: .9rem;
    font-weight: 650; text-decoration: underline; text-underline-offset: .18em;
}
.hk-poi-card .hk-poi-photo-credit { margin: .55rem 0 0; color: #61584e; font-size: .76rem; }
.hk-poi-card .hk-poi-photo-credit a { color: inherit; text-underline-offset: .14em; }
</style>
"""


def poi_text(poi, field):
    value = poi.get(field, "")
    if isinstance(value, dict):
        value = value.get(LANG) or value.get("en") or ""
    return value.strip()


def poi_title(poi):
    localized_title = poi_text(poi, "title")
    if localized_title:
        return localized_title
    name_en = poi.get("name_en", "").strip()
    name_zh = poi.get("name_zh", "").strip()
    ordered = (name_en, name_zh) if LANG == "en" else (name_zh, name_en)
    return next((name for name in ordered if name), poi.get("id") or t("poi_attraction"))


def poi_link(url, label):
    try:
        site = urlsplit(url)
        if site.scheme not in ("http", "https") or not site.hostname:
            return ""
    except ValueError:
        return ""
    return (
        f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">'
        f'{label} <span aria-hidden="true">↗</span></a>'
    )


def load_poi_photo(poi, *, large=False):
    photo = poi.get("photo") or {}
    filename = photo.get("file", "")
    position = "center top" if photo.get("align_top") else "center"
    if not filename.endswith(".jpg") or filename != os.path.basename(filename):
        return "", position
    directory = os.path.join(BASE_DIR, "poi_images", "large" if large else "")
    try:
        with open(os.path.join(directory, filename), "rb") as photo_file:
            photo_url = "data:image/jpeg;base64," + b64encode(photo_file.read()).decode("ascii")
            return photo_url, position
    except FileNotFoundError:
        return "", position


def poi_marker_icon(name, photo_url, photo_position):
    if not photo_url:
        return folium.Icon(color="orange", icon="star")
    return folium.DivIcon(
        icon_size=(38, 44), icon_anchor=(19, 44), class_name="hk-poi-photo-pin",
        html=(
            '<span aria-hidden="true" style="position:absolute;z-index:0;left:14px;top:32px;'
            'width:11px;height:11px;transform:rotate(45deg);background:#fff;'
            'border-right:1px solid #712d0c;border-bottom:1px solid #712d0c"></span>'
            f'<img src="{photo_url}" alt="{escape(name)}" '
            'style="position:relative;z-index:1;display:block;width:38px;height:38px;box-sizing:border-box;'
            f'border:2px solid #fff;border-radius:50%;object-fit:cover;object-position:{photo_position};'
            'background:#ba733f;'
            'box-shadow:0 0 0 1px #712d0c,0 2px 5px #251a1666">'
        ),
    )


def select_poi_from_map():
    map_state = st.session_state["map"]
    location = map_state.get("last_object_clicked")
    if location:
        st.session_state["selected_poi_marker"] = (
            round(location["lat"], 6), round(location["lng"], 6), map_state.get("last_object_clicked_tooltip"),
        )


def render_poi_details(poi, name, lat, lon, photo_url, photo_position, *, planner=False, can_plan=True):
    category = poi.get("category", "").strip()
    category_key = f"poi_{category}"
    if category_key in I18N and category:
        category_label = t(category_key)
    else:
        category_label = category.replace("_", " ").capitalize() or t("poi_attraction")
    address = poi_text(poi, "address")
    opening = poi.get("open", "").strip()
    closing = poi.get("close", "").strip()
    hours = poi_text(poi, "hours")
    description = poi_text(poi, "description")

    fields = []
    if address:
        fields.append(f'<div><dt>{t("poi_address")}</dt><dd>{escape(address)}</dd></div>')
    fields.append(
        f'<div><dt>{t("poi_coordinates")}</dt><dd>'
        f'<span class="hk-poi-coordinate">{lat:.5f}, {lon:.5f}</span></dd></div>'
    )
    # The shipped CSV uses 00:00–23:59 as a placeholder for every attraction.
    if not hours and opening and closing and (opening, closing) != ("00:00", "23:59"):
        hours = f"{opening}–{closing}"
    if hours:
        hours_html = escape(hours).replace("\n", "&#10;")
        hours_class = "hk-poi-hours hk-poi-hours-multiline" if "\n" in hours else "hk-poi-hours"
        fields.append(
            f'<div class="{hours_class}"><dt>{t("poi_hours")}</dt><dd>{hours_html}</dd></div>'
        )
    if description:
        description_html = escape(description).replace("\n", "&#10;")
        fields.append(
            f'<div class="hk-poi-description"><dt>{t("poi_description")}</dt>'
            f'<dd>{description_html}</dd></div>'
        )
    source = poi_text(poi, "source_url")
    hours_url = poi_text(poi, "hours_url")
    links = poi_link(source, t("poi_source")) or poi_link(poi_text(poi, "website"), t("poi_website"))
    if hours_url != source:
        links += poi_link(hours_url, t("poi_hours_source"))
    links = f'<div class="hk-poi-links">{links}</div>' if links else ""
    photo_credit = ""
    photo_preview = ""
    avatar = '<span class="hk-poi-emblem" aria-hidden="true">★</span>'
    if photo_url:
        large_photo_url, _ = load_poi_photo(poi, large=True)
        open_label = t("poi_photo_open")
        avatar = (
            '<button class="hk-poi-photo-trigger" type="button" popovertarget="hk-poi-photo-preview" '
            f'aria-label="{open_label}" title="{open_label}">'
            f'<img class="hk-poi-photo" src="{photo_url}" alt="" style="object-position:{photo_position}">'
            '</button>'
        )
        photo_preview = (
            '<div class="hk-poi-photo-preview" id="hk-poi-photo-preview" popover="auto" '
            f'role="dialog" aria-label="{escape(name)}">'
            f'<img class="hk-poi-photo-full" src="{large_photo_url or photo_url}" alt="{escape(name)}">'
            '<button class="hk-poi-photo-close" type="button" popovertarget="hk-poi-photo-preview" '
            f'popovertargetaction="hide" aria-label="{t("poi_photo_close")}" autofocus>×</button></div>'
        )
        photo = poi["photo"]
        photographer = poi_link(photo["source_url"], escape(photo["author"]))
        license_link = poi_link(photo["license_url"], escape(photo["license"]))
        photo_credit = (
            f'<p class="hk-poi-photo-credit">{t("poi_photo_credit")} {photographer} · {license_link}</p>'
        )
    with st.container(border=True, key="poi_card"):
        st.button(
            "×", key="poi_close", help=t("poi_close"), type="tertiary",
            on_click=st.session_state.pop, args=("selected_poi_marker", None),
        )
        st.markdown(
            f'{POI_CARD_CSS}<section class="hk-poi-card" aria-labelledby="hk-poi-title">'
            f'<header>{avatar}<div>'
            f'<span class="hk-poi-category">{escape(category_label)}</span>'
            f'<h2 class="hk-poi-title" id="hk-poi-title">{escape(name)}</h2></div></header>'
            f'<dl>{"".join(fields)}</dl>{links}{photo_credit}{photo_preview}</section>',
            unsafe_allow_html=True,
        )
        start_column, end_column = st.columns(2)
        if planner and not can_plan:
            st.caption(t("plan_unavailable"))
        start_column.button(
            t("poi_set_start"), key="poi_set_start", use_container_width=True,
            disabled=planner and not can_plan, on_click=set_poi_endpoint,
            args=("start", poi, name, lat, lon, planner),
        )
        end_column.button(
            t("poi_set_end"), key="poi_set_end", use_container_width=True, type="primary",
            disabled=planner and not can_plan, on_click=set_poi_endpoint,
            args=("end", poi, name, lat, lon, planner),
        )


def route_leg_kind(leg):
    mode = (leg.get("mode") or "").lower()
    if mode in ("walk", "bicycle", "bus", "tram", "ferry"):
        return mode
    if mode == "subway" or fares_mod.is_mtr_leg(leg):
        return "mtr"
    return "transit"


def _strip_agency(name):
    name = name.strip()
    if name.startswith("["):
        idx = name.find("]")
        if idx != -1:
            name = name[idx + 1:].lstrip()
    return name


def _display_stop(raw):
    """Return the KMB-preferred stop name without the agency tag."""
    if not raw:
        return ""
    variants = [v.strip() for v in str(raw).split("|") if v.strip()]
    if not variants:
        return ""
    chosen = None
    for v in variants:
        if v.startswith("[KMB]") and not v.startswith("[KMB+CTB]"):
            chosen = v
            break
    if chosen is None:
        for v in variants:
            if v.startswith("[KMB+CTB]"):
                chosen = v
                break
    if chosen is None:
        chosen = variants[0]
    chosen = _strip_agency(chosen)
    chosen = chosen.split("<BR>")[0].split("<br>")[0]
    return chosen.rstrip(" /").strip()


def _dedupe_itineraries(results, limit=3):
    seen = set()
    out = []
    for r in results:
        sig = tuple(sorted(
            (leg.get("mode"), (leg.get("route") or {}).get("shortName"))
            for leg in r.get("legs") or []
            if (leg.get("mode") or "").upper() not in ("WALK", "BICYCLE")
        ))
        if sig not in seen:
            seen.add(sig)
            out.append(r)
        if len(out) >= limit:
            break
    return out or results


def _decode_polyline(encoded):
    """Decode a Google-encoded polyline into [(lat, lon), ...]."""
    pts = []
    index = 0
    lat = 0
    lng = 0
    n = len(encoded or "")
    while index < n:
        shift = 0
        result = 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        lat += ~(result >> 1) if result & 1 else (result >> 1)
        shift = 0
        result = 0
        while True:
            b = ord(encoded[index]) - 63
            index += 1
            result |= (b & 0x1F) << shift
            shift += 5
            if b < 0x20:
                break
        lng += ~(result >> 1) if result & 1 else (result >> 1)
        pts.append((lat / 1e5, lng / 1e5))
    return pts


def format_leg_duration(leg):
    seconds = leg.get("duration")
    if seconds is None:
        start_ms, end_ms = leg.get("startTime"), leg.get("endTime")
        if start_ms is not None and end_ms is not None:
            seconds = (end_ms - start_ms) / 1000
    if seconds is None or seconds < 0:
        return t("leg_duration_unknown")
    if seconds < 60:
        return t("leg_duration_short")
    return t("leg_duration", n=int(seconds / 60 + 0.5))


ROUTE_RESULTS_CSS = """
<style>
.hk-route-results {
    --route-text: #213330; --route-muted: #516660; --route-accent: #176458;
    --route-border: #d9e5e1; --route-tint: #eef7f4;
    color: var(--route-text);
}
.hk-route-results header {
    padding: .85rem 1rem; margin-bottom: .7rem; border-radius: 12px;
    background: var(--route-tint); border: 1px solid var(--route-border);
}
.hk-route-results .hk-route-heading, .hk-route-itinerary, .hk-route-leg-heading {
    display: flex; align-items: baseline; justify-content: space-between;
    flex-wrap: wrap; column-gap: .8rem; row-gap: .15rem;
}
.hk-route-results h3, .hk-route-results h4 { margin: 0; padding: 0; color: var(--route-text); }
.hk-route-results h3 { font-size: 1.08rem; font-weight: 750; }
.hk-route-results h4 { font-size: .93rem; font-weight: 700; }
.hk-route-results .hk-route-sort, .hk-route-modes, .hk-route-fare, .hk-route-clock {
    color: var(--route-muted); font-size: .82rem;
}
.hk-route-results .hk-route-journey {
    margin: .25rem 0 0; font-size: 1.05rem; line-height: 1.35;
    font-weight: 700; overflow-wrap: anywhere;
}
.hk-route-results summary { list-style: none; cursor: pointer; }
.hk-route-results summary::-webkit-details-marker { display: none; }
.hk-route-results summary:focus-visible { outline: 2px solid var(--route-accent); outline-offset: -2px; }
.hk-route-option {
    margin: 0 0 .62rem; border: 1px solid var(--route-border); border-radius: 12px;
    background: #fff;
}
.hk-route-option[open] { border-color: #94bdb2; }
.hk-route-option > summary {
    display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: .75rem;
    align-items: center; padding: .75rem 1rem; border-radius: 11px;
}
.hk-route-option[open] > summary { border-radius: 11px 11px 0 0; background: #f5faf8; }
.hk-route-option > summary:hover { background: var(--route-tint); }
.hk-route-number { display: flex; align-items: center; flex-wrap: wrap; gap: .25rem .5rem; }
.hk-route-number strong { font-size: .94rem; }
.hk-route-badge {
    background: #d8eee8; color: #174f45; border-radius: 999px; padding: .1rem .45rem;
    font-size: .7rem; font-weight: 650;
}
.hk-route-modes { display: block; margin-top: .13rem; overflow-wrap: anywhere; }
.hk-route-totals { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.hk-route-total-time { color: var(--route-accent); font-size: 1.28rem; line-height: 1.15; font-weight: 750; }
.hk-route-total-time small { font-size: .77rem; font-weight: 650; }
.hk-route-fare { display: block; margin-top: .2rem; }
.hk-route-chevron {
    width: .48rem; height: .48rem; border-right: 2px solid var(--route-muted);
    border-bottom: 2px solid var(--route-muted); transform: rotate(45deg);
}
.hk-route-option[open] > summary .hk-route-chevron { transform: rotate(225deg); }
.hk-route-body { padding: .85rem 1rem .75rem; border-top: 1px solid var(--route-border); }
.hk-route-clock { display: flex; flex-wrap: wrap; gap: .25rem .65rem; }
.hk-route-clock strong { color: var(--route-text); font-variant-numeric: tabular-nums; white-space: nowrap; }
.hk-route-results .hk-route-timeline { list-style: none; margin: .85rem 0 0; padding: 0; }
.hk-route-results .hk-route-leg {
    --leg-dot: #698079; position: relative; margin: 0; padding: 0 0 .85rem 1.3rem;
}
.hk-route-leg[data-kind="mtr"] { --leg-dot: #287396; }
.hk-route-leg[data-kind="bus"] { --leg-dot: #a55b17; }
.hk-route-leg[data-kind="bicycle"] { --leg-dot: #2b7958; }
.hk-route-leg[data-kind="tram"] { --leg-dot: #7b5c8b; }
.hk-route-leg[data-kind="ferry"] { --leg-dot: #386eaa; }
.hk-route-leg::before, .hk-route-leg::after { content: ''; position: absolute; }
.hk-route-leg:not(:last-child)::before {
    top: .62rem; bottom: -.62rem; left: .275rem; width: 1px; background: #cbdcd6;
}
.hk-route-leg::after { top: .38rem; left: 0; width: .62rem; height: .62rem; border-radius: 50%; background: var(--leg-dot); }
.hk-route-leg-heading strong { min-width: 0; overflow-wrap: anywhere; font-size: .91rem; }
.hk-route-leg-time { color: var(--route-accent); font-size: .8rem; font-weight: 650; white-space: nowrap; }
.hk-route-results .hk-route-places {
    margin: .12rem 0 0; color: var(--route-muted); font-size: .86rem; line-height: 1.4; overflow-wrap: anywhere;
}
.hk-route-disclosure { margin-top: .15rem; }
.hk-route-disclosure > summary { padding: .16rem 0; color: var(--route-accent); font-size: .79rem; font-weight: 600; }
.hk-route-disclosure > summary::before { content: '›'; display: inline-block; margin-right: .38rem; }
.hk-route-disclosure[open] > summary::before { transform: rotate(90deg); }
.hk-route-results .hk-route-disclosure ol, .hk-route-results .hk-route-disclosure ul {
    margin: .3rem 0 .15rem; padding-left: 1.3rem; color: var(--route-muted); font-size: .82rem;
    overflow-wrap: anywhere;
}
.hk-route-fare-detail { border-top: 1px solid var(--route-border); padding-top: .38rem; }
@media (max-width: 600px) {
    .hk-route-results header, .hk-route-option > summary, .hk-route-body { padding-left: .72rem; padding-right: .72rem; }
    .hk-route-option > summary { gap: .48rem; }
}
</style>
"""


def route_place_name(name):
    prefix, _, label = name.partition(" ")
    return label if label and prefix in (*PLACE_TAG.values(), "📍") else name


def format_route_fare(fare):
    return f"HKD {fare:.1f}" if fare is not None else t("tbd")


def render_route_leg(leg, start_name, end_name):
    kind = route_leg_kind(leg)
    title = t(f"sm_{kind}")
    route = leg.get("route") or {}
    route_name = route.get("shortName") or route.get("longName")
    if route_name:
        localized = names.line_name(route_name, LANG)
        title = localized if kind == "mtr" else f"{title} {localized}"
    origin = (leg.get("from") or {}).get("name") or "?"
    destination = (leg.get("to") or {}).get("name") or "?"
    origin = start_name if origin == "Origin" else names.stop_name(_display_stop(origin) or origin, LANG)
    destination = end_name if destination == "Destination" else names.stop_name(_display_stop(destination) or destination, LANG)
    stops = [names.stop_name(_display_stop(stop["name"]) or stop["name"], LANG)
             for stop in leg.get("intermediateStops") or [] if stop.get("name")]
    all_stops = ""
    if stops:
        stop_items = "".join(f"<li>{escape(stop)}</li>" for stop in [origin, *stops, destination])
        all_stops = (
            f'<details class="hk-route-disclosure"><summary>{t("stops_full", n=len(stops) + 2)}</summary>'
            f'<ol>{stop_items}</ol></details>'
        )
    return (
        f'<li class="hk-route-leg" data-kind="{kind}"><div class="hk-route-leg-heading">'
        f'<strong>{escape(title)}</strong><span class="hk-route-leg-time">{format_leg_duration(leg)}</span>'
        f'</div><p class="hk-route-places">{escape(origin)} → {escape(destination)}</p>{all_stops}</li>'
    )


def render_route_results(results, start_name, end_name, fastest):
    cards = []
    for index, route in enumerate(results):
        modes = dict.fromkeys(route_leg_kind(leg) for leg in route["legs"])
        mode_summary = " + ".join(t(f"sm_{mode}") for mode in modes)
        duration = round(route["duration"] / 60, 1)
        open_attr = " open" if index == 0 else ""
        badge = ""
        if index == 0:
            badge = f'<span class="hk-route-badge">{t("fastest" if fastest else "cheapest")}</span>'

        times = []
        for key, label in (("start_time", "depart"), ("end_time", "eta")):
            if route.get(key) is not None:
                clock = datetime.fromtimestamp(route[key] / 1000).strftime("%H:%M")
                times.append(f'<span>{t(label)} <strong>{clock}</strong></span>')

        fare_details = ""
        if route["breakdown"]:
            fares = "".join(
                f'<li>{escape(item["label"])} · {format_route_fare(item.get("fare"))}</li>'
                for item in route["breakdown"]
            )
            fare_details = (
                f'<details class="hk-route-disclosure hk-route-fare-detail"><summary>{t("fare_detail")}</summary>'
                f'<ul>{fares}</ul></details>'
            )
        legs = "".join(render_route_leg(leg, start_name, end_name) for leg in route["legs"])
        cards.append(
            f'<details class="hk-route-option"{open_attr}><summary>'
            f'<span><span class="hk-route-number"><strong>{t("plan_n", n=index + 1)}</strong>{badge}</span>'
            f'<span class="hk-route-modes">{mode_summary}</span></span>'
            f'<span class="hk-route-totals"><span class="hk-route-total-time">{duration:g} <small>{t("minutes")}</small></span>'
            f'<span class="hk-route-fare">{format_route_fare(route["fare"])}</span></span>'
            '<span class="hk-route-chevron" aria-hidden="true"></span></summary>'
            f'<div class="hk-route-body"><div class="hk-route-itinerary"><h4>{t("trip")}</h4>'
            f'<div class="hk-route-clock">{"".join(times)}</div></div>'
            f'<ol class="hk-route-timeline">{legs}</ol>{fare_details}</div></details>'
        )
    ordering = t("results_fastest" if fastest else "results_by_fare")
    st.markdown(
        f'{ROUTE_RESULTS_CSS}<section class="hk-route-results" aria-labelledby="hk-route-results-title">'
        f'<header><div class="hk-route-heading"><h3 id="hk-route-results-title">{t("route_results")}</h3>'
        f'<span class="hk-route-sort">{ordering}</span></div>'
        f'<p class="hk-route-journey">{escape(start_name)} → {escape(end_name)}</p>'
        f'</header>{"".join(cards)}</section>',
        unsafe_allow_html=True,
    )


def render_planned_results(plan, legs, pois_by_name):
    def title(name):
        return poi_title(pois_by_name[name])

    journey = " → ".join(escape(title(name)) for name in plan["stops"])
    segments = []
    for index, segment in enumerate(legs, 1):
        origin = title(segment["from"])
        destination = title(segment["to"])
        itinerary_legs = (segment["itin"] or {}).get("legs") or []
        label = f'{t("plan_segment", n=index)} · {escape(origin)} → {escape(destination)}'
        mode_names = dict.fromkeys(route_leg_kind(leg) for leg in itinerary_legs)
        if not mode_names:
            mode_names = dict.fromkeys(
                route_leg_kind({"mode": mode.strip()}) for mode in segment["modes"].split("+") if mode.strip()
            )
        modes = " + ".join(t(f"sm_{mode}") for mode in mode_names)
        duration = f'{segment["matrix_min"]:g} <small>{t("minutes")}</small>'
        summary = (
            f'<span><span class="hk-route-number"><strong>{label}</strong></span>'
            f'<span class="hk-route-modes">{modes}</span></span>'
            f'<span class="hk-route-totals"><span class="hk-route-total-time">{duration}</span></span>'
        )
        details = (
            '<ol class="hk-route-timeline">'
            + "".join(render_route_leg(leg, origin, destination) for leg in itinerary_legs)
            + '</ol>'
        ) if itinerary_legs else f'<p class="hk-route-places">{t("plan_details_unavailable")}</p>'
        open_attr = " open" if index == 1 else ""
        segments.append(
            f'<details class="hk-route-option"{open_attr}><summary>{summary}'
            '<span class="hk-route-chevron" aria-hidden="true"></span></summary>'
            f'<div class="hk-route-body">{details}</div></details>'
        )

    _over = plan.get("over", 0) or 0
    over_text = "" if plan.get("fits") else f'（{t("plan_over_by", n=f"{_over:.0f}")}）'
    st.markdown(
        f'{ROUTE_RESULTS_CSS}<section class="hk-route-results" aria-labelledby="hk-route-results-title">'
        f'<header><div class="hk-route-heading"><h3 id="hk-route-results-title">{t("plan_result")}</h3>'
        f'<span class="hk-route-sort">{t("plan_score")} <strong>{plan["score"]}</strong></span></div>'
        f'<p class="hk-route-journey">{journey}</p>'
        f'<p class="hk-route-places">{t("plan_total")} <strong>{plan["time"]:.0f} {t("minutes")}</strong>'
        f' · {t("plan_fits") if plan.get("fits") else t("plan_over")}{over_text}</p>'
        f'<p class="hk-route-places">{t("plan_estimate")}</p>'
        f'</header>{"".join(segments)}</section>', unsafe_allow_html=True,
    )


def itinerary_points(legs, start_lat, start_lon, end_lat, end_lon):
    """Collect the real route geometry from each leg's legGeometry polyline."""
    pts = []
    for leg in legs or []:
        geom = (leg.get("legGeometry") or {}).get("points")
        if geom:
            pts.extend(_decode_polyline(geom))
    if not pts:
        # fallback: straight line through stops
        pts = [(start_lat, start_lon)]
        for leg in legs or []:
            f = leg.get("from") or {}
            if f.get("lat") is not None:
                pts.append((f["lat"], f["lon"]))
            for s in (leg.get("intermediateStops") or []):
                if s.get("lat") is not None:
                    pts.append((s["lat"], s["lon"]))
            tt = leg.get("to") or {}
            if tt.get("lat") is not None:
                pts.append((tt["lat"], tt["lon"]))
        pts.append((end_lat, end_lon))
    return pts


def set_route_endpoint(scope, name, lat, lon):
    lat_key, lon_key = f"{scope}_lat", f"{scope}_lon"
    if (st.session_state.get(lat_key), st.session_state.get(lon_key)) != (lat, lon):
        for key in ("results", "route_points", "results_error"):
            st.session_state.pop(key, None)
    st.session_state[lat_key] = lat
    st.session_state[lon_key] = lon
    st.session_state[f"{scope}_name"] = name
    st.session_state[f"{scope}_q"] = name


def set_poi_endpoint(scope, poi, name, lat, lon, planner):
    if planner:
        st.session_state[f"plan_{scope}"] = poi["name_en"]
    else:
        set_route_endpoint(scope, name, lat, lon)


def format_place(place):
    name_en = place.get("name_en") or ""
    name_zh = place.get("name_zh") or ""
    if LANG != "en":
        localized = names.stop_name(name_en, LANG)
        if localized != name_en:
            name_zh = localized
        elif LANG == "zh_Hans":
            name_zh = names.to_hans(name_zh)
    ordered = (name_en, name_zh) if LANG == "en" else (name_zh, name_en)
    names_text = " / ".join(dict.fromkeys(name for name in ordered if name))
    return f"{PLACE_TAG[place['type']]} {names_text}"


def place_picker(scope):
    label = t(scope)
    icon = "🟢" if scope == "start" else "🔴"
    name = st.session_state[f"{scope}_name"] or ""
    query_key = f"{scope}_q"
    selection_key = f"{scope}_sel"
    st.session_state.setdefault(query_key, name)
    q = st.text_input(
        f"{icon} {label}", key=query_key, placeholder=t("search_ph"),
        on_change=st.session_state.pop, args=(selection_key, None),
    ).strip()
    if q and q != name:
        hits = geocoding.search(q, 10)
        if hits:
            labels = [format_place(place) for place in hits]
            duplicates = Counter(labels)

            def match_label(index):
                label = labels[index]
                if duplicates[label] > 1:
                    return f"{label} ({hits[index]['lat']:.5f}, {hits[index]['lon']:.5f})"
                return label

            selected = st.selectbox(t("search_result"), range(len(hits)), key=selection_key, format_func=match_label)
            place = hits[selected]
            st.button(
                t("poi_set_start" if scope == "start" else "poi_set_end"), key=f"{scope}_apply",
                on_click=set_route_endpoint, args=(scope, labels[selected], place["lat"], place["lon"]),
            )
        else:
            st.caption(t("no_match"))
    lat, lon = st.session_state[f"{scope}_lat"], st.session_state[f"{scope}_lon"]
    if lat is not None and lon is not None:
        st.caption(f"{t('current')} {lat:.5f}, {lon:.5f}")
    else:
        st.caption(t("not_set"))


def query_point_route(mode, date, time):
    for key in ("results", "route_points", "results_error"):
        st.session_state.pop(key, None)

    ok, detail = refresh_otp_status()
    if not ok:
        st.session_state["results_error"] = t("otp_down", cmd=OTP_START_CMD, detail=detail)
        return

    start = (st.session_state.start_lat, st.session_state.start_lon)
    end = (st.session_state.end_lat, st.session_state.end_lon)
    with st.spinner(t("querying")):
        try:
            plans = otp_query.query_transit_route(
                *start, *end, date, time, modes=MODE_OPTIONS[mode], num_itineraries=3,
            )
        except otp_query.OTPTimeout as exc:
            st.session_state["results_error"] = f"{t('otp_timeout')}\n\n`{exc}`"
            return
        except otp_query.OTPUnreachable as exc:
            st.session_state["results_error"] = t("otp_down", cmd=OTP_START_CMD, detail=str(exc))
            return

    if not plans:
        st.session_state["results_error"] = t("no_route")
        return

    enriched = []
    for itinerary in plans:
        total_fare, breakdown = fares_mod.itinerary_fare(itinerary.get("legs"))
        enriched.append({
            "duration": itinerary.get("duration", 0),
            "legs": itinerary.get("legs") or [],
            "fare": total_fare,
            "breakdown": breakdown,
            "start_time": itinerary.get("startTime"),
            "end_time": itinerary.get("endTime"),
        })
    if mode == "fastest":
        enriched.sort(key=lambda route: route["duration"])
    else:
        enriched.sort(key=lambda route: (route["fare"] if route["fare"] is not None else float("inf"), route["duration"]))

    results = _dedupe_itineraries(enriched, limit=3)
    st.session_state["results"] = results
    st.session_state["route_points"] = itinerary_points(results[0]["legs"], *start, *end)


def draw_planned_route(map_view, legs, pois_by_name):
    for segment in legs:
        origin = pois_by_name[segment["from"]]
        destination = pois_by_name[segment["to"]]
        start = (float(origin["lat"]), float(origin["lon"]))
        end = (float(destination["lat"]), float(destination["lon"]))
        detailed_legs = (segment["itin"] or {}).get("legs") or []
        options = {"dash_array": "5, 7"} if not detailed_legs else {}
        points = itinerary_points(detailed_legs, *start, *end)
        folium.PolyLine(points, color="#1f77b4", weight=4, opacity=0.75, **options).add_to(map_view)
        for point in (start, end):
            folium.CircleMarker(point, radius=5, color="#1f77b4", fill=True, fill_opacity=1).add_to(map_view)


def render_map_pois(map_view, show_pois, planner, pois_by_name):
    by_marker = {}
    if show_pois:
        for poi in load_map_pois():
            try:
                lat, lon = float(poi.get("lat")), float(poi.get("lon"))
            except (TypeError, ValueError):
                continue
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            title = poi_title(poi)
            photo, position = load_poi_photo(poi)
            by_marker[round(lat, 6), round(lon, 6), title] = (poi, title, lat, lon, photo, position)
            # Folium injects tooltip HTML into a JavaScript template literal.
            tooltip = escape(title).replace("`", "&#96;").replace("$", "&#36;").replace("\\", "&#92;")
            folium.Marker([lat, lon], tooltip=tooltip, icon=poi_marker_icon(title, photo, position)).add_to(map_view)

    st_folium(
        map_view, height=380, width=None, key="map",
        # The click count changes even when the same marker is clicked again.
        returned_objects=["last_object_clicked", "last_object_clicked_tooltip", "last_object_clicked_count"],
        on_change=select_poi_from_map,
    )
    if not show_pois:
        st.session_state.pop("selected_poi_marker", None)
    selected = by_marker.get(st.session_state.get("selected_poi_marker"))
    if selected:
        render_poi_details(*selected, planner=planner, can_plan=selected[0]["name_en"] in pois_by_name)


# ---- i18n init + top bar ----
LANG = LANGS[st.session_state["lang"]]
c_title, c_lang = st.columns([3.2, 1])
with c_title:
    st.title(t("title"))
    st.caption(t("caption"))
with c_lang:
    st.caption(t("language"))
    st.radio("language", list(LANGS.keys()), horizontal=True, key="lang", label_visibility="collapsed")

left, right = st.columns([1, 1.55], gap="large")
model_pois = load_model_pois()
pois_by_name = {poi["name_en"]: poi for poi in model_pois}
with left:
    st.subheader(t("departure"))
    if st.button(t("now"), key="now_btn"):
        now = datetime.now()
        st.session_state["date_w"] = now.date()
        st.session_state["time_w"] = now.time()
        st.rerun()
    dcol, tcol = st.columns(2)
    with dcol:
        travel_date = st.date_input(t("date"), key="date_w").strftime("%Y-%m-%d")
    with tcol:
        travel_time = st.time_input(t("time"), key="time_w").strftime("%H:%M:%S")

    st.subheader(t("mode"))
    _mode_keys = list(MODE_OPTIONS)
    _saved_mode = st.session_state.get("_saved_mode", _mode_keys[0])
    if _saved_mode not in _mode_keys:
        _saved_mode = _mode_keys[0]
    mode = st.radio("mode", _mode_keys, index=_mode_keys.index(_saved_mode), horizontal=True, key="mode",
                    label_visibility="collapsed", format_func=lambda key: t(f"mode_{key}"))
    st.session_state["_saved_mode"] = mode
    planner = mode == "planner"

    if planner:
        st.subheader(t("plan_section"))
        attractions = list(pois_by_name)

        def attraction_label(name):
            return names.stop_name(name, LANG)

        if attractions:
            st.session_state.setdefault("plan_end", attractions[-1])
        p_start = st.selectbox(t("plan_start"), attractions, key="plan_start", format_func=attraction_label)
        _excluded = {st.session_state.get("plan_start"), st.session_state.get("plan_end")}
        _wp_options = [a for a in attractions if a not in _excluded]
        p_waypoints = st.multiselect(t("plan_waypoints"), _wp_options, key="plan_waypoints", default=[],
                                     format_func=attraction_label)
        p_end = st.selectbox(t("plan_end"), attractions, key="plan_end", format_func=attraction_label)
        budget = st.number_input(t("plan_budget"), min_value=60, max_value=1440, value=480, step=30, key="plan_budget")
        per_visit = st.number_input(t("plan_visit"), min_value=0, max_value=180, value=60, step=15, key="plan_visit")
        request = (p_start, tuple(p_waypoints), p_end, int(budget), int(per_visit), travel_date, travel_time)
        ready = p_start is not None and p_end is not None
    else:
        st.subheader(t("start_end"))
        place_picker("start")
        place_picker("end")
        endpoints = (st.session_state.start_lat, st.session_state.start_lon,
                     st.session_state.end_lat, st.session_state.end_lon)
        ready = all(value is not None for value in endpoints)
        request = (mode, *endpoints, travel_date, travel_time)

    st.subheader(t("options"))
    show_pois = st.checkbox(t("show_pois"), value=True, key="show_pois")
    if not planner and not ready:
        st.info(t("need_start_end"))
    label = t("plan_query" if planner else "query")
    if st.button(label, key="route_query", type="primary", use_container_width=True, disabled=not ready):
        if planner:
            with st.spinner(t("querying")):
                plan, enriched = plan_route(model_pois, *request)
            st.session_state["plan_request"] = request
            st.session_state["plan_result"] = plan
            st.session_state["plan_enriched"] = enriched
        else:
            st.session_state["point_request"] = request
            query_point_route(mode, travel_date, travel_time)

with right:
    active_plan = planner and st.session_state.get("plan_request") == request
    active_point = not planner and st.session_state.get("point_request") == request
    plan = st.session_state.get("plan_result") if active_plan else None
    plan_legs = st.session_state["plan_enriched"]["legs"] if plan else []
    map_center, map_zoom = [22.3193, 114.1694], 11
    if not planner:
        slat, slon, elat, elon = endpoints
        if slat is not None and elat is not None:
            map_center = [(slat + elat) / 2, (slon + elon) / 2]
            map_zoom = 12
    map_view = folium.Map(location=map_center, zoom_start=map_zoom)
    if planner:
        draw_planned_route(map_view, plan_legs, pois_by_name)
    else:
        for lat, lon, label, color, icon in (
            (slat, slon, t("start_marker"), "green", "play"),
            (elat, elon, t("end_marker"), "red", "stop"),
        ):
            if lat is not None and lon is not None:
                folium.Marker([lat, lon], popup=label, icon=folium.Icon(color=color, icon=icon)).add_to(map_view)
        points = st.session_state.get("route_points") if active_point else None
        if points and len(points) >= 2:
            folium.PolyLine(points, color="#1f77b4", weight=4, opacity=0.7).add_to(map_view)

    render_map_pois(map_view, show_pois, planner, pois_by_name)
    if active_plan:
        if plan:
            render_planned_results(plan, plan_legs, pois_by_name)
        else:
            st.info(t("plan_no_route"))
    if active_point:
        error = st.session_state.get("results_error")
        if error:
            st.error(error)
        results = st.session_state.get("results")
        if results:
            start_name = route_place_name(st.session_state.start_name or t("start"))
            end_name = route_place_name(st.session_state.end_name or t("end"))
            render_route_results(results, start_name, end_name, fastest=mode == "fastest")
