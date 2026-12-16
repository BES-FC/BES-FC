# Decides what to post this run, from the site's own data (live.json, or the files in besfc/).
# Post types: results (per league), headlines (daily digest), fixtures (weekly), tables (weekly), rumours (optional).
import datetime, html, json, os, re, unicodedata, urllib.request
from common import (BESFC, FINISHED, LIVE, LEAGUE_COLOURS, date_span, day_label, event_time, local,
                    team_by_name, time_label)

e = html.escape
H = datetime.timedelta(hours=1)
OFF = {"PST", "CANC", "ABD", "SUSP", "AWD", "WO", "Postponed", "Cancelled", "Match Postponed", "Match Cancelled", "Match Abandoned", "Match Suspended"}


def load_data(cfg):
    """Fresh data from the published site (updated every 5 minutes), else the repository copies."""
    url = os.environ.get("SOCIAL_LIVE_URL", cfg.get("live_url"))
    if url and os.environ.get("SOCIAL_OFFLINE") != "1":
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "besfc-social/1.0", "Cache-Control": "no-cache"})
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.load(r)
            if d.get("leagues"):
                print("data: live.json", d.get("updated"))
                return {"leagues": d.get("leagues", []), "news": d.get("news", []), "updated": d.get("updated")}
        except Exception as ex:
            print("live.json unavailable, using repository data:", ex)
    scores = json.load(open(os.path.join(BESFC, "scores.json")))
    try:
        news = json.load(open(os.path.join(BESFC, "news.json")))
    except Exception:
        news = []
    print("data: repository files", scores.get("updated"))
    return {"leagues": scores.get("leagues", []), "news": news, "updated": scores.get("updated")}


