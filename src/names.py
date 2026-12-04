# -*- coding: utf-8 -*-
"""Localized names for MTR lines and stops (EN / 简 / 繁)."""
import os

import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)

# MTR line code -> full name in three languages
MTR_LINES = {
    "TWL": {"en": "Tsuen Wan Line", "zh_Hans": "荃湾线", "zh_Hant": "荃灣綫"},
    "ISL": {"en": "Island Line", "zh_Hans": "港岛线", "zh_Hant": "港島綫"},
    "KTL": {"en": "Kwun Tong Line", "zh_Hans": "观塘线", "zh_Hant": "觀塘綫"},
    "TKL": {"en": "Tseung Kwan O Line", "zh_Hans": "将军澳线", "zh_Hant": "將軍澳綫"},
    "EAL": {"en": "East Rail Line", "zh_Hans": "东铁线", "zh_Hant": "東鐵綫"},
    "SIL": {"en": "South Island Line", "zh_Hans": "南港岛线", "zh_Hant": "南港島綫"},
    "TCL": {"en": "Tung Chung Line", "zh_Hans": "东涌线", "zh_Hant": "東涌綫"},
    "AEL": {"en": "Airport Express", "zh_Hans": "机场快线", "zh_Hant": "機場快綫"},
    "DRL": {"en": "Disneyland Resort Line", "zh_Hans": "迪士尼线", "zh_Hant": "迪士尼綫"},
    "TML": {"en": "Tuen Ma Line", "zh_Hans": "屯马线", "zh_Hant": "屯馬綫"},
}

# English POI name (from src/pois.csv) -> traditional Chinese name
POI_ZH = {
    "avenue of stars": "星光大道",
    "clock tower": "鐘樓",
    "golden bauhinia square (and hong kong convention and exhibition centre)": "金紫荊廣場",
    "hong kong disneyland resort": "香港迪士尼樂園",
    "ladies' market": "女人街",
    "lan kwai fong": "蘭桂坊",
    "ocean park hong kong": "海洋公園",
    "temple street night market": "廟街夜市",
    "the peak": "山頂",
    "tsim sha tsui promenade": "尖沙咀海濱",
}

