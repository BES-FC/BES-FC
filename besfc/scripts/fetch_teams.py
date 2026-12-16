# Usage: fetch_teams.py <dir>  -- reads <dir>/scores.json, fills <dir>/teams.json (cached; only fetches teams missing or older than 7 days)
import json, sys, time, urllib.request, datetime
d=sys.argv[1]; B="https://www.thesportsdb.com/api/v1/json/123/lookupteam.php?id="
try: cache=json.load(open(d+"/teams.json"))
except Exception: cache={}
ids={}
for l in json.load(open(d+"/scores.json"))["leagues"]:
    if l.get("kind"): continue  # cups/Europe/national teams: club details and badges only for the five domestic leagues, to keep the page small
    for e in l["events"]:
        for k in ("idHomeTeam","idAwayTeam"):
            if e.get(k): ids[e[k]]=l["name"]
now=time.time(); n=0
F=["idTeam","strTeam","strTeamShort","strTeamAlternate","intFormedYear","strStadium","strLocation","strCountry","strKeywords","strWebsite","strFacebook","strTwitter","strInstagram","strYoutube","strColour1","strColour2","strColour3","strBadge"]
for i,lg in ids.items():
    c=cache.get(i)
    if c and "strBadge" in c and now-c.get("_t",0)<7*86400: continue
    try:
        with urllib.request.urlopen(B+i,timeout=25) as r: t=(json.load(r).get("teams") or [None])[0]
    except Exception as ex: print("fail",i,ex); t=None
    if t: cache[i]={**{k:t.get(k) for k in F},"league":lg,"_t":now}; n+=1
    time.sleep(2.1)
json.dump(cache,open(d+"/teams.json","w")); print("fetched",n,"total",len(cache))
# club badges: small PNGs cached in <dir>/badges/<id>.png
import os, io
os.makedirs(d+"/badges",exist_ok=True); nb=0
try:
    from PIL import Image
except Exception: Image=None
for i,c in cache.items():
    f=d+"/badges/"+i+".png"; u=c.get("strBadge")
    if not u or (os.path.exists(f) and now-os.path.getmtime(f)<30*86400): continue
    try:
        with urllib.request.urlopen(u+"/small",timeout=25) as r: raw=r.read()
        if Image:
            im=Image.open(io.BytesIO(raw)).convert("RGBA"); im.thumbnail((112,112)); b=io.BytesIO(); im.quantize(colors=96,method=Image.Quantize.FASTOCTREE).save(b,"PNG",optimize=True); raw=b.getvalue()
        open(f,"wb").write(raw); nb+=1
    except Exception as ex: print("badge fail",i,ex)
    time.sleep(0.5)
print("badges",nb)
