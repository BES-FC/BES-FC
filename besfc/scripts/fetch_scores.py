# Usage: fetch_scores.py <out.json> [<previous scores.json>]
import json, time, urllib.request, datetime, sys, os
B="https://www.thesportsdb.com/api/v1/json/123/"
def get(q):
    for i in range(3):
        try:
            with urllib.request.urlopen(B+q, timeout=25) as r: return json.load(r)
        except Exception as e:
            time.sleep(5*(i+1))  # back off: the free key is rate-limited
    return {}
SOCCER=[("4328","Premier League"),("4335","La Liga"),("4331","Bundesliga"),("4332","Serie A")]
KEEP=["idEvent","idHomeTeam","idAwayTeam","dateEvent","strTime","strTimestamp","strHomeTeam","strAwayTeam","intHomeScore","intAwayScore","strStatus","strVenue","strHomeTeamBadge","strAwayTeamBadge","intRound"]
def slim(e): return {k:e.get(k) for k in KEEP}
out={"updated":datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),"leagues":[]}
def fetch_league(lid,name):
    past=(get(f"eventspastleague.php?id={lid}").get("events") or [])
    r=int(past[0]["intRound"]) if past else 1
    season=past[0]["strSeason"] if past else "2026-2027"
    evs={}
    for rr in (r, r+1):
        for e in (get(f"eventsround.php?id={lid}&r={rr}&s={season}").get("events") or []): evs[e["idEvent"]]=slim(e)
        time.sleep(2.2)
    table=[{"rank":t.get("intRank"),"team":t.get("strTeam"),"badge":t.get("strBadge"),"played":t.get("intPlayed"),"pts":t.get("intPoints"),"gd":t.get("intGoalDifference")} for t in (get(f"lookuptable.php?l={lid}&s={season}").get("table") or [])]
    return {"id":lid,"name":name,"season":season,"events":sorted(evs.values(),key=lambda e:(e["strTimestamp"] or "")),"table":table}
for lid,name in SOCCER:
    lg=fetch_league(lid,name)
    if not lg["events"]:  # empty usually means the free API rate-limited us: wait and try once more
        time.sleep(20); lg=fetch_league(lid,name)
    out["leagues"].append(lg)
    time.sleep(2.2)
today=datetime.date.today(); evs={}
for d in range(-7,8):
    day=(today+datetime.timedelta(days=d)).isoformat()
    for e in (get(f"eventsday.php?d={day}&l=4346").get("events") or []): evs[e["idEvent"]]=slim(e)
    time.sleep(2.2)
out["leagues"].insert(0,{"id":"4346","name":"MLS","season":"2026","events":sorted(evs.values(),key=lambda e:(e["strTimestamp"] or "")),"table":[]})

# Cups, European club competitions and national-team tournaments. kind = the group its tab sits in on the site.
# A competition only shows while it has a match in the last 45 days or the next 100 days (World Cup, Euros etc. hide between editions).
# The free key returns one event from eventspastleague/eventsnextleague, so those give the current rounds and eventsround fills them.
CUPS=[("4480","Champions League","europe"),("4481","Europa League","europe"),("5071","Conference League","europe"),
      ("4482","FA Cup","cup"),("4570","EFL Cup","cup"),("4483","Copa del Rey","cup"),("4485","DFB-Pokal","cup"),("4506","Coppa Italia","cup"),
      ("4501","Copa Libertadores","americas"),("4724","Copa Sudamericana","americas"),("4721","CONCACAF Champions Cup","americas"),("5281","Leagues Cup","americas"),
      ("4429","World Cup","intl"),("4490","Nations League","intl"),("4502","Euro","intl"),("4499","Copa América","intl"),("4496","Africa Cup of Nations","intl")]
TABLES={"4480","4481","5071"}  # league-phase tables
BACK,AHEAD=45,100
def ts(e):
    t=(e.get("strTimestamp") or "").replace("Z","")[:19]
    if not t and e.get("dateEvent"): t=e["dateEvent"]+"T"+((e.get("strTime") or "00:00:00")[:8])
    try: return datetime.datetime.fromisoformat(t).replace(tzinfo=datetime.timezone.utc)
    except Exception: return None
now=datetime.datetime.now(datetime.timezone.utc)
def inwin(e,back=BACK,ahead=AHEAD):
    t=ts(e); return bool(t) and now-datetime.timedelta(days=back)<=t<=now+datetime.timedelta(days=ahead)
def fetch_cup(lid,name,kind):
    seeds=[]
    for ep in ("eventspastleague","eventsnextleague"):
        seeds+=get(f"{ep}.php?id={lid}").get("events") or []; time.sleep(2.2)
    seeds=[e for e in seeds if inwin(e)]
    if not seeds: return None
    evs={}
    for season,rnd in sorted({(e.get("strSeason"),e.get("intRound")) for e in seeds if e.get("strSeason") and e.get("intRound") is not None}):
        for e in (get(f"eventsround.php?id={lid}&r={rnd}&s={season}").get("events") or []):
            if inwin(e): evs[e["idEvent"]]=slim(e)
        time.sleep(2.2)
    for e in seeds: evs.setdefault(e["idEvent"],slim(e))
    table=[]
    if lid in TABLES:
        table=[{"rank":t.get("intRank"),"team":t.get("strTeam"),"badge":t.get("strBadge"),"played":t.get("intPlayed"),"pts":t.get("intPoints"),"gd":t.get("intGoalDifference")} for t in (get(f"lookuptable.php?l={lid}&s={seeds[0]['strSeason']}").get("table") or [])]
        time.sleep(2.2)
    return {"id":lid,"name":name,"kind":kind,"season":seeds[0].get("strSeason"),"events":sorted(evs.values(),key=lambda e:(e["strTimestamp"] or "")),"table":table}
try: prev=json.load(open(sys.argv[2])) if len(sys.argv)>2 else {}
except Exception: prev={}
prevc={l.get("id"):l for l in prev.get("leagues",[]) if l.get("kind")}
# The daily job (BESFC_CUPS=all) checks every competition. The 5-minute live job only re-fetches a competition with a match
# from the last 36 hours or the next 3 hours, and copies the rest from the daily data, to stay inside the free key's rate limit.
# Checking every competition takes ~2 minutes of rate-limited calls, so the live job never does it (until the first daily run, no cups show).
full=os.environ.get("BESFC_CUPS")=="all"
if full: out["cupsAt"]=out["updated"]
else: out["cupsAt"]=prev.get("cupsAt")
for lid,name,kind in CUPS:
    p=prevc.get(lid)
    if not full:
        if not p: continue
        if not any(inwin(e,1.5,0.125) for e in p.get("events",[])):
            p["events"]=[e for e in p.get("events",[]) if inwin(e)]
            if p["events"]: out["leagues"].append(p)
            continue
    lg=fetch_cup(lid,name,kind)
    if lg: out["leagues"].append(lg)
    elif p:  # nothing came back (rate limit, or the competition went quiet): keep what is still in the window
        p["events"]=[e for e in p.get("events",[]) if inwin(e)]
        if p["events"]: out["leagues"].append(p)
json.dump(out,open(sys.argv[1],"w"))
for l in out["leagues"]: print(l["name"],len(l["events"]),len(l["table"]))