# Bus stop names (cleaned, lowercase) -> {hans, hant}
BUS_ZH = {
    "aberdeen tunnel bus-bus interchange": {"hans": "香港仔隧道转车站", "hant": "香港仔隧道轉車站"},
    "admiralty - mtr exit d": {"hans": "金钟站（D出口）", "hant": "金鐘站（D出口）"},
    "admiralty - united centre, queensway": {"hans": "金钟 - 统一中心, 金钟道", "hant": "金鐘 - 統一中心, 金鐘道"},
    "arsenal street, hennessy road": {"hans": "晏顿街, 轩尼诗道", "hant": "晏頓街, 軒尼詩道"},
    "austin station, jordan road": {"hans": "柯士甸站, 佐敦道", "hant": "柯士甸站, 佐敦道"},
    "battery street, jordan road": {"hans": "炮台街, 佐敦道", "hant": "炮台街, 佐敦道"},
    "burrows street, wan chai road": {"hans": "巴路士街, 湾仔道", "hant": "巴路士街, 灣仔道"},
    "cannon street, gloucester road": {"hans": "坚拿道, 告士打道", "hant": "堅拿道, 告士打道"},
    "central market, des voeux road central": {"hans": "中环街市, 德辅道中", "hant": "中環街市, 德輔道中"},
    "chak yan centre, cornwall street": {"hans": "则仁中心, 歌和老街", "hant": "則仁中心, 歌和老街"},
    "chui yu road, sham mong road": {"hans": "翠裕路, 深旺道", "hant": "翠裕路, 深旺道"},
    "city hall, connaught road central": {"hans": "大会堂, 干诺道中", "hant": "大會堂, 干諾道中"},
    "cross harbour tunnel bus-bus interchange": {"hans": "红磡海底隧道转车站", "hant": "紅磡海底隧道轉車站"},
    "diocesan girls' school, gascoigne road": {"hans": "拔萃女书院, 加士居道", "hant": "拔萃女書院, 加士居道"},
    "disneyland": {"hans": "迪士尼", "hant": "迪士尼"},
    "douglas street, des voeux road central": {"hans": "德忌利士街, 德辅道中", "hant": "德忌利士街, 德輔道中"},
    "dundas street, nathan road": {"hans": "登打士街, 弥敦道", "hant": "登打士街, 彌敦道"},
    "exhibition centre station": {"hans": "会展站", "hant": "會展站"},
    "fleming road, hennessy road": {"hans": "菲林明道, 轩尼诗道", "hant": "菲林明道, 軒尼詩道"},
    "grand plaza, nathan road": {"hans": "雅兰中心, 弥敦道", "hant": "雅蘭中心, 彌敦道"},
    "happy valley racecourse, morrison hill road": {"hans": "跑马地马场, 摩理臣山道", "hant": "跑馬地馬場, 摩理臣山道"},
    "harbour building, pier road": {"hans": "海港商业大厦, 毕打街", "hant": "海港商業大廈, 畢打街"},
    "hoi lai estate, sham mong road": {"hans": "海丽邨, 深旺道", "hant": "海麗邨, 深旺道"},
    "hoi tat estate, sham mong road": {"hans": "海达邨, 深旺道", "hant": "海達邨, 深旺道"},
    "ice house street, near printing house": {"hans": "雪厂街, 近印刷行", "hant": "雪廠街, 近印刷行"},
    "inspiration lake recreation centre": {"hans": "迪欣湖活动中心", "hant": "迪欣湖活動中心"},
    "jardine house, connaught road central": {"hans": "怡和大厦, 干诺道中", "hant": "怡和大廈, 干諾道中"},
    "kent road, cornwall street": {"hans": "根德道, 歌和老街", "hant": "根德道, 歌和老街"},
    "lantau link bus-bus interchange": {"hans": "青屿干线转车站", "hant": "青嶼幹線轉車站"},
    "macao ferry, connaught road central": {"hans": "港澳码头, 干诺道中", "hant": "港澳碼頭, 干諾道中"},
    "ming kei college, cherry street": {"hans": "铭基书院, 樱桃街", "hant": "銘基書院, 櫻桃街"},
    "nam cheong park, sham mong road": {"hans": "南昌公园, 深旺道", "hant": "南昌公園, 深旺道"},
    "nam cheong station, sham mong road": {"hans": "南昌站, 深旺道", "hant": "南昌站, 深旺道"},
    "nanking street, nathan road": {"hans": "南京街, 弥敦道", "hant": "南京街, 彌敦道"},
    "paterson street, gloucester road": {"hans": "百德新街, 告士打道", "hant": "百德新街, 告士打道"},
    "peak road, near 56 peak road b": {"hans": "山顶道, 近山顶道56号B", "hant": "山頂道, 近山頂道56號B"},
    "pedder street, near central station exit d1": {"hans": "毕打街, 近中环站D1出口", "hant": "畢打街, 近中環站D1出口"},
    "public square street, nathan road": {"hans": "众坊街, 弥敦道", "hant": "眾坊街, 彌敦道"},
    "queen street, connaught road west": {"hans": "皇后街, 干诺道西", "hant": "皇后街, 干諾道西"},
    "rumsey street, connaught road central": {"hans": "林士街, 干诺道中", "hant": "林士街, 干諾道中"},
    "shanghai street, jordan road": {"hans": "上海街, 佐敦道", "hant": "上海街, 佐敦道"},
    "shantung street, nathan road": {"hans": "山东街, 弥敦道", "hant": "山東街, 彌敦道"},
    "shek kip mei park, cornwall street": {"hans": "石硖尾公园, 歌和老街", "hant": "石硤尾公園, 歌和老街"},
    "southorn playground, johnston road": {"hans": "修顿球场, 庄士敦道", "hant": "修頓球場, 莊士敦道"},
    "statue square, des voeux road central": {"hans": "皇后像广场, 德辅道中", "hant": "皇后像廣場, 德輔道中"},
    "the long beach, hoi fai road": {"hans": "一号银海, 海辉道", "hant": "一號銀海, 海輝道"},
    "the peak galleria (bus terminus under)": {"hans": "山顶广场（地下巴士总站）", "hant": "山頂廣場（地下巴士總站）"},
    "tin lok lane, wan chai road": {"hans": "天乐里, 湾仔道", "hant": "天樂里, 灣仔道"},
    "wan chai ferry pier, hung hing road": {"hans": "湾仔码头, 鸿兴道", "hant": "灣仔碼頭, 鴻興道"},
    "western harbour crossing bus-bus interchange": {"hans": "西区海底隧道转车站", "hant": "西區海底隧道轉車站"},
    "wong chuk hang hospital, aberdeen tunnel": {"hans": "黄竹坑医院, 香港仔隧道", "hant": "黃竹坑醫院, 香港仔隧道"},
    "yau tsim mong district health centre, argyle street": {"hans": "油尖旺地区康健中心, 亚皆老街", "hant": "油尖旺地區康健中心, 亞皆老街"},
    # short KMB-variant names (as shown by _display_stop)
    "aberdeen tunnel": {"hans": "香港仔隧道", "hant": "香港仔隧道"},
    "admiralty (east) terminus": {"hans": "金钟（东）总站", "hant": "金鐘（東）總站"},
    "admiralty station": {"hans": "金钟站", "hant": "金鐘站"},
    "arsenal street": {"hans": "晏顿街", "hant": "晏頓街"},
    "battery street jordan": {"hans": "炮台街佐敦", "hant": "炮台街佐敦"},
    "cannon street": {"hans": "坚拿道", "hant": "堅拿道"},
    "central market": {"hans": "中环街市", "hant": "中環街市"},
    "chak yan centre": {"hans": "则仁中心", "hant": "則仁中心"},
    "chui yue road": {"hans": "翠裕路", "hant": "翠裕路"},
    "city hall": {"hans": "大会堂", "hant": "大會堂"},
    "cross harbour tunnel bbi": {"hans": "红磡海底隧道转车站", "hant": "紅磡海底隧道轉車站"},
    "diocesan girls' school": {"hans": "拔萃女书院", "hant": "拔萃女書院"},
    "douglas street": {"hans": "德忌利士街", "hant": "德忌利士街"},
    "dundas street mong kok": {"hans": "旺角登打士街", "hant": "旺角登打士街"},
    "exhibition centre station bus terminus": {"hans": "会展站巴士总站", "hant": "會展站巴士總站"},
    "fleming road": {"hans": "菲林明道", "hant": "菲林明道"},
    "fu cheong estate": {"hans": "富昌邨", "hant": "富昌邨"},
    "happy valley race course": {"hans": "跑马地马场", "hant": "跑馬地馬場"},
    "harbour building": {"hans": "海港商业大厦", "hant": "海港商業大廈"},
    "jardine house": {"hans": "怡和大厦", "hant": "怡和大廈"},
    "jordan road, high speed rail station": {"hans": "佐敦道, 高铁西九龙站", "hant": "佐敦道, 高鐵西九龍站"},
    "kent road": {"hans": "根德道", "hant": "根德道"},
    "macao ferry": {"hans": "港澳码头", "hant": "港澳碼頭"},
    "ming kei college": {"hans": "铭基书院", "hant": "銘基書院"},
    "mongkok market complex, yau tsim mong dhc": {"hans": "旺角街市, 油尖旺地区康健中心", "hant": "旺角街市, 油尖旺地區康健中心"},
    "nam cheong park": {"hans": "南昌公园", "hant": "南昌公園"},
    "nanking street, jordan station": {"hans": "南京街, 佐敦站", "hant": "南京街, 佐敦站"},
    "nelson street mong kok": {"hans": "旺角奶路臣街", "hant": "旺角奶路臣街"},
    "paterson street": {"hans": "百德新街", "hant": "百德新街"},
    "public square street yau ma tei": {"hans": "油麻地众坊街", "hant": "油麻地眾坊街"},
    "queen street": {"hans": "皇后街", "hant": "皇后街"},
    "rumsey street": {"hans": "林士街", "hant": "林士街"},
    "shanghai street, temple street night market": {"hans": "上海街, 庙街夜市", "hant": "上海街, 廟街夜市"},
    "shantung street, langham place": {"hans": "山东街, 朗豪坊", "hant": "山東街, 朗豪坊"},
    "shek kip mei park": {"hans": "石硖尾公园", "hant": "石硤尾公園"},
    "statue square": {"hans": "皇后像广场", "hant": "皇后像廣場"},
    "the long beach": {"hans": "一号银海", "hant": "一號銀海"},
    "tonkin street west": {"hans": "东京街西", "hant": "東京街西"},
    "wan chai ferry pier": {"hans": "湾仔码头", "hant": "灣仔碼頭"},
    "western harbour tunnel bbi": {"hans": "西区海底隧道转车站", "hant": "西區海底隧道轉車站"},
    "wong chuk hang hospital": {"hans": "黄竹坑医院", "hant": "黃竹坑醫院"},
}

