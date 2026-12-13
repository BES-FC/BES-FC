# Usage: fetch_stadiums.py <dir> -- free-licence stadium photos from Wikipedia/Wikimedia Commons into <dir>/stadiums/<teamid>.jpg with credits in stadiums.json (batched, polite)
import json, sys, os, io, re, time, urllib.request, urllib.parse, html
d=sys.argv[1]; os.makedirs(d+"/stadiums",exist_ok=True)
UA={"User-Agent":"BESFC-fan-site/1.0 (stadium photos; low volume)"}
def get(url,tries=1):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=40) as r: return r.read()
        except Exception as ex:
            print("retry",i,str(ex)[:80]); time.sleep(5)
    return None
def api(params):
    raw=get("https://en.wikipedia.org/w/api.php?"+urllib.parse.urlencode({**params,"format":"json","formatversion":"2","maxlag":"5"}))
    return json.loads(raw) if raw else {}
FREE=re.compile(r"^(CC BY(-SA)?( \d\.\d)?.*|CC0.*|Public domain.*|PD.*)$",re.I)
teams=json.load(open(d+"/teams.json"))
try: cred=json.load(open(d+"/stadiums.json"))
except Exception: cred={}
MAX_PER_RUN=8  # stay gentle: a handful of photos per run, long gaps between requests
todo=dict(list({tid:t["strStadium"].strip() for tid,t in teams.items() if (t.get("strStadium") or "").strip() and tid not in cred}.items())[:MAX_PER_RUN])
names=sorted(set(todo.values())); page_img={}
for i in range(0,len(names),40):
    r=api({"action":"query","titles":"|".join(names[i:i+40]),"redirects":1,"prop":"pageimages","piprop":"name"}).get("query",{})
    if not r: print("Wikipedia unavailable, will try next run"); sys.exit(0)
    alias={x["from"]:x["to"] for x in r.get("normalized",[])+r.get("redirects",[])}
    byt={p["title"]:p.get("pageimage") for p in r.get("pages",[])}
    for n in names[i:i+40]:
        t=n
        for _ in range(3): t=alias.get(t,t)
        page_img[n]=byt.get(t)
    time.sleep(15)
files=sorted({f for f in page_img.values() if f and re.search(r"\.jpe?g$",f,re.I)}); info={}
for i in range(0,len(files),40):
    r=api({"action":"query","titles":"|".join("File:"+f for f in files[i:i+40]),"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1280}).get("query",{})
    if not r: print("Wikipedia unavailable, will try next run"); sys.exit(0)
    norm={x["to"]:x["from"] for x in r.get("normalized",[])}
    for p in r.get("pages",[]):
        if p.get("imageinfo"): info[p["title"].replace("File:","",1).replace(" ","_")]=p["imageinfo"][0]
    time.sleep(3)
from PIL import Image
got=0
for tid,st in todo.items():
    fn=page_img.get(st)
    ii=info.get((fn or "").replace(" ","_"))
    if not ii: cred[tid]=None; continue
    md=ii.get("extmetadata",{}); lic=(md.get("LicenseShortName") or {}).get("value","").strip()
    if not FREE.match(lic): cred[tid]=None; print("skip licence",st,lic); continue
    out=d+"/stadiums/"+tid+".jpg"
    same=[k for k,v in cred.items() if v and v.get("file")==fn and os.path.exists(d+"/stadiums/"+k+".jpg")]
    if same:
        import shutil; shutil.copy(d+"/stadiums/"+same[0]+".jpg",out)
    else:
        raw=get(ii["thumburl"]); time.sleep(20)
        if not raw: break
        im=Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((1280,860)); im.save(out,"JPEG",quality=62,optimize=True,progressive=True)
    artist=re.sub("<[^>]+>","",html.unescape((md.get("Artist") or {}).get("value",""))).strip()[:80]
    cred[tid]={"stadium":st,"file":fn,"page":ii.get("descriptionurl"),"licence":lic,"artist":artist or "Unknown","licenceUrl":(md.get("LicenseUrl") or {}).get("value")}
    got+=1
json.dump(cred,open(d+"/stadiums.json","w"),ensure_ascii=False)
print("new",got,"with photo",sum(1 for v in cred.values() if v),"of",len(teams))
