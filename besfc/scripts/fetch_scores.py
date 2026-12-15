import json, time, urllib.request, datetime, sys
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
out={"updated":datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),"leagues":[]}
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
json.dump(out,open(sys.argv[1],"w"))
for l in out["leagues"]: print(l["name"],len(l["events"]),len(l["table"]))