# Peak Tram stops + route (English-only in GTFS)
PEAK_ZH = {
    "garden road peak tram terminal": {"hans": "花园道山顶缆车总站", "hant": "花園道山頂纜車總站"},
    "kennedy road station": {"hans": "坚尼地道站", "hant": "堅尼地道站"},
    "macdonnell road station": {"hans": "麦当劳道站", "hant": "麥當勞道站"},
    "may road station": {"hans": "梅道站", "hant": "梅道站"},
    "barker road station": {"hans": "白加道站", "hant": "白加道站"},
    "central (garden road) - the peak": {"hans": "中环（花园道）– 山顶", "hant": "中環（花園道）– 山頂"},
}

# Ferry stops + routes (English-only in GTFS)
FERRY_ZH = {
    "hong kong convention & exhibition centre landing (i.e. waterfront outside the golden bauhinia square)": {"hans": "会展中心码头（金紫荆广场外海滨）", "hant": "會展中心碼頭（金紫荊廣場外海濱）"},
    "star ferry pier at salisbury road": {"hans": "天星码头（梳士巴利道）", "hant": "天星碼頭（梳士巴利道）"},
    "tsim sha tsui landing no.1 (i.e. waterfront outside the avenue of stars in tsim sha tsui east)": {"hans": "尖沙咀1号码头（星光大道外海滨）", "hant": "尖沙咀1號碼頭（星光大道外海濱）"},
    "wan chai ferry pier at hung hing road": {"hans": "湾仔码头（鸿兴道）", "hant": "灣仔碼頭（鴻興道）"},
    "central / wan chai - tsim sha tsui east": {"hans": "中环 / 湾仔 – 尖沙咀东", "hant": "中環 / 灣仔 – 尖沙咀東"},
    "tsim sha tsui - wan chai": {"hans": "尖沙咀 – 湾仔", "hant": "尖沙咀 – 灣仔"},
}

