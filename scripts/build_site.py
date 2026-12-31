import os
import json
import re
import time
import unicodedata
import zoneinfo
import requests
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup

# ==========================================================
# 1. PATHS & CONFIGURATION
# ==========================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(ROOT_DIR, "data")
TEAMS_DIR = os.path.join(ROOT_DIR, "teams")
PLAYERS_DIR = os.path.join(ROOT_DIR, "players")

MASTER_PLAYERS_PATH = os.path.join(DATA_DIR, "player_master_data.json")
BOT_PLAYERS_PATH = os.path.join(DATA_DIR, "players.json")
STATE_PATH = os.path.join(DATA_DIR, "build_state.json")
SITEMAP_PATH = os.path.join(ROOT_DIR, "sitemap.xml")

DOMAIN = "https://nbastartingfive.com"
FIREBASE_DB_URL = "https://nbastartingfive-8b420-default-rtdb.firebaseio.com/"
GA_ID = "G-F4SLE2MPN2"

BBM_LINEUPS_URL = "https://basketballmonster.com/nbalineups.aspx"
BBM_NEWS_URL = "https://basketballmonster.com/playernews.aspx"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(TEAMS_DIR, exist_ok=True)
os.makedirs(PLAYERS_DIR, exist_ok=True)

NBA_TEAMS = {
    "ATL": {"name": "Hawks", "full_name": "Atlanta Hawks", "slug": "atlanta-hawks", "espn_id": "1", "primary": "#e03a3e", "secondary": "#c1d32f"},
    "BOS": {"name": "Celtics", "full_name": "Boston Celtics", "slug": "boston-celtics", "espn_id": "2", "primary": "#007A33", "secondary": "#ba9653"},
    "BKN": {"name": "Nets", "full_name": "Brooklyn Nets", "slug": "brooklyn-nets", "espn_id": "17", "primary": "#000000", "secondary": "#707271"},
    "CHA": {"name": "Hornets", "full_name": "Charlotte Hornets", "slug": "charlotte-hornets", "espn_id": "30", "primary": "#1d1160", "secondary": "#00788c"},
    "CHI": {"name": "Bulls", "full_name": "Chicago Bulls", "slug": "chicago-bulls", "espn_id": "4", "primary": "#ce1141", "secondary": "#000000"},
    "CLE": {"name": "Cavaliers", "full_name": "Cleveland Cavaliers", "slug": "cleveland-cavaliers", "espn_id": "5", "primary": "#860038", "secondary": "#041e42"},
    "DAL": {"name": "Mavericks", "full_name": "Dallas Mavericks", "slug": "dallas-mavericks", "espn_id": "6", "primary": "#00538c", "secondary": "#002b5e"},
    "DEN": {"name": "Nuggets", "full_name": "Denver Nuggets", "slug": "denver-nuggets", "espn_id": "7", "primary": "#0e2240", "secondary": "#fec524"},
    "DET": {"name": "Pistons", "full_name": "Detroit Pistons", "slug": "detroit-pistons", "espn_id": "8", "primary": "#c8102e", "secondary": "#1d42ba"},
    "GSW": {"name": "Warriors", "full_name": "Golden State Warriors", "slug": "golden-state-warriors", "espn_id": "9", "primary": "#1d428a", "secondary": "#ffc72c"},
    "HOU": {"name": "Rockets", "full_name": "Houston Rockets", "slug": "houston-rockets", "espn_id": "10", "primary": "#ce1141", "secondary": "#000000"},
    "IND": {"name": "Pacers", "full_name": "Indiana Pacers", "slug": "indiana-pacers", "espn_id": "11", "primary": "#002d62", "secondary": "#fdbb30"},
    "LAC": {"name": "Clippers", "full_name": "LA Clippers", "slug": "la-clippers", "espn_id": "12", "primary": "#c8102e", "secondary": "#1d428a"},
    "LAL": {"name": "Lakers", "full_name": "Los Angeles Lakers", "slug": "los-angeles-lakers", "espn_id": "13", "primary": "#552583", "secondary": "#fdb927"},
    "MEM": {"name": "Grizzlies", "full_name": "Memphis Grizzlies", "slug": "memphis-grizzlies", "espn_id": "29", "primary": "#5d76a9", "secondary": "#12173f"},
    "MIA": {"name": "Heat", "full_name": "Miami Heat", "slug": "miami-heat", "espn_id": "14", "primary": "#98002e", "secondary": "#f9a01b"},
    "MIL": {"name": "Bucks", "full_name": "Milwaukee Bucks", "slug": "milwaukee-bucks", "espn_id": "15", "primary": "#00471b", "secondary": "#eee1c6"},
    "MIN": {"name": "Timberwolves", "full_name": "Minnesota Timberwolves", "slug": "minnesota-timberwolves", "espn_id": "16", "primary": "#0c2340", "secondary": "#236192"},
    "NOP": {"name": "Pelicans", "full_name": "New Orleans Pelicans", "slug": "new-orleans-pelicans", "espn_id": "3", "primary": "#0c2340", "secondary": "#c8102e"},
    "NYK": {"name": "Knicks", "full_name": "New York Knicks", "slug": "new-york-knicks", "espn_id": "18", "primary": "#006bb6", "secondary": "#f58426"},
    "OKC": {"name": "Thunder", "full_name": "Oklahoma City Thunder", "slug": "oklahoma-city-thunder", "espn_id": "25", "primary": "#007ac1", "secondary": "#ef3b24"},
    "ORL": {"name": "Magic", "full_name": "Orlando Magic", "slug": "orlando-magic", "espn_id": "19", "primary": "#0077c0", "secondary": "#c4ced4"},
    "PHI": {"name": "76ers", "full_name": "Philadelphia 76ers", "slug": "philadelphia-76ers", "espn_id": "20", "primary": "#006bb6", "secondary": "#ed174c"},
    "PHX": {"name": "Suns", "full_name": "Phoenix Suns", "slug": "phoenix-suns", "espn_id": "21", "primary": "#1d1160", "secondary": "#e56020"},
    "POR": {"name": "Trail Blazers", "full_name": "Portland Trail Blazers", "slug": "portland-trail-blazers", "espn_id": "22", "primary": "#e03a3e", "secondary": "#000000"},
    "SAC": {"name": "Kings", "full_name": "Sacramento Kings", "slug": "sacramento-kings", "espn_id": "23", "primary": "#5a2d81", "secondary": "#63727a"},
    "SAS": {"name": "Spurs", "full_name": "San Antonio Spurs", "slug": "san-antonio-spurs", "espn_id": "24", "primary": "#000000", "secondary": "#c4ced4"},
    "TOR": {"name": "Raptors", "full_name": "Toronto Raptors", "slug": "toronto-raptors", "espn_id": "28", "primary": "#ce1141", "secondary": "#000000"},
    "UTA": {"name": "Jazz", "full_name": "Utah Jazz", "slug": "utah-jazz", "espn_id": "26", "primary": "#002b5c", "secondary": "#00471b"},
    "WAS": {"name": "Wizards", "full_name": "Washington Wizards", "slug": "washington-wizards", "espn_id": "27", "primary": "#002b5c", "secondary": "#e31837"},
}

TEAM_MAP = {
    "GS": "GSW", "GOLDEN STATE": "GSW", "GSW": "GSW", "WARRIORS": "GSW",
    "NO": "NOP", "NEW ORLEANS": "NOP", "NOP": "NOP", "NOH": "NOP", "NOR": "NOP", "PELICANS": "NOP",
    "NY": "NYK", "NEW YORK": "NYK", "NYK": "NYK", "KNICKS": "NYK",
    "SA": "SAS", "SAN ANTONIO": "SAS", "SAS": "SAS", "SPURS": "SAS",
    "PHO": "PHX", "PHOENIX": "PHX", "PHX": "PHX", "SUNS": "PHX",
    "UT": "UTA", "UTAH": "UTA", "UTA": "UTA", "JAZZ": "UTA",
    "WSH": "WAS", "WASHINGTON": "WAS", "WAS": "WAS", "WIZARDS": "WAS",
    "BKO": "BKN", "BROOKLYN": "BKN", "BKN": "BKN", "NETS": "BKN",
    "CHO": "CHA", "CHA": "CHA", "CHARLOTTE": "CHA", "HORNETS": "CHA",
    "ATLANTA": "ATL", "HAWKS": "ATL", "BOSTON": "BOS", "CELTICS": "BOS",
    "CHICAGO": "CHI", "BULLS": "CHI", "CLEVELAND": "CLE", "CAVALIERS": "CLE",
    "DALLAS": "DAL", "MAVERICKS": "DAL", "DENVER": "DEN", "NUGGETS": "DEN",
    "DETROIT": "DET", "PISTONS": "DET", "HOUSTON": "HOU", "ROCKETS": "HOU",
    "INDIANA": "IND", "PACERS": "IND", "LA CLIPPERS": "LAC", "CLIPPERS": "LAC",
    "LA LAKERS": "LAL", "LOS ANGELES LAKERS": "LAL", "LAKERS": "LAL",
    "MEMPHIS": "MEM", "GRIZZLIES": "MEM", "MIAMI": "MIA", "HEAT": "MIA",
    "MILWAUKEE": "MIL", "BUCKS": "MIL", "MINNESOTA": "MIN", "TIMBERWOLVES": "MIN",
    "OKLAHOMA CITY": "OKC", "THUNDER": "OKC", "ORLANDO": "ORL", "MAGIC": "ORL",
    "PHILADELPHIA": "PHI", "76ERS": "PHI", "PORTLAND": "POR", "TRAIL BLAZERS": "POR",
    "SACRAMENTO": "SAC", "KINGS": "SAC", "TORONTO": "TOR", "RAPTORS": "TOR",
}

POSITIONS = ["PG", "SG", "SF", "PF", "C"]

MINI_COURT_COORDS = [
    (50, 17),  # PG
    (25, 48),  # SG
    (75, 48),  # SF
    (27, 80),  # PF
    (73, 80),  # C
]

FULL_COURT_COORDS = [
    (50, 17),  # PG
    (19, 44),  # SG
    (81, 44),  # SF
    (33, 77),  # PF
    (67, 77),  # C
]

FALLBACK_SVG = (
    "data:image/svg+xml;utf8,"
    "<svg viewBox='0 0 24 24' fill='%23888888' xmlns='http://www.w3.org/2000/svg'>"
    "<path d='M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z'/>"
    "</svg>"
)

# ==========================================================
# 2. UTILITIES
# ==========================================================
def normalize_team(team_name):
    if not team_name:
        return ""
    clean = re.sub(r"[\r\n\t\xa0]", "", str(team_name)).strip().upper()
    clean = re.sub(r"^(VS\.?\s+|@\s+)", "", clean).strip()
    if clean in TEAM_MAP:
        return TEAM_MAP[clean]
    if clean in NBA_TEAMS:
        return clean
    for abbr, info in NBA_TEAMS.items():
        if info["full_name"].upper() == clean or info["name"].upper() == clean:
            return abbr
    return clean

def slugify(text):
    if not text:
        return "unknown"
    text = unicodedata.normalize("NFKD", str(text).lower()).encode("ascii", "ignore").decode("utf-8")
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s-]+", "-", text).strip("-")

