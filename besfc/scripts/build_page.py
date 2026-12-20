import json, base64, sys, subprocess, os, datetime
d=sys.argv[1]
# refresh club details (cached weekly); never block the build on it
# BESFC_FAST=1 (used by the 5-minute live job) skips the slow club-details and stadium-photo refreshes
FAST=os.environ.get("BESFC_FAST")=="1"
if not FAST:
  try: subprocess.run([sys.executable,"-I",os.path.join(os.path.dirname(os.path.abspath(__file__)),"fetch_teams.py"),d],timeout=420)
  except Exception as ex: print("teams refresh skipped",ex)
try: subprocess.run([sys.executable,"-I",os.path.join(os.path.dirname(os.path.abspath(__file__)),"fetch_news.py"),d],timeout=180)
except Exception as ex: print("news refresh skipped",ex)
if not FAST:
  try: subprocess.run([sys.executable,"-I",os.path.join(os.path.dirname(os.path.abspath(__file__)),"fetch_stadiums.py"),d],timeout=300)
  except Exception as ex: print("stadium photos skipped",ex)
tpl=open(d+"/template.html").read()
scores=json.load(open(d+"/scores.json"))
try: scores["newsAt"]=datetime.datetime.utcfromtimestamp(os.path.getmtime(d+"/news.json")).strftime("%Y-%m-%dT%H:%M:%SZ")
except Exception: pass
data=json.dumps(scores).replace("<","\\u003c")
logo="data:image/png;base64,"+base64.b64encode(open(d+"/logo.png","rb").read()).decode()
try: teams=json.load(open(d+"/teams.json"))
except Exception: teams={}
teams={k:{kk:vv for kk,vv in v.items() if kk not in ("_t","strBadge") and vv} for k,v in teams.items()}
import os
for k,v in teams.items():
    f=d+"/badges/"+k+".png"
    if os.path.exists(f): v["badge"]="data:image/png;base64,"+base64.b64encode(open(f,"rb").read()).decode()
try: news=json.load(open(d+"/news.json"))
except Exception: news=[]
nj=json.dumps(news,ensure_ascii=False).replace("<","\\u003c")
try: pub=set(open(d+"/stadiums/published.txt").read().split())
except Exception: pub=set()
try: stad={k:v for k,v in json.load(open(d+"/stadiums.json")).items() if v and k in pub}
except Exception: stad={}
sj=json.dumps(stad,ensure_ascii=False).replace("<","\\u003c")
tj=json.dumps(teams).replace("<","\\u003c")
# BES FC articles (articles.json, committed to the repo): our own write-ups, shown in full on the site.
# Keep the last 14 days, newest first, and only entries with an English title and body.
try: arts=json.load(open(d+"/articles.json"))
except Exception as ex: print("articles skipped",ex); arts=[]
acut=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
arts=[a for a in arts if isinstance(a,dict) and a.get("id") and (a.get("en") or {}).get("title") and isinstance((a.get("en") or {}).get("body"),list) and (a.get("ts") or "")>=acut]
arts=sorted(arts,key=lambda a:a.get("ts") or "",reverse=True)[:60]
aj=json.dumps(arts,ensure_ascii=False).replace("<","\\u003c")
open(d+"/besfc.html","w").write(tpl.replace("__LOGO__",logo).replace("__DATA__",data).replace("__TEAMS__",tj).replace("__NEWS__",nj).replace("__STAD__",sj).replace("__ARTS__",aj))
# live.json: what open pages fetch every minute to update scores and news without a reload
json.dump({"updated":scores.get("updated"),"newsAt":scores.get("newsAt"),"leagues":scores.get("leagues",[]),"news":news,"arts":arts},open(d+"/live.json","w"),ensure_ascii=False)
print("ok")
