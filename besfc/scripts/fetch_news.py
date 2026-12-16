# Usage: fetch_news.py <dir>  -- writes <dir>/news.json from free publisher RSS feeds (headline + link only), tagged to teams in teams.json
import json, sys, re, html, hashlib, time, urllib.request, unicodedata, email.utils, datetime
import xml.etree.ElementTree as ET
d=sys.argv[1]
FEEDS=[("BBC Sport","en","https://feeds.bbci.co.uk/sport/football/rss.xml"),
       ("Sky Sports","en","https://www.skysports.com/rss/11095"),
       ("Sky Sports","en","https://www.skysports.com/rss/11669"),
       ("ESPN","en","https://www.espn.com/espn/rss/soccer/news"),
       ("Marca","es","https://e00-marca.uecdn.es/rss/futbol/primera-division.xml"),
       ("Marca","es","https://objetos.estaticos-marca.com/rss/futbol/primera-division.xml"),
       ("AS","es","https://feeds.as.com/mrss-s/pages/as/site/as.com/section/futbol/portada/"),
       ("Mundo Deportivo","es","https://www.mundodeportivo.com/rss/futbol.xml"),
       ("Sport","es","https://www.sport.es/es/rss/futbol/rss.xml"),
       ("Olé","es","https://www.ole.com.ar/rss/ultimas-noticias/"),
       ("El País","es","https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/deportes/portada"),
       ("ge","pt","https://ge.globo.com/rss/ge/futebol/"),
       ("Trivela","pt","https://trivela.com.br/feed/"),
       ("Record","pt","https://www.record.pt/rss")]
# Spanish-language feeds: Marca's La Liga feed stopped updating in late Nov 2026, so every item fell
# outside the 7-day window and the "En español" tab went empty. Several Spanish publishers are listed
# so one stale or failing feed no longer empties the tab. A failing feed is skipped (see "feed fail").
RUMOUR=re.compile(r"\b(gossip|rumou?rs?|transfer|target|targets|linked|eye|eyes|eyeing|bid|bids|interested|talks|swoop|considering|monitor(ing)?|approach|move for|fichaje|fichar|interés|oferta|negocia|mercado|rumor|sondea)\b",re.I)
GENERIC={"manchester","borussia monchengladbach","real","athletic","club","atletico","sporting","inter","united","city","deportivo","racing","borussia","bayer","union","new","san","los","fc","cf","as","ac","ss","us","the","st.","st","sc","rb","vfb","vfl","tsg","sv","1.","cd","rcd","ud","sd","celta","rayo","west","nottingham","sheffield","crystal","aston","wolverhampton","brighton","houston","austin","red","toronto","vancouver","montreal","cf montréal","orlando","chicago","new york","philadelphia","colorado","portland","seattle","minnesota","nashville","atlanta","charlotte","columbus","dallas","miami","la","los angeles","sporting kansas","kansas"}
ALIASES={"Manchester United":["Man Utd","Man United"],"Manchester City":["Man City"],"Tottenham Hotspur":["Spurs","Tottenham"],"Wolverhampton Wanderers":["Wolves"],"Nottingham Forest":["Forest"],"Brighton and Hove Albion":["Brighton"],"Barcelona":["Barça","Barca"],"Atlético Madrid":["Atlético","Atletico","Atleti"],"Bayern Munich":["Bayern"],"Borussia Dortmund":["Dortmund"],"Bayer Leverkusen":["Leverkusen"],"Juventus":["Juve"],"Inter Milan":["Inter"],"AC Milan":["Milan"],"West Ham United":["West Ham"],"Newcastle United":["Newcastle"],"Leeds United":["Leeds"],"Crystal Palace":["Palace"],"Aston Villa":["Villa"],"Sheffield United":["Sheff Utd","Sheffield United"],"Inter Miami":["Inter Miami","Messi"],"Los Angeles FC":["LAFC"],"LA Galaxy":["Galaxy"],"Real Madrid":["Madrid"],"Athletic Bilbao":["Athletic Club","Athletic Bilbao"]}
def norm(s): return unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()
try: teams=json.load(open(d+"/teams.json"))
except Exception: teams={}
pats=[]
for t in teams.values():
    n=t.get("strTeam");
    if not n: continue
    names={n}|set(ALIASES.get(n,[]))
    for a in (t.get("strTeamAlternate") or "").split(","):
        a=a.strip()
        if len(a)>=4 and a.upper()!=a: names.add(a)
    base=re.sub(r"\b(FC|AFC|CF|SC|AC|SS|SSC|US|1\. ?FC|VfB|VfL|TSG|RB|SV|CD|RCD|UD|SD|CA|Club)\b","",n).strip()
    if len(base)>=4: names.add(base)
    first=base.split(" ")[0] if base else ""
    if len(first)>=5 and norm(first) not in GENERIC: names.add(first)
    rx=re.compile(r"(?<![\w])("+"|".join(sorted({re.escape(norm(x)) for x in names if norm(x) not in GENERIC},key=len,reverse=True))+r")(?![\w])")
    pats.append((n,rx))
items={}
for src,lang,u in FEEDS:
    try:
        req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (news reader)"})
        with urllib.request.urlopen(req,timeout=25) as r: root=ET.fromstring(r.read())
    except Exception as ex: print("feed fail",src,u,ex); continue
    got=0; newest=""
    for it in root.findall(".//item"):
        title=(it.findtext("title") or "").strip(); link=(it.findtext("link") or "").strip()
        if not title or not link.startswith("http"): continue
        link=link.replace("http://","https://",1)
        try: ts=email.utils.parsedate_to_datetime(it.findtext("pubDate")).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except Exception: ts=None
        desc=re.sub("<[^>]+>","",it.findtext("description") or "")
        hay=norm(title+" "+desc[:300])
        tagged=[n for n,rx in pats if rx.search(hay)]
        key=link.split("?")[0]
        img=None
        MR="{http://search.yahoo.com/mrss/}"
        cands=[e.get("url") for e in it.findall(MR+"content")]+[e.get("url") for e in it.findall(MR+"thumbnail")]+[e.get("url") for e in it.findall("enclosure") if (e.get("type") or "image").startswith("image")]
        for c in cands:
            if c and re.match(r"^https?://[^\s\"'<>]+$",c) and not re.search(r"_150x0\.",c): img=c.replace("http://","https://",1); break
        if img:
            img=re.sub(r"/ace/standard/\d+/","/ace/standard/800/",img)   # BBC: larger rendition
        if key in items: continue
        summ=re.sub(r"\s+"," ",html.unescape(desc)).strip()
        if len(summ)>320: summ=summ[:317].rsplit(" ",1)[0]+"…"
        if summ.lower()==title.lower(): summ=""
        got+=1; newest=max(newest,ts or "")
        items[key]={"title":title,"link":link,"source":src,"lang":lang,"ts":ts,"teams":tagged,"rumour":bool(RUMOUR.search(title)),"summary":summ,"img":img,"id":hashlib.sha1(key.encode()).hexdigest()[:10]}
    print("feed",src,lang,"items",got,"newest",newest or "?",u)
news=sorted(items.values(),key=lambda a:a["ts"] or "",reverse=True)
# drop items older than 7 days
cut=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
news=[a for a in news if (a["ts"] or cut)>=cut][:300]
json.dump(news,open(d+"/news.json","w"),ensure_ascii=False)
print("news",len(news),"tagged",sum(1 for a in news if a["teams"]),"rumours",sum(1 for a in news if a["rumour"]))