def normalize_player_name(name):
    if not name:
        return ""
    name = unicodedata.normalize("NFKD", str(name).lower()).encode("ascii", "ignore").decode("utf-8")
    name = re.sub(r"[.,']", "", name).replace("-", " ")
    name = re.sub(r"\s+(jr|sr|ii|iii|iv)$", "", name).strip()
    return re.sub(r"\s+", " ", name)

def safe_float(val, default=0.0):
    try:
        return float(str(val).strip())
    except Exception:
        return default

def calculate_fpts(pts, reb, ast, blk, stl, to, threepm):
    fd = pts + (reb * 1.2) + (ast * 1.5) + (blk * 3.0) + (stl * 3.0) - to
    dk = pts + (threepm * 0.5) + (reb * 1.25) + (ast * 1.5) + (blk * 2.0) + (stl * 2.0) - (to * 0.5)
    doubles = sum(1 for x in (pts, reb, ast, blk, stl) if x >= 10)
    if doubles >= 3:
        dk += 3.0
    elif doubles == 2:
        dk += 1.5
    return round(fd, 1), round(dk, 1)

def load_json_safe(path, default=None):
    if default is None:
        default = {}
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def write_if_changed(file_path, new_content):
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                if f.read() == new_content:
                    return False
        except Exception:
            pass
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    return True

def get_nba_slate_datetime():
    ny_tz = zoneinfo.ZoneInfo("America/New_York")
    now = datetime.now(ny_tz)
    if now.hour < 4:
        now = now - timedelta(days=1)
    return now

def get_current_nba_season_year(dt):
    return dt.year + 1 if dt.month >= 10 else dt.year

# ==========================================================
# 3. ESPN SCOREBOARD & SMART GATES
# ==========================================================
def fetch_espn_scoreboard(espn_date_str):
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={espn_date_str}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=12)
        if res.status_code == 200:
            return res.json()
    except Exception as e:
        print(f"⚠️ ESPN Scoreboard Error ({espn_date_str}): {e}")
    return {"events": []}

def should_scrape_bbm(espn_events, existing_daily_data, now_est):
    if not espn_events:
        return False, "No NBA games scheduled today."

    existing_games = {g.get("id"): g for g in (existing_daily_data or {}).get("games", []) if g.get("id")}
    slate_date = get_nba_slate_datetime().strftime("%Y-%m-%d")

    missing_projections = False
    within_window_unverified = False

    for ev in espn_events:
        comp = (ev.get("competitions") or [{}])[0]
        competitors = comp.get("competitors") or []
        home_c = next((c for c in competitors if c.get("homeAway") == "home"), {})
        away_c = next((c for c in competitors if c.get("homeAway") == "away"), {})

        away_abbr = normalize_team((away_c.get("team") or {}).get("abbreviation", ""))
        home_abbr = normalize_team((home_c.get("team") or {}).get("abbreviation", ""))
        game_id = f"{away_abbr}-{home_abbr}-{slate_date}"
        state = ((ev.get("status") or {}).get("type") or {}).get("state", "pre")

        cached_game = existing_games.get(game_id) or {}
        cached_rosters = cached_game.get("rosters") or {}
        away_players = (cached_rosters.get(away_abbr) or {}).get("players") or []
        home_players = (cached_rosters.get(home_abbr) or {}).get("players") or []

        has_away_proj = len(away_players) >= 5 and away_players[0].get("name") != "Waiting for Lineup"
        has_home_proj = len(home_players) >= 5 and home_players[0].get("name") != "Waiting for Lineup"

        if not (has_away_proj and has_home_proj):
            missing_projections = True

        both_verified = (
            has_away_proj and all(p.get("verified") is True for p in away_players[:5])
            and has_home_proj and all(p.get("verified") is True for p in home_players[:5])
        )

        if state == "post" or both_verified:
            continue

        try:
            tip_utc = datetime.fromisoformat(ev["date"].replace("Z", "+00:00"))
            tip_est = tip_utc.astimezone(zoneinfo.ZoneInfo("America/New_York"))
            mins_to_tip = (tip_est - now_est).total_seconds() / 60.0
            if mins_to_tip <= 60:
                within_window_unverified = True
        except Exception:
            within_window_unverified = True

    if missing_projections:
        return True, "Missing projected lineups for today's slate."
    if within_window_unverified:
        return True, "At least one unverified game is within 60 minutes of tip-off."

    return False, "All projected lineups are filled and all unstarted games are > 60 mins away."

def should_update_season_stats(espn_events, state_data, today_str):
    if not os.path.exists(MASTER_PLAYERS_PATH):
        return True, "Initial build: player_master_data.json does not exist yet."

    if state_data.get("last_stats_date") == today_str:
        return False, f"Season stats already updated for {today_str}."

    if not espn_events:
        return True, "No games today — safe to run daily season stats sync."

    all_final = all(((ev.get("status") or {}).get("type") or {}).get("state") == "post" for ev in espn_events)
    if all_final:
        return True, "All games are final — running once-daily season stats sync."

    return False, "Games are still pending or in progress; waiting until all games finish."