def score(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def match(ev, cfg):
    t = event_time(ev)
    lt = local(t, cfg) if t else None
    return {"id": ev.get("idEvent"), "home": ev.get("strHomeTeam") or "", "away": ev.get("strAwayTeam") or "",
            "home_id": ev.get("idHomeTeam"), "away_id": ev.get("idAwayTeam"),
            "hs": score(ev.get("intHomeScore")), "as": score(ev.get("intAwayScore")), "status": ev.get("strStatus"),
            "t": t, "lt": lt, "day": day_label(lt) if lt else "", "time": time_label(lt) if lt else "TBC"}


def chunks(xs, n):
    """Split into the fewest slides of at most n rows, balanced (10 games at 8 per slide -> 5 + 5, not 8 + 2)."""
    if not xs:
        return []
    k = -(-len(xs) // n)
    size = -(-len(xs) // k)
    return [xs[i:i + size] for i in range(0, len(xs), size)]


def cap_slides(slides, limit=10):
    """Instagram carousels hold at most 10 images: drop the end card first, then trailing content slides."""
    if len(slides) <= limit:
        return slides
    if slides[-1]["kind"] == "end":
        slides = slides[:-1]
    return slides[:limit]


# ---------- results ----------
def plan_results(data, state, cfg, now):
    pc = cfg["posts"]["results"]
    posts = []
    for lg in data["leagues"]:
        name = lg.get("name")
        if name not in cfg["leagues"]:
            continue
        evs = lg.get("events") or []
        fresh, waiting = [], []
        for ev in evs:
            t = event_time(ev)
            if not t:
                continue
            st = (ev.get("strStatus") or "").strip()
            done = st in FINISHED and score(ev.get("intHomeScore")) is not None and score(ev.get("intAwayScore")) is not None
            if done and now - pc["lookback_hours"] * H <= t <= now and ev.get("idEvent") not in state["events"]:
                fresh.append(ev)
            elif st in LIVE or (not done and st not in OFF and now - 3 * H <= t <= now + pc["hold_hours"] * H):
                waiting.append(ev)
        if not fresh:
            continue
        if waiting:
            print(f"results {name}: {len(fresh)} finished, holding for {len(waiting)} more game(s) in this round")
            continue
        ms = sorted((match(ev, cfg) for ev in fresh), key=lambda m: m["t"])
        lgc = LEAGUE_COLOURS.get(name, "#7b2ff7")
        span = date_span([m["lt"] for m in ms])
        feat = max(ms, key=lambda m: (m["hs"] + m["as"], abs(m["hs"] - m["as"]), m["t"]))
        n = len(ms)
        cover = {"kind": "cover", "kicker": f"Full time · {span}", "mega": ["Results"], "sub": name, "feature": feat,
                 "swipe": (f"Swipe for all {n} results <b>→</b>" if n > 1 else "Full time"), "lg": lgc}
        slides = [cover]
        if n > 1:
            slides += [{"kind": "results", "kicker": f"Full time · {span}", "rows": c, "lg": lgc} for c in chunks(ms, pc["rows_per_slide"])]
        slides.append({"kind": "end", "line": f"Every {name} result, fixture and table, updated live.", "lg": lgc})
        key = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        posts.append({"id": f"results-{key}-{now.strftime('%Y%m%d-%H%M')}", "type": "results", "league": name, "pill": name,
                      "matches": ms, "span": span, "slides": cap_slides(slides), "mark_events": [m["id"] for m in ms]})
    return posts


# ---------- fixtures ----------
def plan_fixtures(data, state, cfg, now):
    pc = cfg["posts"]["fixtures"]
    lnow = local(now, cfg)
    key = "fixtures-" + lnow.strftime("%G-W%V")
    if lnow.strftime("%a") != pc["weekday"] or key in state["keys"]:
        return []
    end = now + datetime.timedelta(days=pc["days_ahead"])
    slides, per_league = [], []
    for lg in data["leagues"]:
        name = lg.get("name")
        if name not in cfg["leagues"]:
            continue
        ms = sorted((match(ev, cfg) for ev in lg.get("events") or []
                     if (ev.get("strStatus") or "NS") in ("NS", "", "Not Started", "TBD") and event_time(ev) and now <= event_time(ev) <= end),
                    key=lambda m: m["t"])
        if not ms:
            continue
        per_league.append((name, ms))
        lgc = LEAGUE_COLOURS.get(name, "#7b2ff7")
        for c in chunks(ms, pc["rows_per_slide"]):
            slides.append({"kind": "fixtures", "league": name, "kicker": f"{date_span([m['lt'] for m in c])} · kick-off times {cfg['tz_label']}",
                           "rows": c, "lg": lgc, "pill": "Fixtures"})
    if not slides:
        return []
    total = sum(len(ms) for _, ms in per_league)
    allt = [m["lt"] for _, ms in per_league for m in ms]
    cover = {"kind": "cover", "kicker": f"{date_span(allt)} · times in {cfg['tz_label']}", "mega": ["This", "weekend"],
             "swipe": f"{total} games across {len(per_league)} leagues. Swipe for every kick-off <b>→</b>", "lg": "#7b2ff7", "pill": "Fixtures"}
    slides = cap_slides([cover] + slides + [{"kind": "end", "line": "Set your teams on our site and never miss a kick-off.", "pill": "Fixtures"}])
    return [{"id": f"fixtures-{lnow.strftime('%Y%m%d')}", "type": "fixtures", "league": None, "pill": "Fixtures",
             "per_league": per_league, "slides": slides, "mark_keys": [key]}]


# ---------- tables ----------
def plan_tables(data, state, cfg, now, teams):
    pc = cfg["posts"]["tables"]
    lnow = local(now, cfg)
    key = "tables-" + lnow.strftime("%G-W%V")
    if lnow.strftime("%a") != pc["weekday"] or key in state["keys"]:
        return []
    byname = team_by_name(teams)
    slides, leaders = [], []
    for lg in data["leagues"]:
        name = lg.get("name")
        rows = [r for r in (lg.get("table") or []) if r.get("team")]
        if name not in cfg["leagues"] or len(rows) < 3:
            continue
        rows = [dict(r, team_id=(byname.get(r["team"]) or {}).get("idTeam")) for r in rows[:5]]
        leaders.append((name, rows[0]))
        slides.append({"kind": "table", "league": name, "kicker": f"Top {len(rows)} · {day_label(lnow)}", "rows": rows,
                       "note": "P played · GD goal difference · Pts points", "lg": LEAGUE_COLOURS.get(name, "#7b2ff7"), "pill": "Tables"})
    if not slides:
        return []
    cover = {"kind": "cover", "kicker": f"Table check · {day_label(lnow)}", "mega": ["Top of", "the table"], "mega_cls": "mid",
             "swipe": f"Who leads in {len(slides)} leagues. Swipe <b>→</b>", "lg": "#7b2ff7", "pill": "Tables"}
    slides = cap_slides([cover] + slides + [{"kind": "end", "line": "Full tables and live scores on our site.", "pill": "Tables"}])
    return [{"id": f"tables-{lnow.strftime('%Y%m%d')}", "type": "tables", "league": None, "pill": "Tables",
             "leaders": leaders, "slides": slides, "mark_keys": [key]}]


# ---------- headlines / rumours ----------
STOP = set("the a an and or of to in on for at by with from as is are was were be been after before over under into their his her its this "
           "that these those how why what who when will would could should can new says say said says' than more most just still back first "
           "game games match win wins loss side team club clubs league premier".split())
SKIP_TITLE = re.compile(r"^(live|watch|listen|quiz|podcast|#)|\blive:|\bquiz\b|\bpodcast\b|team of the week|predictions?\b|\bbetting\b|\bodds\b|"
                        r"questions answered|\bq&a\b|mailbag|\bvote\b|\bpoll\b|\bhighlights\b", re.I)


def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def sig(title):
    words = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", norm(title).replace("’", "'"))
    words = [re.sub(r"'s$|'$", "", w) for w in words]
    return {w for w in words if len(w) >= 4 and w not in STOP}


def pick_stories(news, state, cfg, now, rumours, pc):
    cut = now - pc["lookback_hours"] * H
    cands = []
    for a in news:
        if bool(a.get("rumour")) != rumours or a.get("lang") not in pc.get("languages", ["en"]):
            continue
        if a.get("id") in state["news"] or SKIP_TITLE.search(a.get("title", "")):
            continue
        if "/video" in (a.get("link") or "") or (a.get("summary") or "").upper().startswith("FREE TO WATCH"):
            continue
        try:
            ts = datetime.datetime.fromisoformat((a.get("ts") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if ts < cut or ts > now + H:
            continue
        cands.append(dict(a, _ts=ts, _sig=sig(a["title"])))
    cands.sort(key=lambda a: (bool(a.get("teams")), a["_ts"]), reverse=True)  # stories about clubs we cover first, newest first
    chosen, per_team = [], {}
    for a in cands:
        dup = False
        for c in chosen:
            shared = len(a["_sig"] & c["_sig"])
            if shared >= 2 or (a.get("teams") and set(a["teams"]) == set(c.get("teams") or []) and shared >= 1):
                dup = True
                break
        if dup or any(per_team.get(t, 0) >= 1 for t in a.get("teams") or []):  # one story per club keeps the digest varied
            continue
        chosen.append(a)
        for t in a.get("teams") or []:
            per_team[t] = per_team.get(t, 0) + 1
        if len(chosen) >= pc["count"]:
            break
    return chosen


def plan_stories(data, state, cfg, now, teams, rumours=False):
    pc = cfg["posts"]["rumours" if rumours else "headlines"]
    lnow = local(now, cfg)
    key = ("rumours-" if rumours else "headlines-") + lnow.strftime("%Y-%m-%d")
    if key in state["keys"]:
        return []
    chosen = pick_stories(data.get("news") or [], state, cfg, now, rumours, pc)
    if len(chosen) < 3:
        print(f"{'rumours' if rumours else 'headlines'}: only {len(chosen)} usable stories, skipping today")
        return []
    byname = team_by_name(teams)
    stories = []
    for i, a in enumerate(chosen, 1):
        tnames = [t for t in (a.get("teams") or []) if t in byname][:2]
        stories.append({"kind": "story", "n": i, "headline": a["title"], "orig_title": a["title"], "orig_summary": a.get("summary") or "",
                        "context": "", "source": a["source"], "link": a["link"], "rumour": rumours, "teams": tnames,
                        "team_ids": {t: byname[t]["idTeam"] for t in tnames}, "news_id": a["id"],
                        "lg": "#ff3d7f" if rumours else "#7b2ff7", "pill": "Rumour mill" if rumours else "Headlines",
                        "pill_cls": "pink" if rumours else "lime"})
    if rumours:
        cover = {"kind": "cover", "kicker": f"Unconfirmed transfer talk · {day_label(lnow)}", "mega": ["Rumour", "mill"],
                 "swipe": f"{len(stories)} reports, each credited to the outlet behind it. None of it is confirmed <b>→</b>",
                 "lg": "#ff3d7f", "pill": "Rumour mill", "pill_cls": "pink"}
    else:
        cover = {"kind": "cover", "kicker": day_label(lnow), "mega": ["Today in", "football"], "mega_cls": "mid",
                 "swipe": f"{len(stories)} stories, each credited to the outlet that reported it <b>→</b>",
                 "lg": "#7b2ff7", "pill": "Headlines", "pill_cls": "lime"}
    end = {"kind": "end", "line": "The day's football news, credited to the people who reported it.",
           "pill": cover["pill"], "pill_cls": cover["pill_cls"], "lg": cover["lg"]}
    slides = cap_slides([cover] + stories + [end])
    t = "rumours" if rumours else "headlines"
    return [{"id": f"{t}-{lnow.strftime('%Y%m%d')}", "type": t, "league": None, "pill": cover["pill"], "slides": slides,
             "stories": [s for s in slides if s["kind"] == "story"], "mark_keys": [key],
             "mark_news": [s["news_id"] for s in slides if s["kind"] == "story"]}]


def plan(data, state, cfg, teams, now):
    P = cfg["posts"]
    posts = []
    if P["results"]["enabled"]:
        posts += plan_results(data, state, cfg, now)
    if P["headlines"]["enabled"]:
        posts += plan_stories(data, state, cfg, now, teams, rumours=False)
    if P["fixtures"]["enabled"]:
        posts += plan_fixtures(data, state, cfg, now)
    if P["tables"]["enabled"]:
        posts += plan_tables(data, state, cfg, now, teams)
    if P.get("rumours", {}).get("enabled"):
        posts += plan_stories(data, state, cfg, now, teams, rumours=True)
    cap = cfg.get("max_posts_per_run", 6)
    if len(posts) > cap:
        print(f"{len(posts)} posts planned, keeping {cap}; the rest wait for the next run")
        posts = posts[:cap]
    return posts
