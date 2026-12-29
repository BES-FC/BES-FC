# Captions for Instagram and TikTok, plus an optional AI pass that rewrites headline cards in our own words.
import json, os, re, urllib.request

IN_LEAGUE = {"Premier League": "the Premier League", "Bundesliga": "the Bundesliga", "La Liga": "La Liga",
             "Serie A": "Serie A", "MLS": "MLS"}
IG_LIMIT = 1000     # Publer trims Instagram captions at 1,000 characters
TT_TITLE = 90       # TikTok photo post title limit


def tags(cfg, *keys):
    seen, out = set(), []
    for k in keys + ("_all",):
        for t in cfg.get("hashtags", {}).get(k, []):
            if t.lower() not in seen:
                seen.add(t.lower())
                out.append(t)
    return " ".join(out)


def fit(lines, tail, limit=IG_LIMIT):
    """Join lines, dropping list lines from the end (with a 'and more' note) until the caption fits."""
    body = list(lines)
    text = "\n".join(body + tail)
    if len(text) <= limit:
        return text
    while len(body) > 2:
        body = body[:-1]
        text = "\n".join(body + ["…and more on the slides."] + tail)
        if len(text) <= limit:
            return text
    return text[:limit]


def results(post, cfg):
    name = post["league"]
    lines = [f"Full time in {IN_LEAGUE.get(name, name)}.", ""]
    lines += [f"{m['home']} {m['hs']}-{m['as']} {m['away']}" for m in post["matches"]]
    tail = ["", "Full scores, fixtures and tables are at the link in bio.", "", tags(cfg, name)]
    return fit(lines, tail), f"{name} results · {post['span']}"[:TT_TITLE]


def fixtures(post, cfg):
    tz = cfg.get("tz_label", "ET")
    lines = [f"This weekend's fixtures. Kick-off times are in {tz}.", ""]
    for name, ms in post["per_league"]:
        first, last = ms[0]["day"], ms[-1]["day"]
        when = first if first == last else f"{first} to {last}"
        lines.append(f"{name}: {len(ms)} game{'s' if len(ms) != 1 else ''}, {when}")
    tail = ["", "Swipe through for every kick-off, and add your teams on our site to follow them all weekend. Link in bio.", "",
            tags(cfg, *[n for n, _ in post["per_league"]])]
    return fit(lines, tail), f"This weekend's fixtures · times in {tz}"[:TT_TITLE]


def tables(post, cfg):
    lines = ["Who leads the way after this week's games.", ""]
    for name, r in post["leaders"]:
        lines.append(f"{name}: {r['team']}, {r.get('pts')} pts from {r.get('played')} games")
    tail = ["", "Full tables and live scores are at the link in bio.", "", tags(cfg, *[n for n, _ in post["leaders"]])]
    return fit(lines, tail), "Top of the table check"[:TT_TITLE]


def stories(post, cfg, rumours=False):
    if rumours:
        lines = ["Transfer talk doing the rounds today. None of this is confirmed, and each report is credited to the outlet behind it.", ""]
        lines += [f"{s['n']}. {s['headline']} (reported by {s['source']})" for s in post["stories"]]
        title = "Today's rumour mill · unconfirmed"
    else:
        lines = ["Today's football headlines in brief. Each story is credited to the outlet that reported it, and the full articles are linked on our site.", ""]
        lines += [f"{s['n']}. {s['headline']} ({s['source']})" for s in post["stories"]]
        title = "Today in football · the headlines"
    tail = ["", "Link in bio for the full stories.", "", tags(cfg, "_headlines")]
    return fit(lines, tail), title[:TT_TITLE]


def write(post, cfg):
    t = post["type"]
    if t == "results":
        cap, title = results(post, cfg)
    elif t == "fixtures":
        cap, title = fixtures(post, cfg)
    elif t == "tables":
        cap, title = tables(post, cfg)
    else:
        cap, title = stories(post, cfg, rumours=(t == "rumours"))
    post["caption"] = cap
    post["tiktok_title"] = title
    return post


# ---------- optional AI rewrite of headline cards ----------
PROMPT = """You write short news cards for BES FC, a football fan community on Instagram and TikTok.
For each story below, write:
- "headline": a plain, factual headline in your own words, at most 80 characters. No clickbait, no emojis, no exclamation marks, no em dashes. Keep the meaning exactly. Do not add any fact, name, score or number that is not in the story's title or summary. If the story reports someone's claim or opinion, attribute it (for example "De Zerbi says ...").
- "context": one sentence in your own words, at most 140 characters, using only facts stated in the title or summary. Use an empty string if there is nothing useful to add.
{rumour_note}
Return only JSON in this shape: {{"stories": [{{"n": 1, "headline": "...", "context": "..."}}]}}

Stories:
{stories}"""


def _numbers(s):
    return set(re.findall(r"\d+", s))


def _valid(out, src):
    if not out or len(out) > 110 or "—" in out or "!" in out:
        return False
    return _numbers(out) <= _numbers(src)


def improve_stories(post, cfg):
    """Rewrite each story card in our own words with Claude, if ANTHROPIC_API_KEY is set. Falls back to the original headline."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or not cfg.get("ai", {}).get("enabled", True) or not post.get("stories"):
        return False
    rumour_note = ("These are unconfirmed transfer rumours: word each headline as a report (for example \"Arsenal linked with ...\"), never as fact."
                   if post["type"] == "rumours" else "")
    items = "\n".join(json.dumps({"n": s["n"], "title": s["orig_title"], "summary": s["orig_summary"], "source": s["source"]}, ensure_ascii=False)
                      for s in post["stories"])
    body = {"model": cfg.get("ai", {}).get("model", "claude-haiku-5-5"), "max_tokens": 1500,
            "messages": [{"role": "user", "content": PROMPT.format(rumour_note=rumour_note, stories=items)}]}
    req = urllib.request.Request(os.environ.get("ANTHROPIC_BASE", "https://api.anthropic.com") + "/v1/messages",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            resp = json.load(r)
        text = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text")
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        got = {int(x["n"]): x for x in data.get("stories", [])}
    except Exception as ex:
        print("AI rewrite skipped:", ex)
        return False
    changed = 0
    for s in post["stories"]:
        x = got.get(s["n"]) or {}
        src = s["orig_title"] + " " + s["orig_summary"]
        h, c = (x.get("headline") or "").strip(), (x.get("context") or "").strip()
        if _valid(h, src):
            s["headline"] = h
            changed += 1
        if c and _valid(c, src) and len(c) <= 160:
            s["context"] = c
    print(f"AI rewrite: {changed}/{len(post['stories'])} headlines in our own words")
    return changed > 0