# Traditional -> Simplified char map (reverse of geocoding._S2T, trimmed to names)
_T2S = str.maketrans({
    "環": "环", "銅": "铜", "鑼": "锣", "灣": "湾", "門": "门", "龍": "龙",
    "車": "车", "東": "东", "鳳": "凤", "島": "岛", "廟": "庙", "會": "会",
    "觀": "观", "場": "场", "廣": "广", "園": "园", "鐵": "铁", "電": "电",
    "馬": "马", "魚": "鱼", "漁": "渔", "長": "长", "頭": "头", "樂": "乐",
    "灘": "滩", "鐘": "钟", "銀": "银", "線": "线", "運": "运", "動": "动",
    "學": "学", "館": "馆", "藝": "艺", "術": "术", "醫": "医", "橋": "桥",
    "樓": "楼", "閣": "阁", "嶼": "屿", "鎮": "镇", "邊": "边", "遠": "远",
    "後": "后", "發": "发", "達": "达", "頂": "顶", "蘭": "兰", "濱": "滨",
    "荊": "荆", "昇": "升", "翠": "翠", "藍": "蓝", "黃": "黄", "紅": "红",
    "綠": "绿", "銀": "银", "錦": "锦", "荃": "荃", "堅": "坚", "陸": "陆",
    "澳": "澳", "維": "维", "號": "号", "鐘": "钟", "樂": "乐",
})


def to_hans(s):
    return (s or "").translate(_T2S)


def _load_stop_map():
    """English name -> traditional Chinese name, from MTR stations + attractions."""
    m = {}
    for path, en_col in (
        (os.path.join(ROOT, "data", "mtr", "stations.csv"), "name_en"),
        (os.path.join(ROOT, "data", "attractions.csv"), "name_en"),
    ):
        if not os.path.exists(path):
            continue
        try:
            df = pd.read_csv(path)
        except Exception:
            continue
        cols = {c.lower(): c for c in df.columns}
        if en_col not in df.columns and en_col.lower() in cols:
            en_col = cols[en_col.lower()]
        zh_col = None
        for cand in ("name_zh", "name_hant", "zh", "name_tc"):
            if cand in df.columns:
                zh_col = cand
                break
            if cand.lower() in cols:
                zh_col = cols[cand.lower()]
                break
        if zh_col is None:
            continue
        for _, row in df.iterrows():
            en = row.get(en_col)
            zh = row.get(zh_col)
            if isinstance(en, str) and isinstance(zh, str) and en.strip() and zh.strip():
                m.setdefault(en.strip().lower(), zh.strip())
    return m


_STOP_MAP = None


def stop_map():
    global _STOP_MAP
    if _STOP_MAP is None:
        _STOP_MAP = _load_stop_map()
    return _STOP_MAP


def line_name(code, lang):
    """Return the full line name for an MTR line code in the given language."""
    if not code:
        return code
    key = code.strip().upper()
    entry = MTR_LINES.get(key)
    if entry:
        return entry.get(lang) or entry.get("en") or code
    lower = code.strip().lower()
    for table in (PEAK_ZH, FERRY_ZH):
        entry = table.get(lower)
        if entry and lang != "en":
            return entry.get("hans") if lang == "zh_Hans" else entry.get("hant")
    return code


def stop_name(name, lang):
    """Localize a stop/station name. lang: 'en' | 'zh_Hans' | 'zh_Hant'."""
    if not name or lang == "en":
        return name
    key = name.strip().lower()
    for table in (BUS_ZH, PEAK_ZH, FERRY_ZH):
        entry = table.get(key)
        if entry:
            return entry.get("hans") if lang == "zh_Hans" else entry.get("hant")
    zh = POI_ZH.get(key) or stop_map().get(key)
    if not zh:
        return name
    return to_hans(zh) if lang == "zh_Hans" else zh
