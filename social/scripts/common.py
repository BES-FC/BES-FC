# Shared helpers for the BES FC social posting pipeline: config, time, teams, badges.
import base64, datetime, json, os, re
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
SOCIAL = os.path.dirname(HERE)
REPO = os.path.dirname(SOCIAL)
BESFC = os.path.join(REPO, "besfc")

LEAGUE_COLOURS = {"MLS": "#0a72e8", "Premier League": "#7b2ff7", "La Liga": "#ff6a00",
                  "Bundesliga": "#e30613", "Serie A": "#0090d0"}
FINISHED = {"FT", "AET", "PEN", "AP", "Match Finished", "FT_PEN", "AOT"}
LIVE = {"1H", "2H", "HT", "ET", "BT", "P", "LIVE", "INT"}

# Shorter names for slides; anything not listed keeps its full name (minus a trailing FC/AFC).
SHORT = {"Manchester United": "Man United", "Manchester City": "Man City", "Tottenham Hotspur": "Tottenham",
         "Wolverhampton Wanderers": "Wolves", "Brighton and Hove Albion": "Brighton", "Nottingham Forest": "Nott'm Forest",
         "West Ham United": "West Ham", "Newcastle United": "Newcastle", "Sheffield United": "Sheffield Utd",
         "Borussia Mönchengladbach": "M'gladbach", "Borussia Monchengladbach": "M'gladbach", "Bayer Leverkusen": "Leverkusen",
         "Borussia Dortmund": "Dortmund", "Eintracht Frankfurt": "Frankfurt", "TSG Hoffenheim": "Hoffenheim",
         "1899 Hoffenheim": "Hoffenheim", "VfL Wolfsburg": "Wolfsburg", "VfB Stuttgart": "Stuttgart",
         "SC Freiburg": "Freiburg", "FC Augsburg": "Augsburg", "1. FC Union Berlin": "Union Berlin",
         "1. FC Heidenheim": "Heidenheim", "1. FC Köln": "Köln", "1. FSV Mainz 05": "Mainz", "FSV Mainz 05": "Mainz",
         "Atlético Madrid": "Atlético", "Athletic Bilbao": "Athletic Club", "Real Sociedad": "Real Sociedad",
         "Deportivo Alavés": "Alavés", "Deportivo de A Coruña": "Deportivo", "Deportivo La Coruña": "Deportivo", "Rayo Vallecano": "Rayo", "Inter Milan": "Inter", "AC Milan": "Milan",
         "New England Revolution": "New England", "Vancouver Whitecaps": "Vancouver", "St. Louis City SC": "St. Louis City",
         "Los Angeles FC": "LAFC", "New York Red Bulls": "NY Red Bulls", "New York City FC": "NYCFC",
         "Sporting Kansas City": "Sporting KC", "Philadelphia Union": "Philadelphia", "Columbus Crew": "Columbus"}


def load_config():
    cfg = json.load(open(os.path.join(SOCIAL, "config.json")))
    env_mode = (os.environ.get("SOCIAL_MODE") or "").strip().lower()
    if env_mode in ("preview", "draft", "schedule"):
        cfg["mode"] = env_mode
    if cfg.get("mode") not in ("preview", "draft", "schedule"):
        cfg["mode"] = "preview"
    return cfg


def now_utc():
    fake = os.environ.get("SOCIAL_NOW")  # for testing: pretend it is this UTC time
    if fake:
        return datetime.datetime.fromisoformat(fake.replace("Z", "+00:00")).astimezone(datetime.timezone.utc)
    return datetime.datetime.now(datetime.timezone.utc)


def event_time(e):
    ts = e.get("strTimestamp")
    if ts:
        try:
            t = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
            return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            pass
    if e.get("dateEvent"):
        tm = e.get("strTime") or "00:00:00"
        try:
            return datetime.datetime.fromisoformat(e["dateEvent"] + "T" + tm[:8]).replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            return None
    return None


def local(t, cfg):
    return t.astimezone(ZoneInfo(cfg.get("timezone", "America/Toronto")))


def day_label(t):  # "Sat 13 Dec"
    return t.strftime("%a ") + str(t.day) + t.strftime(" %b")


def time_label(t):  # "3:30 PM" -> "3:30pm"
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d}" + ("pm" if t.hour >= 12 else "am")


def date_span(times):
    times = sorted(times)
    a, b = day_label(times[0]), day_label(times[-1])
    if a == b:
        return a
    if times[0].month == times[-1].month:
        return f"{times[0].strftime('%a')} {times[0].day} to {b}"
    return f"{a} to {b}"


def short_name(name):
    if not name:
        return ""
    if name in SHORT:
        return SHORT[name]
    return re.sub(r"\s+(FC|AFC|CF|SC)$", "", name).strip()


def load_teams():
    try:
        return json.load(open(os.path.join(BESFC, "teams.json")))
    except Exception:
        return {}


_badge_cache = {}


def badge_uri(team_id):
    """Local badge PNG as a data URI, or None."""
    if not team_id:
        return None
    if team_id in _badge_cache:
        return _badge_cache[team_id]
    f = os.path.join(BESFC, "badges", f"{team_id}.png")
    uri = None
    if os.path.exists(f):
        uri = "data:image/png;base64," + base64.b64encode(open(f, "rb").read()).decode()
    _badge_cache[team_id] = uri
    return uri


def team_by_name(teams):
    out = {}
    for tid, t in teams.items():
        n = t.get("strTeam")
        if n:
            out[n] = dict(t, idTeam=tid)
    return out


def file_uri(path):
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "woff2": "font/woff2"}[path.rsplit(".", 1)[1].lower()]
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()