# ==========================================================
# 4. BASKETBALL MONSTER SCRAPERS (STARTERS + NEWS)
# ==========================================================
def scrape_bbm_starters():
    print(f"📡 Scraping Basketball Monster lineups: {BBM_LINEUPS_URL}")
    try:
        res = requests.get(BBM_LINEUPS_URL, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")
        rows = soup.find_all("tr")
    except Exception as e:
        print(f"⚠️ BBM Lineups Error: {e}")
        return {}

    starters_map = {}
    for row in rows:
        cells = row.find_all(["td", "th"])
        cols_text = [c.get_text(strip=True) for c in cells]
        if not cols_text:
            continue

        is_header = False
        raw_away, raw_home = "", ""
        if len(cols_text) >= 3:
            if "@" in cols_text[2]:
                raw_away, raw_home = cols_text[1], cols_text[2]
                is_header = True
            elif "@" in cols_text[1]:
                raw_away, raw_home = cols_text[0], cols_text[1]
                is_header = True

        if is_header:
            t_away = normalize_team(raw_away.replace("@", ""))
            t_home = normalize_team(raw_home.replace("@", ""))
            if t_away not in starters_map:
                starters_map[t_away] = []
            if t_home not in starters_map:
                starters_map[t_home] = []
            continue

        if len(cols_text) >= 3 and cols_text[0] in POSITIONS and starters_map:
            active_teams = list(starters_map.keys())[-2:]
            if len(active_teams) < 2:
                continue
            tm_away, tm_home = active_teams[0], active_teams[1]

            def extract_player(cell, pos_label):
                link = cell.find("a", href=True)
                if link and "playerinfo.aspx" in link["href"]:
                    name = link.get_text(strip=True)
                    is_verified = "verified" in (cell.get("class") or [])
                    return {"pos": pos_label, "name": name, "verified": is_verified}
                return None

            if len(starters_map[tm_away]) < 5:
                p_info = extract_player(cells[1], cols_text[0])
                if p_info:
                    starters_map[tm_away].append(p_info)
            if len(starters_map[tm_home]) < 5:
                p_info = extract_player(cells[2], cols_text[0])
                if p_info:
                    starters_map[tm_home].append(p_info)

    print(f"✅ Scraped starters for {len(starters_map)} teams from BBM.")
    return starters_map

def scrape_bbm_player_news():
    print(f"📡 Scraping Basketball Monster player news: {BBM_NEWS_URL}")
    try:
        res = requests.get(BBM_NEWS_URL, headers=HEADERS, timeout=15)
        if res.status_code != 200:
            return []
        soup = BeautifulSoup(res.text, "html.parser")
    except Exception as e:
        print(f"⚠️ BBM News Error: {e}")
        return []

    extracted = []
    for item in soup.find_all("div", class_="q-su-item"):
        news_data = {}
        title_span = item.find("span", class_="q-title")
        if title_span and title_span.a:
            news_data["player_name"] = title_span.a.text.strip()
        else:
            continue

        info_spans = item.find_all("span", class_="q-player-info")
        if len(info_spans) >= 2:
            news_data["team"] = normalize_team(info_spans[0].text.strip())
            news_data["position"] = info_spans[1].text.strip()

        status_sq = item.find("span", class_="status-square")
        badge_val = status_sq.get_text(strip=True).upper() if status_sq else ""
        news_data["status_badge"] = badge_val

        status_div = item.find("div", class_="status-update-player-status")
        if status_div:
            raw_text = status_div.get_text(separator=" ", strip=True)
            clean_desc = raw_text.replace(badge_val, "").strip()
            clean_desc = re.sub(r"(high|medium|low|monster)\s+level", "", clean_desc, flags=re.IGNORECASE).strip()
            news_data["description"] = clean_desc.lstrip("- ").strip()

        time_div = item.find("div", class_="q-date")
        news_data["time_elapsed"] = time_div.text.strip() if time_div else "0m"
        news_data["local_timestamp"] = time.time()
        extracted.append(news_data)

    return extracted

# ==========================================================
# 5. ONCE-DAILY ESPN DEEP STATS SYNC (THREADED & CACHED)
# ==========================================================
def extract_stat_row(names, vals):
    mapped = dict(zip(names, vals))
    return {
        "gp": mapped.get("gamesPlayed", mapped.get("GP", "-")),
        "min": mapped.get("avgMinutes", mapped.get("MIN", "-")),
        "pts": mapped.get("avgPoints", mapped.get("PTS", "-")),
        "reb": mapped.get("avgRebounds", mapped.get("REB", "-")),
        "ast": mapped.get("avgAssists", mapped.get("AST", "-")),
        "stl": mapped.get("avgSteals", mapped.get("STL", "-")),
        "blk": mapped.get("avgBlocks", mapped.get("BLK", "-")),
        "fg_pct": mapped.get("fieldGoalPct", mapped.get("FG%", "-")),
        "tp_pct": mapped.get("threePointFieldGoalPct", mapped.get("3P%", "-")),
    }

def parse_splits_payload(s_json):
    names = s_json.get("names") or []
    home_split, away_split = {}, {}
    opp_splits = {}
    for cat in s_json.get("splitCategories") or []:
        c_name = (cat.get("name") or "").lower()
        for sp in cat.get("splits") or []:
            lbl = (sp.get("displayName") or sp.get("abbreviation") or "").strip()
            stats = sp.get("stats") or []
            if not stats or not names:
                continue
            row = extract_stat_row(names, stats)
            lbl_low = lbl.lower()
            if lbl_low == "home":
                home_split = row
            elif lbl_low in ("away", "road"):
                away_split = row
            elif "opponent" in c_name or lbl_low.startswith("vs") or lbl_low.startswith("@"):
                opp_abbr = normalize_team(lbl)
                if opp_abbr in NBA_TEAMS:
                    opp_splits[opp_abbr] = row
    return home_split, away_split, opp_splits

def aggregate_3yr_h2h(h2h_history, season_years):
    agg = {}
    for opp_abbr in NBA_TEAMS:
        total_gp = 0.0
        sums = {k: 0.0 for k in ("min", "pts", "reb", "ast", "stl", "blk", "fg_pct", "tp_pct")}
        for yr in season_years:
            yr_data = (h2h_history.get(str(yr)) or {}).get(opp_abbr)
            if not yr_data:
                continue
            gp = safe_float(yr_data.get("gp"), 0.0)
            if gp <= 0:
                continue
            total_gp += gp
            for k in sums:
                sums[k] += safe_float(yr_data.get(k), 0.0) * gp
        if total_gp > 0:
            agg[opp_abbr] = {
                "gp": str(int(round(total_gp))),
                "min": f"{sums['min'] / total_gp:.1f}",
                "pts": f"{sums['pts'] / total_gp:.1f}",
                "reb": f"{sums['reb'] / total_gp:.1f}",
                "ast": f"{sums['ast'] / total_gp:.1f}",
                "stl": f"{sums['stl'] / total_gp:.1f}",
                "blk": f"{sums['blk'] / total_gp:.1f}",
                "fg_pct": f"{sums['fg_pct'] / total_gp:.1f}",
                "tp_pct": f"{sums['tp_pct'] / total_gp:.1f}",
            }
    return agg

def fetch_single_player_deep(session, pid, base_info, existing_player, season_year):
    time.sleep(0.06)
    cur_season = existing_player.get("season") or {}
    last_season = existing_player.get("last_season") or {}
    home_split = existing_player.get("home_split") or {}
    away_split = existing_player.get("away_split") or {}
    h2h_history = dict(existing_player.get("h2h_history") or {})
    last10 = existing_player.get("last10") or []

    # 1. /stats -> Current Season & Last Season
    try:
        r = session.get(f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/stats", timeout=8)
        if r.status_code == 200:
            s_json = r.json()
            for cat in s_json.get("categories") or []:
                if (cat.get("name") or "").lower() == "averages":
                    names = cat.get("names") or []
                    rows = cat.get("statistics") or []
                    if rows:
                        cur_season = extract_stat_row(names, rows[-1].get("stats") or [])
                    if len(rows) >= 2:
                        last_season = extract_stat_row(names, rows[-2].get("stats") or [])
                    break
    except Exception:
        pass

    # 2. /splits -> Current Season Home/Away + Opponent, plus cached prior 2 seasons
    years_to_keep = [season_year, season_year - 1, season_year - 2]
    for yr in years_to_keep:
        yr_str = str(yr)
        if yr != season_year and yr_str in h2h_history:
            continue
        try:
            url = f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/splits"
            if yr != season_year:
                url += f"?season={yr}"
            r = session.get(url, timeout=8)
            if r.status_code == 200:
                h_sp, a_sp, opp_sp = parse_splits_payload(r.json())
                if yr == season_year:
                    if h_sp:
                        home_split = h_sp
                    if a_sp:
                        away_split = a_sp
                h2h_history[yr_str] = opp_sp
            elif yr != season_year:
                h2h_history[yr_str] = {}
        except Exception:
            pass

    h2h_history = {str(y): h2h_history.get(str(y), {}) for y in years_to_keep}
    h2h_3yr = aggregate_3yr_h2h(h2h_history, years_to_keep)

    # 3. /gamelog -> Last 10 Games with FD & DK Points
    try:
        r = session.get(f"https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{pid}/gamelog", timeout=8)
        if r.status_code == 200:
            g_json = r.json()
            names = g_json.get("names") or []
            events_meta = g_json.get("events") or {}
            parsed_logs = []
            for st in g_json.get("seasonTypes") or []:
                for cat in st.get("categories") or []:
                    for ev in cat.get("events") or []:
                        eid = str(ev.get("eventId", ""))
                        vals = ev.get("stats") or []
                        if not eid or not vals or not names:
                            continue
                        m = dict(zip(names, vals))
                        meta = events_meta.get(eid) or {}
                        raw_dt = meta.get("gameDate", "")
                        dt_short = raw_dt[5:10] if len(raw_dt) >= 10 else ""
                        opp = normalize_team((meta.get("opponent") or {}).get("abbreviation", ""))
                        ha = "@" if meta.get("atVs") == "@" else "vs"

                        pts = safe_float(m.get("points", m.get("PTS", 0)))
                        reb = safe_float(m.get("totalRebounds", m.get("REB", 0)))
                        ast = safe_float(m.get("assists", m.get("AST", 0)))
                        stl = safe_float(m.get("steals", m.get("STL", 0)))
                        blk = safe_float(m.get("blocks", m.get("BLK", 0)))
                        to = safe_float(m.get("turnovers", m.get("TO", 0)))
                        tp_str = str(m.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted", m.get("3PT", "0-0")))
                        threepm = safe_float(tp_str.split("-")[0], 0.0)
                        fd_pts, dk_pts = calculate_fpts(pts, reb, ast, blk, stl, to, threepm)

                        parsed_logs.append({
                            "date": dt_short,
                            "opp": f"{ha} {opp}".strip(),
                            "min": m.get("minutes", m.get("MIN", "0")),
                            "pts": int(pts),
                            "reb": int(reb),
                            "ast": int(ast),
                            "stl": int(stl),
                            "blk": int(blk),
                            "to": int(to),
                            "fg": m.get("fieldGoalsMade-fieldGoalsAttempted", m.get("FG", "0-0")),
                            "tp": tp_str,
                            "fd": fd_pts,
                            "dk": dk_pts,
                        })
            if parsed_logs:
                last10 = parsed_logs[:10]
    except Exception:
        pass

    base_info.update({
        "season": cur_season,
        "last_season": last_season,
        "home_split": home_split,
        "away_split": away_split,
        "h2h_history": h2h_history,
        "h2h_3yr": h2h_3yr,
        "last10": last10,
    })
    return pid, base_info

def sync_master_players(slate_dt):
    print("🔄 Running once-daily ESPN roster & deep stats sync (5 threads)...")
    master_data = load_json_safe(MASTER_PLAYERS_PATH, {})
    bot_players = load_json_safe(BOT_PLAYERS_PATH, {})
    season_year = get_current_nba_season_year(slate_dt)

    session = requests.Session()
    session.headers.update(HEADERS)

    roster_queue = []
    for abbr, t_info in NBA_TEAMS.items():
        espn_id = t_info["espn_id"]
        roster_url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{espn_id}/roster"
        try:
            res = session.get(roster_url, timeout=10)
            if res.status_code != 200:
                continue
            athletes = res.json().get("athletes") or []
        except Exception as e:
            print(f"⚠️ Roster fetch failed for {abbr}: {e}")
            continue

        for ath in athletes:
            pid = str(ath.get("id", ""))
            if not pid:
                continue
            full_name = ath.get("fullName") or ath.get("displayName") or "Unknown"
            pos = (ath.get("position") or {}).get("abbreviation", "G")
            jersey = str(ath.get("jersey", ""))
            headshot = (ath.get("headshot") or {}).get("href") or f"https://a.espncdn.com/i/headshots/nba/players/full/{pid}.png"
            p_slug = f"{slugify(full_name)}-{pid}"

            base_info = {
                "id": pid,
                "name": full_name,
                "slug": p_slug,
                "team_abbr": abbr,
                "team_name": t_info["full_name"],
                "team_slug": t_info["slug"],
                "pos": pos,
                "jersey": jersey,
                "photo": headshot,
            }
            bot_players[pid] = {
                "name": full_name,
                "short_name": ath.get("shortName", full_name),
                "team": abbr,
                "pos": pos,
                "jersey": jersey,
                "photo": headshot,
            }
            roster_queue.append((pid, base_info))

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [
            executor.submit(fetch_single_player_deep, session, pid, base_info, master_data.get(pid) or {}, season_year)
            for pid, base_info in roster_queue
        ]
        for fut in as_completed(futures):
            try:
                pid, updated = fut.result()
                master_data[pid] = updated
            except Exception as e:
                print(f"⚠️ Player sync error: {e}")

    save_json(MASTER_PLAYERS_PATH, master_data)
    save_json(BOT_PLAYERS_PATH, bot_players)
    print(f"✅ Synced {len(master_data)} NBA players with deep stats.")
    return master_data

# ==========================================================
# 6. BUILD DAILY JSON (COMPATIBLE WITH BOTS & GRAPHICS)
# ==========================================================
def build_daily_slate(today_str, espn_data, existing_daily, bbm_starters, bbm_news):
    ny_tz = zoneinfo.ZoneInfo("America/New_York")
    formatted_time = datetime.now(ny_tz).strftime("%b %d, %I:%M %p ET")

    existing_games = {g.get("id"): g for g in (existing_daily or {}).get("games", []) if g.get("id")}
    games_list = []

    for ev in espn_data.get("events") or []:
        comp = (ev.get("competitions") or [{}])[0]
        competitors = comp.get("competitors") or []
        home_c = next((c for c in competitors if c.get("homeAway") == "home"), {})
        away_c = next((c for c in competitors if c.get("homeAway") == "away"), {})

        away_abbr = normalize_team((away_c.get("team") or {}).get("abbreviation", ""))
        home_abbr = normalize_team((home_c.get("team") or {}).get("abbreviation", ""))
        if not away_abbr or not home_abbr:
            continue

        game_id = f"{away_abbr}-{home_abbr}-{today_str}"
        old_game = existing_games.get(game_id) or {}
        old_meta = old_game.get("meta") or {}

        try:
            dt_utc = datetime.fromisoformat(ev["date"].replace("Z", "+00:00"))
            dt_est = dt_utc.astimezone(ny_tz)
            game_time = dt_est.strftime("%I:%M %p ET").lstrip("0")
            iso_date = dt_est.isoformat()
            end_iso_date = (dt_est + timedelta(hours=2, minutes=30)).isoformat()
        except Exception:
            game_time = "TBD"
            iso_date = today_str
            end_iso_date = today_str

        fresh_spread, fresh_total = "TBD", "TBD"
        if comp.get("odds"):
            o0 = comp["odds"][0]
            fresh_spread = str(o0.get("details") or "TBD")
            fresh_total = str(o0.get("overUnder") or "TBD")

        spread_str = old_meta.get("spread", "TBD") if (fresh_spread == "TBD" and old_meta.get("spread", "TBD") != "TBD") else fresh_spread
        total_str = old_meta.get("total", "TBD") if (fresh_total == "TBD" and old_meta.get("total", "TBD") != "TBD") else fresh_total

        status_type = (ev.get("status") or {}).get("type") or {}
        venue_obj = comp.get("venue") or {}
        venue_addr = venue_obj.get("address") or {}
        venue_name = venue_obj.get("fullName", "NBA Arena")
        venue_city = venue_addr.get("city", "")
        venue_state = venue_addr.get("state", "")

        rosters = {}
        for abbr in [away_abbr, home_abbr]:
            if bbm_starters and abbr in bbm_starters and len(bbm_starters[abbr]) >= 5:
                players = bbm_starters[abbr][:5]
            else:
                players = ((old_game.get("rosters") or {}).get(abbr) or {}).get("players") or []

            if not players:
                players = [{"pos": p, "name": "Waiting for Lineup", "verified": False} for p in POSITIONS]

            is_official = len(players) >= 5 and all(p.get("verified") is True for p in players[:5])
            rosters[abbr] = {
                "logo": f"/logos/{abbr}.svg",
                "is_official": is_official,
                "players": players,
            }

        games_list.append({
            "id": game_id,
            "espn_id": str(ev.get("id", "")),
            "date": today_str,
            "iso_date": iso_date,
            "end_iso_date": end_iso_date,
            "teams": [away_abbr, home_abbr],
            "status_state": status_type.get("state", "pre"),
            "status_detail": status_type.get("shortDetail", game_time),
            "venue": venue_name,
            "venue_city": venue_city,
            "venue_state": venue_state,
            "meta": {"spread": spread_str, "total": total_str, "time": game_time},
            "rosters": rosters,
        })

    daily_payload = {
        "last_updated": formatted_time,
        "date": today_str,
        "player_news": bbm_news if bbm_news else (existing_daily or {}).get("player_news", []),
        "games": games_list,
    }
    save_json(os.path.join(DATA_DIR, f"{today_str}.json"), daily_payload)
    return daily_payload

# ==========================================================
# 7. SHARED HTML SHELL (NAVBAR, FOOTER, TRADING-CARD CSS)
# ==========================================================
def render_page_shell(title, description, canonical_url, body_html, schema_dict=None, extra_scripts=""):
    schema_html = ""
    if schema_dict:
        schema_html = f'<script type="application/ld+json">\n{json.dumps(schema_dict, indent=2)}\n</script>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){{dataLayer.push(arguments);}}
      gtag('js', new Date());
      gtag('config', '{GA_ID}');
    </script>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <meta name="description" content="{description}">
    <link rel="canonical" href="{canonical_url}">
    <link rel="icon" href="/favicon.ico" sizes="any">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Teko:wght@600&family=Oswald:wght@500;700&family=Montserrat:ital,wght@0,800;1,900&display=swap" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    {schema_html}
    <style>
        body {{ background-color: #f4f6f9; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; font-size: 14px; }}
        .header-brand {{ font-weight: 900; letter-spacing: -1px; font-size: 1.9rem; color: #fff; font-style: italic; text-shadow: 0 2px 4px rgba(0,0,0,0.5); }}
        .header-brand a {{ color: inherit; text-decoration: none; }}
        .header-brand span {{ background: linear-gradient(to bottom, #ff6b6b 0%, #dc3545 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; padding-right: 3px; display: inline-block; }}
        .lineup-card {{ background: #fff; border-radius: 10px; border: 1px solid #dee2e6; box-shadow: 0 2px 6px rgba(0,0,0,0.05); overflow: hidden; }}
        .status-official {{ background-color: #198754; color: #fff; }}
        .status-projected {{ background-color: #ffecb5; color: #212529; }}

        /* --- TRADING CARD REFRACTOR BACKGROUND --- */
        .card-bg-refractor {{
            background-color: var(--team-primary, #17408B);
            background-image:
                linear-gradient(135deg, rgba(255,255,255,0.35) 0%, transparent 42%, rgba(255,255,255,0.18) 52%, transparent 62%),
                radial-gradient(circle at 50% 42%, rgba(255,255,255,0.55) 0%, rgba(255,255,255,0.08) 50%, rgba(0,0,0,0.45) 100%),
                repeating-conic-gradient(from 0deg at 50% 55%, rgba(255,255,255,0.16) 0deg 12deg, transparent 12deg 24deg);
        }}

        /* --- MINI HALF-COURT (HOME PAGE CARDS) --- */
        .mini-court-wrap {{
            position: relative; width: 100%; height: 235px;
            background-color: #eacc98;
            background-image: repeating-linear-gradient(to right, rgba(0,0,0,0.04) 0px, rgba(0,0,0,0.04) 14px, rgba(255,255,255,0.04) 14px, rgba(255,255,255,0.04) 28px);
            overflow: hidden; border-bottom: 3px solid var(--team-primary, #17408B);
        }}
        .mini-court-lines {{ position: absolute; inset: 6px 6px 0 6px; border: 1.5px solid var(--team-primary, #17408B); border-bottom: none; border-radius: 4px 4px 0 0; pointer-events: none; }}
        .mini-paint {{ position: absolute; bottom: 0; left: 50%; transform: translateX(-50%); width: 36%; height: 42%; border: 1.5px solid var(--team-primary, #17408B); border-bottom: none; background: rgba(0,0,0,0.04); }}
        .mini-3pt {{ position: absolute; bottom: 0; left: 50%; transform: translateX(-50%); width: 86%; height: 68%; border: 1.5px solid var(--team-primary, #17408B); border-bottom: none; border-radius: 50% 50% 0 0; }}
        .mini-watermark {{ position: absolute; top: 46%; left: 50%; transform: translate(-50%, -50%); width: 58%; height: 58%; object-fit: contain; opacity: 0.22; filter: grayscale(40%); pointer-events: none; }}
        .mini-player-node {{ position: absolute; transform: translate(-50%, -50%); display: flex; flex-direction: column; align-items: center; text-decoration: none; z-index: 5; }}
        .mini-photo-wrap {{ position: relative; width: 54px; height: 54px; }}
        .mini-photo-ring {{ width: 54px; height: 54px; border-radius: 50%; border: 2px solid var(--team-secondary, #C9082A); overflow: hidden; box-shadow: 0 2px 6px rgba(0,0,0,0.4), inset 0 0 8px rgba(0,0,0,0.4); display: flex; justify-content: center; align-items: flex-start; }}
        .mini-photo-ring img {{ width: 135%; height: 135%; object-fit: cover; object-position: center 0px; filter: drop-shadow(0 2px 3px rgba(0,0,0,0.55)); }}
        .mini-pos-badge {{ position: absolute; top: -4px; left: -6px; background: var(--team-primary, #17408B); color: #fff; border: 1.5px solid var(--team-secondary, #C9082A); font-size: 0.48rem; font-weight: 800; width: 18px; height: 18px; border-radius: 50%; display: flex; align-items: center; justify-content: center; z-index: 6; }}
        .mini-num-badge {{ position: absolute; top: -4px; right: -6px; background: #fff; color: #111; border: 1.5px solid var(--team-secondary, #C9082A); font-size: 0.50rem; font-weight: 800; width: 18px; height: 18px; border-radius: 50%; display: flex; align-items: center; justify-content: center; z-index: 6; }}
        .mini-nameplate {{ margin-top: -5px; background: #fff; color: #111; font-size: 0.48rem; font-weight: 800; text-transform: uppercase; line-height: 1.1; text-align: center; padding: 2px 5px; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,0.3); white-space: nowrap; z-index: 7; }}

        /* --- FULL TACTICAL COURT CARD (TEAM LINEUP PAGE) --- */
        .full-court-card {{
            container-type: inline-size;
            width: 100%; max-width: 680px; aspect-ratio: 1 / 1;
            margin: 0 auto; position: relative; overflow: hidden;
            background-color: #eacc98;
            background-image: repeating-linear-gradient(to right, rgba(0,0,0,0.05) 0px, rgba(0,0,0,0.05) 4.6cqw, rgba(255,255,255,0.05) 4.6cqw, rgba(255,255,255,0.05) 9.2cqw);
            border-top: 1.4cqw solid var(--team-primary, #17408B);
            border-bottom: 1.4cqw solid var(--team-primary, #17408B);
            border-radius: 10px; box-shadow: 0 10px 30px rgba(0,0,0,0.18);
            display: flex; flex-direction: column; align-items: center; color: #111;
        }}
        .fc-glow {{ position: absolute; top: 0; left: 0; width: 100%; height: 32%; background: radial-gradient(ellipse at top, var(--team-primary, #17408B) 0%, transparent 70%); opacity: 0.15; z-index: 1; pointer-events: none; }}
        .fc-header {{ width: 100%; padding: 2.8cqw 4.6cqw 1cqw; display: flex; align-items: center; justify-content: space-between; position: relative; z-index: 10; }}
        .fc-starting-tag {{ font-family: 'Teko', sans-serif; font-size: 3.7cqw; text-transform: uppercase; letter-spacing: 0.25cqw; line-height: 1; }}
        .fc-team-title {{ font-family: 'Montserrat', sans-serif; font-weight: 900; font-style: italic; font-size: 6.8cqw; margin: 0; line-height: 0.92; text-transform: uppercase; color: var(--team-primary, #17408B); position: relative; z-index: 1; }}
        .fc-team-title::before {{ content: attr(data-text); position: absolute; left: 0; top: 0; z-index: -1; -webkit-text-stroke: 0.55cqw #fff; text-shadow: 0.35cqw 0.35cqw 0 var(--team-secondary, #C9082A); }}
        .fc-matchup {{ font-family: 'Oswald', sans-serif; font-size: 2.2cqw; color: #444; margin-top: 0.9cqw; text-transform: uppercase; letter-spacing: 0.18cqw; font-weight: 700; }}
        .fc-logo {{ width: 13cqw; height: 13cqw; object-fit: contain; filter: drop-shadow(0 0.8cqw 1.6cqw rgba(0,0,0,0.3)); }}
        .fc-court-scene {{ width: 100%; height: 78.5%; position: absolute; bottom: 0; display: flex; justify-content: center; align-items: flex-end; }}
        .fc-court {{ width: 89%; height: 94%; position: relative; border: 0.38cqw solid var(--team-primary, #17408B); border-bottom: none; border-radius: 1cqw 1cqw 0 0; box-shadow: inset 0 0 4cqw rgba(0,0,0,0.1); }}
        .fc-half-circle {{ position: absolute; top: 0; left: 50%; transform: translate(-50%, -50%); width: 26%; height: 31%; border: 0.38cqw solid var(--team-primary, #17408B); border-radius: 50%; }}
        .fc-3pt {{ position: absolute; bottom: 0; left: 50%; transform: translateX(-50%); width: 83%; height: 69%; border: 0.38cqw solid var(--team-primary, #17408B); border-bottom: none; border-radius: 50% 50% 0 0; clip-path: inset(0 0 10% 0); }}
        .fc-corner-l {{ position: absolute; bottom: 0; left: 8.3%; width: 0.38cqw; height: 10%; background: var(--team-primary, #17408B); }}
        .fc-corner-r {{ position: absolute; bottom: 0; right: 8.3%; width: 0.38cqw; height: 10%; background: var(--team-primary, #17408B); }}
        .fc-ft-circle {{ position: absolute; bottom: 43.7%; left: 50%; transform: translateX(-50%); width: 12.5%; height: 7.5%; border: 0.38cqw solid var(--team-primary, #17408B); border-bottom: none; border-radius: 50% 50% 0 0; }}
        .fc-paint {{ position: absolute; bottom: 0; left: 50%; transform: translateX(-50%); width: 33.3%; height: 43.7%; border: 0.38cqw solid var(--team-primary, #17408B); border-bottom: none; background: rgba(0,0,0,0.05); }}
        .fc-watermark {{ position: absolute; top: 45%; left: 50%; transform: translate(-50%, -50%); width: 52%; height: 52%; object-fit: contain; opacity: 0.32; filter: grayscale(50%) brightness(85%); pointer-events: none; }}
        .fc-player-node {{ position: absolute; transform: translate(-50%, -50%); display: flex; flex-direction: column; align-items: center; text-decoration: none; z-index: 10; transition: transform 0.15s ease; }}
        .fc-player-node:hover {{ transform: translate(-50%, -53%) scale(1.04); }}
        .fc-photo-wrap {{ position: relative; display: flex; justify-content: center; }}
        .fc-photo-ring {{ width: 17.5cqw; height: 17.5cqw; border-radius: 50%; border: 0.55cqw solid var(--team-secondary, #C9082A); overflow: hidden; box-shadow: 0 0.9cqw 2cqw rgba(0,0,0,0.4), inset 0 0 1.6cqw rgba(0,0,0,0.4); display: flex; justify-content: center; align-items: flex-start; }}
        .fc-photo-ring img {{ width: 115%; height: 115%; object-fit: cover; object-position: center 0.4cqw; filter: drop-shadow(0 0.4cqw 0.6cqw rgba(0,0,0,0.55)); }}
        .fc-pos-badge {{ position: absolute; top: -0.7cqw; left: -0.7cqw; width: 5.3cqw; height: 5.3cqw; border-radius: 50%; background: var(--team-primary, #17408B); color: #fff; border: 0.35cqw solid var(--team-secondary, #C9082A); display: flex; align-items: center; justify-content: center; font-family: 'Teko', sans-serif; font-size: 2.6cqw; font-weight: 700; z-index: 15; }}
        .fc-num-badge {{ position: absolute; top: -0.7cqw; right: -0.7cqw; width: 5.3cqw; height: 5.3cqw; border-radius: 50%; background: #fff; color: #111; border: 0.35cqw solid var(--team-secondary, #C9082A); display: flex; align-items: center; justify-content: center; font-family: 'Teko', sans-serif; font-size: 2.8cqw; font-weight: 700; z-index: 15; }}
        .fc-nameplate {{ margin-top: -2.2cqw; background: #fff; color: #111; padding: 0.7cqw 2cqw; border-radius: 0.7cqw; font-family: 'Montserrat', sans-serif; font-size: 2.1cqw; font-weight: 900; font-style: italic; text-transform: uppercase; white-space: nowrap; box-shadow: 0 0.4cqw 0.9cqw rgba(0,0,0,0.3); z-index: 14; }}
    </style>
</head>
<body>
<nav class="navbar shadow-sm py-3 mb-4" style="background-color: #212529;">
    <div class="container d-flex justify-content-between align-items-center flex-wrap">
        <div class="header-brand mb-0"><a href="/">NBA Starting <span>Five</span></a></div>
        <div class="d-flex gap-2">
            <a href="/" class="btn btn-sm btn-outline-light fw-bold">Today's Slate</a>
        </div>
    </div>
</nav>
<main class="container">
    {body_html}
</main>
<footer class="mt-5 py-4 bg-light border-top">
    <div class="container text-center">
        <p class="text-muted mb-1 fw-semibold" style="font-size: 0.85rem;">© {datetime.now().year} NBA Starting Five</p>
        <p class="text-muted mb-0" style="font-size: 0.72rem; max-width: 620px; margin: 0 auto;">
            NBA Starting Five is an independent sports information site and is not affiliated with or endorsed by the NBA or its teams.
        </p>
    </div>
</footer>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
{extra_scripts}
</body>
</html>"""

# ==========================================================
# 8. PLAYER MATCHER, SCHEMA BUILDER & COURT RENDERERS
# ==========================================================
def build_player_lookup(master_data):
    lookup = {}
    for pid, p in master_data.items():
        lookup[normalize_player_name(p.get("name", ""))] = p
    return lookup

def find_player_match(raw_name, team_abbr, player_lookup, master_data):
    norm = normalize_player_name(raw_name)
    if not norm:
        return None

    if norm in player_lookup:
        return player_lookup[norm]

    parts = norm.split()
    if len(parts) >= 2:
        first_init = parts[0][0]
        last_name = parts[-1]
        for p in master_data.values():
            if team_abbr and p.get("team_abbr") != team_abbr:
                continue
            p_parts = normalize_player_name(p.get("name", "")).split()
            if len(p_parts) >= 2 and p_parts[-1] == last_name and p_parts[0][0] == first_init:
                return p

    return None

def build_game_event_schema(g, player_lookup, master_data):
    away_abbr, home_abbr = g["teams"][0], g["teams"][1]
    away_info = NBA_TEAMS.get(away_abbr, {"full_name": away_abbr, "slug": away_abbr.lower()})
    home_info = NBA_TEAMS.get(home_abbr, {"full_name": home_abbr, "slug": home_abbr.lower()})

    def build_team_node(abbr, info):
        r_node = (g.get("rosters") or {}).get(abbr) or {}
        is_off = r_node.get("is_official", False)
        status_label = "Official" if is_off else "Projected"
        athletes = []
        for p in (r_node.get("players") or [])[:5]:
            p_name = p.get("name", "TBD")
            if p_name == "Waiting for Lineup":
                continue
            matched = find_player_match(p_name, abbr, player_lookup, master_data)
            ath_node = {"@type": "Person", "name": p_name}
            if matched:
                ath_node["url"] = f"{DOMAIN}/players/{matched['slug']}/"
            athletes.append(ath_node)

        return {
            "@type": "SportsTeam",
            "name": info["full_name"],
            "url": f"{DOMAIN}/teams/{info['slug']}/lineup/",
            "description": f"{status_label} Starting Lineup for {info['full_name']} ({g.get('date', '')})",
            "additionalProperty": {
                "@type": "PropertyValue",
                "name": "Lineup Status",
                "value": status_label,
            },
            "athlete": athletes,
        }, status_label

    away_node, away_status = build_team_node(away_abbr, away_info)
    home_node, home_status = build_team_node(home_abbr, home_info)

    address_obj = {
        "@type": "PostalAddress",
        "addressCountry": "CA" if home_abbr == "TOR" else "US",
    }
    if g.get("venue_city"):
        address_obj["addressLocality"] = g["venue_city"]
    if g.get("venue_state"):
        address_obj["addressRegion"] = g["venue_state"]

    return {
        "@type": "SportsEvent",
        "name": f"{away_info['full_name']} at {home_info['full_name']} Starting Lineups",
        "description": f"{away_status} {away_info['full_name']} starting 5 vs. {home_status} {home_info['full_name']} starting 5 on {g.get('date', '')}.",
        "startDate": g.get("iso_date", g.get("date", "")),
        "endDate": g.get("end_iso_date", g.get("iso_date", g.get("date", ""))),
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "eventStatus": "https://schema.org/EventScheduled",
        "image": [
            f"{DOMAIN}/x-social-share.png",
            f"{DOMAIN}/logos/{away_abbr}.svg",
            f"{DOMAIN}/logos/{home_abbr}.svg",
        ],
        "location": {
            "@type": "Place",
            "name": g.get("venue", "NBA Arena"),
            "address": address_obj,
        },
        "organizer": {
            "@type": "Organization",
            "name": "National Basketball Association (NBA)",
            "url": "https://www.nba.com",
        },
        "awayTeam": away_node,
        "homeTeam": home_node,
        "competitor": [away_node, home_node],
    }

def render_mini_court_html(team_abbr, players, is_official, player_lookup, master_data):
    t_info = NBA_TEAMS.get(team_abbr, {"primary": "#17408B", "secondary": "#C9082A"})
    primary = t_info["secondary"] if t_info["primary"].lower() == "#ffffff" else t_info["primary"]
    secondary = t_info["secondary"]

    badge_cls = "status-official" if is_official else "status-projected"
    badge_lbl = "✅ OFFICIAL" if is_official else "⚠️ PROJECTED"

    nodes_html = []
    for idx, p in enumerate(players[:5]):
        x, y = MINI_COURT_COORDS[idx]
        full_name = p.get("name", "TBD")
        pos = p.get("pos") or POSITIONS[idx]
        matched = find_player_match(full_name, team_abbr, player_lookup, master_data)

        short_lbl = "TBD" if full_name == "Waiting for Lineup" else full_name
        photo_url = matched.get("photo", FALLBACK_SVG) if matched else FALLBACK_SVG
        jersey = matched.get("jersey", "") if matched else ""
        num_html = f'<span class="mini-num-badge">{jersey}</span>' if jersey else ""
        href = f'/players/{matched["slug"]}/' if matched else "#"
        tag_open = f'<a href="{href}" class="mini-player-node" style="left:{x}%; top:{y}%;" title="{full_name}">' if matched else f'<div class="mini-player-node" style="left:{x}%; top:{y}%;" title="{full_name}">'
        tag_close = "</a>" if matched else "</div>"

        nodes_html.append(f"""
            {tag_open}
                <div class="mini-photo-wrap">
                    <span class="mini-pos-badge">{pos}</span>
                    {num_html}
                    <div class="mini-photo-ring card-bg-refractor">
                        <img src="{photo_url}" alt="{full_name}" loading="lazy" onerror="this.src='{FALLBACK_SVG}'">
                    </div>
                </div>
                <div class="mini-nameplate">{short_lbl}</div>
            {tag_close}""")

    return (
        f'<div class="text-center py-1 fw-bold border-bottom {badge_cls}" style="font-size:0.65rem;">{badge_lbl}</div>'
        f'<div class="mini-court-wrap" style="--team-primary:{primary}; --team-secondary:{secondary};">'
        f'  <div class="mini-court-lines"><div class="mini-3pt"></div><div class="mini-paint"></div></div>'
        f'  <img src="/logos/{team_abbr}.svg" class="mini-watermark" alt="" loading="lazy">'
        f'  {"".join(nodes_html)}'
        f'</div>'
    )

def render_full_court_card_html(team_abbr, players, is_official, matchup_text, player_lookup, master_data):
    t_info = NBA_TEAMS.get(team_abbr, {"name": team_abbr, "primary": "#17408B", "secondary": "#C9082A"})
    primary = t_info["secondary"] if t_info["primary"].lower() == "#ffffff" else t_info["primary"]
    secondary = t_info["secondary"]
    short_team = t_info["name"]

    tag_text = "STARTING 5" if is_official else "PROJECTED 5"
    tag_style = "color:#111; text-shadow: 1px 1px 0 rgba(255,255,255,0.5);" if is_official else "color:rgba(0,0,0,0.45);"

    nodes_html = []
    for idx, p in enumerate(players[:5]):
        x, y = FULL_COURT_COORDS[idx]
        full_name = p.get("name", "TBD")
        pos = p.get("pos") or POSITIONS[idx]
        matched = find_player_match(full_name, team_abbr, player_lookup, master_data)

        display_name = full_name if len(full_name) <= 18 else full_name[:16] + "..."
        photo_url = matched.get("photo", FALLBACK_SVG) if matched else FALLBACK_SVG
        jersey = matched.get("jersey", "") if matched else ""
        href = f'/players/{matched["slug"]}/' if matched else "#"

        tag_open = f'<a href="{href}" class="fc-player-node" style="left:{x}%; top:{y}%;" title="{full_name}">' if matched else f'<div class="fc-player-node" style="left:{x}%; top:{y}%;" title="{full_name}">'
        tag_close = "</a>" if matched else "</div>"
        num_html = f'<div class="fc-num-badge">{jersey}</div>' if jersey else ""

        nodes_html.append(f"""
            {tag_open}
                <div class="fc-photo-wrap">
                    <div class="fc-pos-badge">{pos}</div>
                    {num_html}
                    <div class="fc-photo-ring card-bg-refractor">
                        <img src="{photo_url}" alt="{full_name}" loading="lazy" onerror="this.src='{FALLBACK_SVG}'">
                    </div>
                </div>
                <div class="fc-nameplate">{display_name}</div>
            {tag_close}""")

    return f"""
    <div class="full-court-card" style="--team-primary:{primary}; --team-secondary:{secondary};">
        <div class="fc-glow"></div>
        <div class="fc-header">
            <div>
                <div class="fc-starting-tag" style="{tag_style}">{tag_text}</div>
                <div class="fc-team-title" data-text="{short_team}">{short_team}</div>
                <div class="fc-matchup">{matchup_text}</div>
            </div>
            <img class="fc-logo" src="/logos/{team_abbr}.svg" alt="{short_team}">
        </div>
        <div class="fc-court-scene">
            <div class="fc-court">
                <div class="fc-half-circle"></div>
                <div class="fc-3pt"></div>
                <div class="fc-corner-l"></div>
                <div class="fc-corner-r"></div>
                <div class="fc-ft-circle"></div>
                <div class="fc-paint"></div>
                <img class="fc-watermark" src="/logos/{team_abbr}.svg" alt="">
                {"".join(nodes_html)}
            </div>
        </div>
    </div>"""

# ==========================================================
# 9. STATIC HTML GENERATORS (HOME, TEAMS, LIVE, PLAYERS)
# ==========================================================
def generate_home_page(daily_data, player_lookup, master_data):
    games = daily_data.get("games") or []
    news = (daily_data.get("player_news") or [])[:15]

    cards_html = []
    for g in games:
        away_abbr, home_abbr = g["teams"][0], g["teams"][1]
        away_info = NBA_TEAMS.get(away_abbr, {"name": away_abbr, "slug": away_abbr.lower(), "primary": "#cccccc"})
        home_info = NBA_TEAMS.get(home_abbr, {"name": home_abbr, "slug": home_abbr.lower(), "primary": "#cccccc"})
        away_color = away_info.get("primary", "#cccccc")
        home_color = home_info.get("primary", "#cccccc")
        meta = g.get("meta") or {}

        away_r = (g.get("rosters") or {}).get(away_abbr) or {}
        home_r = (g.get("rosters") or {}).get(home_abbr) or {}

        cards_html.append(f"""
        <div class="col-12 col-md-6 col-lg-4 mb-3">
            <div class="lineup-card h-100" id="game-{g['id']}">
                <div class="p-2 border-bottom bg-light d-flex justify-content-between align-items-center">
                    <span class="badge bg-dark">{g.get('status_detail', meta.get('time', 'TBD'))}</span>
                    <span class="text-muted fw-bold text-uppercase" style="font-size:0.65rem;">{g.get('venue', '')}</span>
                </div>
                <div class="p-2 d-flex align-items-center justify-content-between text-center border-bottom" style="background: linear-gradient(90deg, {away_color}26 0%, {away_color}26 50%, {home_color}26 50%, {home_color}26 100%);">
                    <div style="width:32%;">
                        <a href="/teams/{away_info['slug']}/lineup/" class="text-decoration-none text-dark">
                            <img src="/logos/{away_abbr}.svg" style="width:42px; height:42px; object-fit:contain;" alt="{away_info['name']}">
                            <div class="fw-bold mt-1" style="font-size:0.78rem;">{away_info['name']}</div>
                        </a>
                    </div>
                    <div style="width:36%;">
                        <div class="badge bg-light text-dark border w-100 mb-1">{meta.get('spread', 'TBD')}</div>
                        <div class="badge bg-secondary w-100">O/U {meta.get('total', 'TBD')}</div>
                    </div>
                    <div style="width:32%;">
                        <a href="/teams/{home_info['slug']}/lineup/" class="text-decoration-none text-dark">
                            <img src="/logos/{home_abbr}.svg" style="width:42px; height:42px; object-fit:contain;" alt="{home_info['name']}">
                            <div class="fw-bold mt-1" style="font-size:0.78rem;">{home_info['name']}</div>
                        </a>
                    </div>
                </div>
                <div class="row g-0">
                    <div class="col-6 border-end">{render_mini_court_html(away_abbr, away_r.get('players', []), away_r.get('is_official', False), player_lookup, master_data)}</div>
                    <div class="col-6">{render_mini_court_html(home_abbr, home_r.get('players', []), home_r.get('is_official', False), player_lookup, master_data)}</div>
                </div>
                <div class="p-2 bg-light border-top d-flex justify-content-between">
                    <a href="/teams/{away_info['slug']}/live/" class="btn btn-sm btn-outline-success fw-bold" style="font-size:0.7rem;">🟢 {away_abbr} Live</a>
                    <a href="/teams/{home_info['slug']}/live/" class="btn btn-sm btn-outline-success fw-bold" style="font-size:0.7rem;">🟢 {home_abbr} Live</a>
                </div>
            </div>
        </div>""")

    if not cards_html:
        cards_html.append('<div class="col-12"><div class="alert alert-light border text-center py-4">No NBA games scheduled for today.</div></div>')

    news_html = "".join([
        f'<div class="py-2 border-bottom"><span class="badge bg-dark me-1">{n.get("team", "")}</span>'
        f'<span class="badge bg-danger me-1">{n.get("status_badge", "")}</span>'
        f'<strong>{n.get("player_name", "")}</strong> — {n.get("description", "")}</div>'
        for n in news
    ]) or '<div class="text-muted small py-2">No recent injury updates.</div>'

    body = f"""
    <div class="text-center mb-4">
        <h1 class="h4 fw-bold text-dark mb-1">NBA Starting Lineups &amp; Live Matchups ({daily_data.get('date')})</h1>
        <p class="text-muted mb-0" style="font-size:0.85rem;">Confirmed NBA starting 5s, real-time injury news, and live box scores. Updated {daily_data.get('last_updated')}.</p>
    </div>
    <div class="row">{"".join(cards_html)}</div>
    <div class="card shadow-sm border mt-4">
        <div class="card-header bg-dark text-white fw-bold">📰 Latest NBA Lineup &amp; Injury News</div>
        <div class="card-body py-2">{news_html}</div>
    </div>"""

    event_schemas = [build_game_event_schema(g, player_lookup, master_data) for g in games]
    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "name": "NBA Starting Five", "url": f"{DOMAIN}/"},
            *event_schemas,
        ],
    }
    html = render_page_shell(
        title="NBA Starting Five | Today's NBA Lineups, Injury News & Live Scores",
        description="Confirmed NBA starting lineups, real-time injury updates, odds, and live box scores for every NBA team.",
        canonical_url=f"{DOMAIN}/",
        body_html=body,
        schema_dict=schema,
    )
    write_if_changed(os.path.join(ROOT_DIR, "index.html"), html)

def generate_team_pages(daily_data, master_data, player_lookup):
    team_game_map = {}
    for g in daily_data.get("games") or []:
        for abbr in g.get("teams") or []:
            team_game_map[abbr] = g

    urls = []
    today_str = daily_data.get("date", "")

    for abbr, t_info in NBA_TEAMS.items():
        slug = t_info["slug"]
        full_name = t_info["full_name"]
        game = team_game_map.get(abbr)

        # 1. /teams/{slug}/index.html (Team Hub)
        team_players = [p for p in master_data.values() if p.get("team_abbr") == abbr]
        team_players.sort(key=lambda x: x.get("name", ""))
        roster_links = "".join([
            f'<a href="/players/{p["slug"]}/" class="list-group-item list-group-item-action d-flex justify-content-between align-items-center">'
            f'<span><strong>{p["name"]}</strong> <span class="text-muted small">({p["pos"]})</span></span>'
            f'<span class="badge bg-light text-dark border">#{p.get("jersey", "-")}</span></a>'
            for p in team_players
        ]) or '<div class="p-3 text-muted">Roster syncing...</div>'

        hub_body = f"""
        <div class="d-flex align-items-center gap-3 mb-4">
            <img src="/logos/{abbr}.svg" style="width:64px; height:64px; object-fit:contain;" alt="{full_name}">
            <div>
                <h1 class="h3 fw-bold mb-1">{full_name}</h1>
                <div class="d-flex gap-2">
                    <a href="/teams/{slug}/lineup/" class="btn btn-sm btn-primary fw-bold">📋 Starting Lineup</a>
                    <a href="/teams/{slug}/live/" class="btn btn-sm btn-success fw-bold">🟢 Live Game &amp; Box Score</a>
                </div>
            </div>
        </div>
        <div class="card shadow-sm"><div class="card-header bg-dark text-white fw-bold">Active Roster</div>
        <div class="list-group list-group-flush">{roster_links}</div></div>"""

        hub_url = f"{DOMAIN}/teams/{slug}/"
        hub_schema = {
            "@context": "https://schema.org",
            "@type": "SportsTeam",
            "name": full_name,
            "url": hub_url,
            "logo": f"{DOMAIN}/logos/{abbr}.svg",
        }
        write_if_changed(
            os.path.join(TEAMS_DIR, slug, "index.html"),
            render_page_shell(f"{full_name} Hub | Lineup, Roster & Live Scores", f"{full_name} starting lineup, active roster, and live game tracker.", hub_url, hub_body, schema_dict=hub_schema),
        )
        urls.append(hub_url)

        # 2. /teams/{slug}/lineup/index.html (Focused Tactical Court Card)
        if game:
            r_node = (game.get("rosters") or {}).get(abbr) or {}
            is_home = game["teams"][1] == abbr
            opp_abbr = game["teams"][0] if is_home else game["teams"][1]
            opp_short = NBA_TEAMS.get(opp_abbr, {}).get("name", opp_abbr)
            opp_full = NBA_TEAMS.get(opp_abbr, {}).get("full_name", opp_abbr)
            card_matchup = f"{'VS' if is_home else '@'} {opp_short}  |  {today_str}"
            matchup_note = f"{'vs' if is_home else '@'} {opp_full} • {game.get('meta', {}).get('time', 'TBD')} • {game.get('venue', '')}"
            lineup_block = render_full_court_card_html(
                abbr, r_node.get("players", []), r_node.get("is_official", False), card_matchup, player_lookup, master_data
            )
            schema = {"@context": "https://schema.org", **build_game_event_schema(game, player_lookup, master_data)}
        else:
            lineup_block = '<div class="lineup-card p-5 text-center text-muted fw-bold">No game scheduled for today. Check back on game day for the tactical starting 5.</div>'
            matchup_note = f"Off-Slate ({today_str})"
            schema = {
                "@context": "https://schema.org",
                "@type": "SportsTeam",
                "name": full_name,
                "url": f"{DOMAIN}/teams/{slug}/lineup/",
                "logo": f"{DOMAIN}/logos/{abbr}.svg",
                "description": f"{full_name} starting lineup and roster (Off-Slate {today_str}).",
            }

        lineup_body = f"""
        <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
            <div>
                <h1 class="h4 fw-bold mb-0">{full_name} Starting Lineup</h1>
                <div class="text-muted small">{matchup_note}</div>
            </div>
            <div class="d-flex gap-2">
                <a href="/teams/{slug}/" class="btn btn-sm btn-outline-secondary fw-bold">Team Hub</a>
                <a href="/teams/{slug}/live/" class="btn btn-sm btn-success fw-bold">🟢 Live Stats</a>
            </div>
        </div>
        <div class="mb-4">{lineup_block}</div>"""

        lineup_url = f"{DOMAIN}/teams/{slug}/lineup/"
        write_if_changed(
            os.path.join(TEAMS_DIR, slug, "lineup", "index.html"),
            render_page_shell(f"{full_name} Starting Lineup Today | NBA Starting Five", f"Confirmed and projected {full_name} starting 5 for {today_str}.", lineup_url, lineup_body, schema_dict=schema),
        )
        urls.append(lineup_url)

        # 3. /teams/{slug}/live/index.html (Firebase RTDB Hydrated)
        local_game_id = game["id"] if game else ""
        live_body = f"""
        <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
            <div class="d-flex align-items-center gap-3">
                <img src="/logos/{abbr}.svg" style="width:54px; height:54px; object-fit:contain;" alt="{full_name}">
                <div>
                    <h1 class="h4 fw-bold mb-0">{full_name} Live Stats &amp; Box Score</h1>
                    <div class="text-muted small" id="live-status-sub">{matchup_note}</div>
                </div>
            </div>
            <a href="/teams/{slug}/lineup/" class="btn btn-sm btn-outline-primary fw-bold">📋 Starting Lineup</a>
        </div>
        <div id="live-root" class="lineup-card p-4 text-center text-muted fw-bold">
            Connecting to live game stream...
        </div>"""

        live_scripts = f"""
        <script src="https://www.gstatic.com/firebasejs/8.10.1/firebase-app.js"></script>
        <script src="https://www.gstatic.com/firebasejs/8.10.1/firebase-database.js"></script>
        <script>
          const GAME_ID = "{local_game_id}";
          const TEAM_ABBR = "{abbr}";
          const SLATE_DATE = "{today_str}";
          const root = document.getElementById("live-root");

          function renderLiveBox(game) {{
            if (!game) {{
              root.innerHTML = '<div class="py-3 text-muted">No active live stats for this game yet. Check back at tip-off.</div>';
              return;
            }}

            // 1. Build Last 5 Plays from Firebase play_by_play.full_log
            const plays = (game.play_by_play && Array.isArray(game.play_by_play.full_log))
              ? game.play_by_play.full_log.slice(0, 5)
              : [];

            let pbpHtml = '';
            if (plays.length > 0) {{
              const playRows = plays.map((p, idx) => {{
                const bg = idx % 2 === 0 ? 'bg-light' : 'bg-white';
                const weight = (p.text && p.text.includes(' makes ')) ? 'fw-bold' : '';
                const qLabel = p.period ? (Number(p.period) > 4 ? `OT${{Number(p.period) - 4}}` : `${{p.period}}Q`) : '';
                return `
                  <div class="d-flex align-items-start px-3 py-1 border-bottom ${{bg}}" style="font-size: 0.78rem;">
                    <span class="fw-bold text-secondary me-2 text-end flex-shrink-0" style="width: 62px;">${{qLabel}} ${{p.time || ''}}</span>
                    <span class="text-dark text-start ${{weight}}" style="line-height: 1.3;">${{p.text || ''}}</span>
                  </div>`;
              }}).join('');

              pbpHtml = `
                <div class="border-bottom">
                  <div class="px-3 py-1 bg-secondary bg-opacity-10 border-bottom d-flex justify-content-between align-items-center">
                    <span class="fw-bold text-uppercase text-muted" style="font-size: 0.68rem;">⚡ Latest Plays</span>
                    <span class="text-muted" style="font-size: 0.65rem;">Last 5</span>
                  </div>
                  ${{playRows}}
                </div>`;
            }}

            // 2. Build Player Box Score Rows
            const players = (game.players && game.players[TEAM_ABBR]) ? Object.entries(game.players[TEAM_ABBR]) : [];
            const rows = players.map(([name, s]) => `
              <tr>
                <td class="text-start fw-bold">${{s.is_on_court ? '🟢 ' : ''}}${{name}}</td>
                <td>${{s.MIN ?? 0}}</td><td><strong>${{s.PTS ?? 0}}</strong></td>
                <td>${{s.REB ?? 0}}</td><td>${{s.AST ?? 0}}</td>
                <td>${{s.STL ?? 0}}</td><td>${{s.BLK ?? 0}}</td><td>${{s.TO ?? 0}}</td>
              </tr>`).join('');

            root.className = "lineup-card overflow-hidden";
            root.innerHTML = `
              <div class="p-3 bg-dark text-white d-flex justify-content-between align-items-center">
                <span class="fw-bold fs-5">Score: ${{game.away_score ?? 0}} - ${{game.home_score ?? 0}}</span>
                <span class="badge bg-success">${{game.clock || game.status}}</span>
              </div>
              ${{pbpHtml}}
              <div class="table-responsive">
                <table class="table table-sm table-striped text-center mb-0">
                  <thead class="table-light"><tr><th class="text-start">Player</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>TO</th></tr></thead>
                  <tbody>${{rows || '<tr><td colspan="8" class="py-3 text-muted">Waiting for box score...</td></tr>'}}</tbody>
                </table>
              </div>`;
          }}

          if (!GAME_ID) {{
            renderLiveBox(null);
          }} else {{
            firebase.initializeApp({{ databaseURL: "{FIREBASE_DB_URL}" }});
            firebase.database().ref("live_games/" + GAME_ID).on("value", async (snap) => {{
              const val = snap.val();
              if (val) {{
                renderLiveBox(val);
              }} else {{
                try {{
                  const res = await fetch(`/data/LIVE/live_${{SLATE_DATE}}.json?v=${{Date.now()}}`);
                  if (res.ok) {{
                    const arch = await res.json();
                    renderLiveBox(arch[GAME_ID] || null);
                    return;
                  }}
                }} catch (e) {{}}
                renderLiveBox(null);
              }}
            }});
          }}
        </script>"""

        live_url = f"{DOMAIN}/teams/{slug}/live/"
        write_if_changed(
            os.path.join(TEAMS_DIR, slug, "live", "index.html"),
            render_page_shell(f"{full_name} Live Box Score & Stats | NBA Starting Five", f"Real-time {full_name} live score, on-court tracker, and player box score.", live_url, live_body, schema_dict=schema, extra_scripts=live_scripts),
        )
        urls.append(live_url)

    return urls

def format_stat_tr(label, s):
    if not s or not any(s.get(k) not in (None, "", "-") for k in ("pts", "reb", "ast")):
        return f'<tr><td class="text-start fw-bold">{label}</td><td colspan="9" class="text-muted small">No data available</td></tr>'
    return (
        f'<tr>'
        f'<td class="text-start fw-bold">{label}</td>'
        f'<td>{s.get("gp", "-")}</td><td>{s.get("min", "-")}</td>'
        f'<td class="fw-bold">{s.get("pts", "-")}</td><td>{s.get("reb", "-")}</td><td>{s.get("ast", "-")}</td>'
        f'<td>{s.get("stl", "-")}</td><td>{s.get("blk", "-")}</td>'
        f'<td>{s.get("fg_pct", "-")}</td><td>{s.get("tp_pct", "-")}</td>'
        f'</tr>'
    )

def generate_player_pages(daily_data, master_data, player_lookup):
    team_game_map = {}
    starter_status_by_id = {}
    starter_status_by_name = {}

    for g in daily_data.get("games") or []:
        for abbr in g.get("teams") or []:
            team_game_map[abbr] = g
        for abbr, r_node in (g.get("rosters") or {}).items():
            for p in r_node.get("players") or []:
                info = {"verified": p.get("verified") is True, "game": g, "team": abbr}
                matched = find_player_match(p.get("name", ""), abbr, player_lookup, master_data)
                if matched:
                    starter_status_by_id[matched["id"]] = info
                starter_status_by_name[normalize_player_name(p.get("name", ""))] = info

    news_by_id = {}
    news_by_name = {}
    for n in daily_data.get("player_news") or []:
        raw_p = n.get("player_name", "")
        tm = n.get("team", "")
        matched = find_player_match(raw_p, tm, player_lookup, master_data)
        if matched and matched["id"] not in news_by_id:
            news_by_id[matched["id"]] = n
        k = normalize_player_name(raw_p)
        if k and k not in news_by_name:
            news_by_name[k] = n

    today_str = daily_data.get("date", "")
    urls = []

    for pid, p in master_data.items():
        slug = p.get("slug") or f"{slugify(p.get('name', 'player'))}-{pid}"
        name = p.get("name", "Unknown")
        norm_name = normalize_player_name(name)
        team_abbr = p.get("team_abbr", "")
        team_info = NBA_TEAMS.get(team_abbr, {"primary": "#17408B", "secondary": "#C9082A", "full_name": "NBA", "slug": ""})
        primary = team_info["secondary"] if team_info["primary"].lower() == "#ffffff" else team_info["primary"]
        secondary = team_info["secondary"]
        team_name = p.get("team_name", team_info["full_name"])
        team_slug = p.get("team_slug", team_info["slug"])

        game = team_game_map.get(team_abbr)
        st = starter_status_by_id.get(pid) or starter_status_by_name.get(norm_name)
        inj = news_by_id.get(pid) or news_by_name.get(norm_name) or {}
        inj_badge = (inj.get("status_badge") or "").upper()
        inj_desc = inj.get("description") or ""

        opp_abbr, opp_name, is_home, local_game_id = "", "", False, ""
        if game:
            local_game_id = game.get("id", "")
            is_home = game["teams"][1] == team_abbr
            opp_abbr = game["teams"][0] if is_home else game["teams"][1]
            opp_name = NBA_TEAMS.get(opp_abbr, {}).get("full_name", opp_abbr)
            matchup_phrase = f"{'against' if is_home else 'at'} the {opp_name} ({game.get('meta', {}).get('time', 'TBD')})"
        else:
            matchup_phrase = ""

        # Dynamic Blurb, Badge & Schema Status
        if inj_badge == "OUT":
            schema_status = "Out"
            badge = '<span class="badge bg-danger">❌ OUT</span>'
            blurb = f"<strong>{name}</strong> has been ruled <strong>OUT</strong> for today's game{(' ' + matchup_phrase) if matchup_phrase else ''}{(' (' + inj_desc + ')') if inj_desc else ''}."
        elif inj_badge == "D":
            schema_status = "Doubtful"
            badge = '<span class="badge bg-danger">⚠️ DOUBTFUL</span>'
            blurb = f"<strong>{name}</strong> is listed as <strong>DOUBTFUL</strong>{(' ' + matchup_phrase) if matchup_phrase else ''}{(' due to ' + inj_desc) if inj_desc else ''}."
        elif inj_badge == "Q":
            schema_status = "Questionable"
            badge = '<span class="badge bg-warning text-dark">❓ QUESTIONABLE</span>'
            blurb = f"<strong>{name}</strong> is listed as <strong>QUESTIONABLE</strong>{(' ' + matchup_phrase) if matchup_phrase else ''}{(' (' + inj_desc + ')') if inj_desc else ''}. Check back closer to tip-off for official confirmation."
        elif inj_badge == "P":
            schema_status = "Probable"
            badge = '<span class="badge bg-info text-dark">✅ PROBABLE</span>'
            blurb = f"<strong>{name}</strong> is listed as <strong>PROBABLE</strong> to play{(' ' + matchup_phrase) if matchup_phrase else ''}{(' (' + inj_desc + ')') if inj_desc else ''}."
        elif st and st["verified"]:
            schema_status = "Official Starter"
            badge = '<span class="badge bg-success">✅ CONFIRMED STARTER</span>'
            blurb = f"<strong>{name}</strong> is <strong>IN</strong> and confirmed in the starting lineup for the {team_name} {matchup_phrase}."
        elif st:
            schema_status = "Projected Starter"
            badge = '<span class="badge bg-warning text-dark">⚠️ PROJECTED STARTER</span>'
            blurb = f"<strong>{name}</strong> is currently <strong>PROJECTED</strong> to start for the {team_name} {matchup_phrase}."
        elif game:
            schema_status = "Bench / Rotation"
            badge = '<span class="badge bg-secondary">ROTATION / BENCH</span>'
            blurb = f"<strong>{name}</strong> is not projected to start for the {team_name} {matchup_phrase}, and is expected to come off the bench."
        else:
            schema_status = "Off-Slate"
            badge = '<span class="badge bg-secondary">OFF-SLATE</span>'
            blurb = f"The {team_name} do not have a game scheduled for {today_str}. Review {name}'s season averages and recent form below."

        cur_s = p.get("season") or {}
        last_s = p.get("last_season") or {}
        home_s = p.get("home_split") or {}
        away_s = p.get("away_split") or {}
        h2h_map = p.get("h2h_3yr") or {}

        split_rows = [
            format_stat_tr("Current Season", cur_s),
            format_stat_tr("Last Season", last_s),
        ]
        if game:
            split_rows.append(format_stat_tr("Home Splits (Today)" if is_home else "Away Splits (Today)", home_s if is_home else away_s))
            split_rows.append(format_stat_tr(f"vs. {opp_abbr} (Last 3 Seasons)", h2h_map.get(opp_abbr) or {}))
        else:
            split_rows.append(format_stat_tr("Home Splits", home_s))
            split_rows.append(format_stat_tr("Away Splits", away_s))

        last10 = p.get("last10") or []
        l10_rows = "".join([
            f'<tr>'
            f'<td>{g_row.get("date", "")}</td><td class="fw-bold">{g_row.get("opp", "")}</td>'
            f'<td>{g_row.get("min", "0")}</td><td class="fw-bold">{g_row.get("pts", 0)}</td>'
            f'<td>{g_row.get("reb", 0)}</td><td>{g_row.get("ast", 0)}</td>'
            f'<td>{g_row.get("stl", 0)}</td><td>{g_row.get("blk", 0)}</td><td>{g_row.get("to", 0)}</td>'
            f'<td>{g_row.get("fg", "-")}</td><td>{g_row.get("tp", "-")}</td>'
            f'<td class="fw-bold text-primary">{g_row.get("fd", 0)}</td>'
            f'<td class="fw-bold text-success">{g_row.get("dk", 0)}</td>'
            f'</tr>'
            for g_row in last10
        ]) or '<tr><td colspan="13" class="text-muted py-3">No recent game logs available.</td></tr>'

        body = f"""
        <div class="lineup-card p-4 mb-4" style="--team-primary:{primary}; --team-secondary:{secondary};">
            <div class="d-flex align-items-center flex-wrap gap-3 mb-3">
                <div class="card-bg-refractor d-flex justify-content-center align-items-start" style="width:96px; height:96px; border-radius:50%; border:3px solid var(--team-secondary); overflow:hidden; box-shadow:0 4px 12px rgba(0,0,0,0.25);">
                    <img src="{p.get('photo', FALLBACK_SVG)}" style="width:120%; height:120%; object-fit:cover; filter:drop-shadow(0 2px 4px rgba(0,0,0,0.5));" alt="{name}" onerror="this.src='{FALLBACK_SVG}'">
                </div>
                <div>
                    <h1 class="h3 fw-bold mb-1">{name}</h1>
                    <div class="text-muted mb-2">{p.get('pos', '')} • #{p.get('jersey', '-')} • <a href="/teams/{team_slug}/lineup/" class="text-decoration-none fw-bold">{team_name}</a></div>
                    {badge}
                </div>
            </div>
            <div class="alert alert-light border mb-0" style="font-size:0.9rem;">{blurb}</div>
        </div>

        <div id="player-live-card" class="lineup-card mb-4 d-none">
            <div class="p-2 px-3 bg-dark text-white d-flex justify-content-between align-items-center">
                <span class="fw-bold">🟢 Live Game Stats</span>
                <span id="player-live-clock" class="badge bg-success">LIVE</span>
            </div>
            <div id="player-live-body" class="p-3"></div>
        </div>

        <div class="lineup-card mb-4">
            <div class="card-header bg-dark text-white fw-bold px-3 py-2">📊 Season, Home/Away &amp; 3-Year H2H Splits</div>
            <div class="table-responsive">
                <table class="table table-sm table-striped text-center mb-0">
                    <thead class="table-light">
                        <tr><th class="text-start">Split</th><th>GP</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>FG%</th><th>3P%</th></tr>
                    </thead>
                    <tbody>{"".join(split_rows)}</tbody>
                </table>
            </div>
        </div>

        <div class="lineup-card mb-4">
            <div class="card-header bg-dark text-white fw-bold px-3 py-2">🔥 Last 10 Games (with FD &amp; DK Fantasy Points)</div>
            <div class="table-responsive">
                <table class="table table-sm table-striped text-center mb-0">
                    <thead class="table-light">
                        <tr><th>Date</th><th>Opp</th><th>MIN</th><th>PTS</th><th>REB</th><th>AST</th><th>STL</th><th>BLK</th><th>TO</th><th>FG</th><th>3PT</th><th class="text-primary">FD</th><th class="text-success">DK</th></tr>
                    </thead>
                    <tbody>{l10_rows}</tbody>
                </table>
            </div>
        </div>"""

        safe_js_name = name.replace('"', '\\"')
        live_scripts = f"""
        <script src="https://www.gstatic.com/firebasejs/8.10.1/firebase-app.js"></script>
        <script src="https://www.gstatic.com/firebasejs/8.10.1/firebase-database.js"></script>
        <script>
          const P_GAME_ID = "{local_game_id}";
          const P_TEAM = "{team_abbr}";
          const P_NAME = "{safe_js_name}".toLowerCase().replace(/[.,']/g, '');
          const P_DATE = "{today_str}";

          function renderPlayerLive(game) {{
            if (!game || !game.players || !game.players[P_TEAM]) return;
            const entries = Object.entries(game.players[P_TEAM]);
            const match = entries.find(([k]) => k.toLowerCase().replace(/[.,']/g, '') === P_NAME);
            if (!match) return;
            const s = match[1];
            document.getElementById("player-live-card").classList.remove("d-none");
            document.getElementById("player-live-clock").textContent = `${{game.clock || game.status}} • ${{game.away_score ?? 0}}-${{game.home_score ?? 0}}`;
            const onCourt = s.is_on_court && game.status === 'in' ? '<span class="badge bg-success mb-2">🟢 ON COURT</span>' : '';
            document.getElementById("player-live-body").innerHTML = `
              ${{onCourt}}
              <div class="row text-center g-2">
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-muted">MIN</div><strong>${{s.MIN ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-muted">PTS</div><strong>${{s.PTS ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-muted">REB</div><strong>${{s.REB ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-muted">AST</div><strong>${{s.AST ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-muted">STL</div><strong>${{s.STL ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-muted">BLK</div><strong>${{s.BLK ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-primary">FD</div><strong class="text-primary">${{s.fd_pts ?? 0}}</strong></div></div>
                <div class="col-3 col-md"><div class="p-2 bg-light rounded"><div class="small text-success">DK</div><strong class="text-success">${{s.dk_pts ?? 0}}</strong></div></div>
              </div>`;
          }}

          if (P_GAME_ID) {{
            firebase.initializeApp({{ databaseURL: "{FIREBASE_DB_URL}" }});
            firebase.database().ref("live_games/" + P_GAME_ID).on("value", async (snap) => {{
              const val = snap.val();
              if (val) {{
                renderPlayerLive(val);
              }} else {{
                try {{
                  const res = await fetch(`/data/LIVE/live_${{P_DATE}}.json?v=${{Date.now()}}`);
                  if (res.ok) {{
                    const arch = await res.json();
                    renderPlayerLive(arch[P_GAME_ID] || null);
                  }}
                }} catch (e) {{}}
              }}
            }});
          }}
        </script>"""

        p_url = f"{DOMAIN}/players/{slug}/"
        clean_blurb = re.sub(r"<[^>]+>", "", blurb)
        schema = {
            "@context": "https://schema.org",
            "@type": "Athlete",
            "name": name,
            "url": p_url,
            "image": p.get("photo", ""),
            "description": clean_blurb,
            "memberOf": {"@type": "SportsTeam", "name": team_name, "url": f"{DOMAIN}/teams/{team_slug}/lineup/"},
            "additionalProperty": {
                "@type": "PropertyValue",
                "name": "Lineup Status",
                "value": schema_status,
            },
        }
        write_if_changed(
            os.path.join(PLAYERS_DIR, slug, "index.html"),
            render_page_shell(
                f"Is {name} Starting Today? | {team_name} Lineup, Splits & Last 10 Games",
                f"Real-time starting lineup status, injury updates, 3-year H2H splits, and last 10 game logs for {name} ({team_name}).",
                p_url,
                body,
                schema_dict=schema,
                extra_scripts=live_scripts,
            ),
        )
        urls.append(p_url)

    return urls

def generate_sitemap(all_urls):
    today_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in sorted(set(all_urls)):
        u = ET.SubElement(root, "url")
        ET.SubElement(u, "loc").text = url
        ET.SubElement(u, "lastmod").text = today_iso
    pretty = minidom.parseString(ET.tostring(root, "utf-8")).toprettyxml(indent="  ")
    write_if_changed(SITEMAP_PATH, "\n".join([l for l in pretty.splitlines() if l.strip()]))

# ==========================================================
# 10. MAIN ORCHESTRATOR
# ==========================================================
def main():
    ny_tz = zoneinfo.ZoneInfo("America/New_York")
    now_est = datetime.now(ny_tz)
    slate_dt = get_nba_slate_datetime()
    today_str = slate_dt.strftime("%Y-%m-%d")
    espn_date_str = slate_dt.strftime("%Y%m%d")

    print(f"🏀 Building NBA Starting Five for {today_str}...")

    state_data = load_json_safe(STATE_PATH, {})
    existing_daily = load_json_safe(os.path.join(DATA_DIR, f"{today_str}.json"), {})
    espn_data = fetch_espn_scoreboard(espn_date_str)
    espn_events = espn_data.get("events") or []

    # GATE 1: Basketball Monster Lineups (Only within 60m of tip or if projections are missing)
    run_bbm, bbm_reason = should_scrape_bbm(espn_events, existing_daily, now_est)
    print(f"🔍 BBM Gate: {'RUN' if run_bbm else 'SKIP'} ({bbm_reason})")
    bbm_starters = scrape_bbm_starters() if run_bbm else {}
    bbm_news = scrape_bbm_player_news() if run_bbm else []

    # GATE 2: Deep Season Stats (Once daily after all games are final)
    run_stats, stats_reason = should_update_season_stats(espn_events, state_data, today_str)
    print(f"🔍 Stats Gate: {'RUN' if run_stats else 'SKIP'} ({stats_reason})")
    if run_stats:
        master_data = sync_master_players(slate_dt)
        state_data["last_stats_date"] = today_str
        save_json(STATE_PATH, state_data)
    else:
        master_data = load_json_safe(MASTER_PLAYERS_PATH, {})

    # Build Daily JSON & Static HTML
    daily_data = build_daily_slate(today_str, espn_data, existing_daily, bbm_starters, bbm_news)
    player_lookup = build_player_lookup(master_data)

    generate_home_page(daily_data, player_lookup, master_data)
    team_urls = generate_team_pages(daily_data, master_data, player_lookup)
    player_urls = generate_player_pages(daily_data, master_data, player_lookup)

    generate_sitemap([f"{DOMAIN}/"] + team_urls + player_urls)
    print(f"✅ Build Complete! ({len(team_urls)} team URLs, {len(player_urls)} player URLs)")

if __name__ == "__main__":
    main()
