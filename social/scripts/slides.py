# Turns a planned post into an HTML page of slides (one <section class="slide"> per image).
import html, os
from common import SOCIAL, BESFC, LEAGUE_COLOURS, file_uri, badge_uri, short_name

FONT_FACES = [("Anton", 400, "anton-latin-400-normal", "latin"), ("Anton", 400, "anton-latin-ext-400-normal", "ext")] + \
    [("Inter", w, f"inter-latin-{w}-normal", "latin") for w in (400, 500, 600, 700, 800)] + \
    [("Inter", w, f"inter-latin-ext-{w}-normal", "ext") for w in (400, 500, 600, 700, 800)]
RANGES = {"latin": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
          "ext": "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"}

_head = None


def head():
    global _head
    if _head is None:
        faces = "".join(
            f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;font-display:block;"
            f"src:url({file_uri(os.path.join(SOCIAL, 'fonts', f + '.woff2'))}) format('woff2');unicode-range:{RANGES[r]}}}\n"
            for fam, w, f, r in FONT_FACES)
        css = open(os.path.join(SOCIAL, "slides.css")).read()
        _head = f"<style>{faces}{css}</style>"
    return _head


_logo = None


def logo():
    global _logo
    if _logo is None:
        _logo = file_uri(os.path.join(BESFC, "logo.png"))
    return _logo


FIT_JS = """
<script>
function fitW(el,min){let s=parseFloat(getComputedStyle(el).fontSize);let n=0;while(el.scrollWidth>el.clientWidth+1&&s>min&&n<200){s-=1;el.style.fontSize=s+'px';n++}}
window.fitAll=function(){
  document.querySelectorAll('.row .nm,.tbl .nm,.mega .ln,.sub,.fx .vs').forEach(e=>fitW(e,14));
  document.querySelectorAll('.slide').forEach(sl=>{
    const b=sl.querySelector('.body');if(!b)return;
    const shrink=[...sl.querySelectorAll('.hl,.ctx,.mega .ln')];let n=0;
    while(b.scrollHeight>b.clientHeight+1&&n<120){shrink.forEach(e=>{const s=parseFloat(getComputedStyle(e).fontSize);if(s>24)e.style.fontSize=(s*0.97)+'px'});n++}
  });
  document.body.dataset.fitted='1';
};
</script>"""

e = html.escape


def initials(name):
    words = [w for w in name.replace(".", " ").split() if w[:1].isalpha() and w.upper() not in ("FC", "AFC", "CF", "SC", "AC", "CD", "RCD", "UD", "SD", "THE", "DE", "1.")]
    if not words:
        return name[:2].upper()
    if len(words) == 1:
        return words[0][:3].upper()
    return (words[0][0] + words[1][0]).upper()


def team_img(name, tid, teams, cfg):
    uri = badge_uri(tid) if cfg.get("use_badges", True) else None
    if uri:
        return f'<img src="{uri}" alt="">'
    colour = ((teams.get(tid) or {}).get("strColour1") or "#3a2a57") if tid else "#3a2a57"
    return f'<span class="ini" style="--c:{e(colour)}">{e(initials(name))}</span>'


def frame(inner, *, lg, pill, pill_cls="", page, total, cfg, body_cls=""):
    handle = cfg.get("handle") or ""
    left = e(handle) if handle else "Breathe. Eat. Sleep. Football."
    return (f'<section class="slide" style="--lg:{lg}">'
            f'<div class="top"><div class="crest"><img src="{logo()}" alt=""></div>'
            f'<div class="brand">BES FC<small>Breathe Eat Sleep Football Community</small></div>'
            f'<div class="pill {pill_cls}">{e(pill)}</div></div>'
            f'<div class="body {body_cls}">{inner}</div>'
            f'<div class="foot"><span>{left}</span><span class="pg">{page} / {total}</span></div></section>')


def mega(lines, cls=""):
    return f'<div class="mega {cls}">' + "".join(f'<div class="ln" style="white-space:nowrap">{e(l)}</div>' for l in lines) + "</div>"


def match_row(m, teams, cfg):
    hs, as_ = m.get("hs"), m.get("as")
    done = hs is not None and as_ is not None
    hw = done and int(hs) > int(as_)
    aw = done and int(as_) > int(hs)
    hcls = "" if not done or hw or not aw else "lost"
    acls = "" if not done or aw or not hw else "lost"
    note = "" if m.get("status") in ("FT", "Match Finished", None) else f"<small>{e(m['status'])}</small>"
    return (f'<div class="row"><div class="team {hcls}">{team_img(m["home"], m.get("home_id"), teams, cfg)}<span class="nm">{e(short_name(m["home"]))}</span></div>'
            f'<div class="score">{e(str(hs))}-{e(str(as_))}{note}</div>'
            f'<div class="team away {acls}">{team_img(m["away"], m.get("away_id"), teams, cfg)}<span class="nm">{e(short_name(m["away"]))}</span></div></div>')


def feature(m, teams, cfg):
    return (f'<div class="feature"><div class="side">{team_img(m["home"], m.get("home_id"), teams, cfg)}<div class="nm" style="white-space:normal">{e(short_name(m["home"]))}</div></div>'
            f'<div class="big">{e(str(m["hs"]))}-{e(str(m["as"]))}</div>'
            f'<div class="side">{team_img(m["away"], m.get("away_id"), teams, cfg)}<div class="nm" style="white-space:normal">{e(short_name(m["away"]))}</div></div></div>')


def fixture_row(m, teams, cfg):
    return (f'<div class="fx"><div class="ko">{e(m["time"])}<small>{e(m["day"])}</small></div>'
            f'<div class="vs">{team_img(m["home"], m.get("home_id"), teams, cfg)}<span class="nm">{e(short_name(m["home"]))}</span>'
            f'<span class="v">v</span>{team_img(m["away"], m.get("away_id"), teams, cfg)}<span class="nm">{e(short_name(m["away"]))}</span></div></div>')


def table_html(rows, teams, cfg):
    trs = []
    for i, r in enumerate(rows):
        trs.append(f'<tr class="{"lead" if i == 0 else ""}"><td>{e(str(r["rank"]))}</td>'
                   f'<td class="tm"><div>{team_img(r["team"], r.get("team_id"), teams, cfg)}<span class="nm">{e(short_name(r["team"]))}</span></div></td>'
                   f'<td>{e(str(r.get("played") or ""))}</td><td>{e(fmt_gd(r.get("gd")))}</td><td>{e(str(r.get("pts") or ""))}</td></tr>')
    return ('<table class="tbl"><thead><tr><th></th><th class="tm">Club</th><th>P</th><th>GD</th><th>Pts</th></tr></thead><tbody>'
            + "".join(trs) + "</tbody></table>")


def fmt_gd(gd):
    try:
        g = int(gd)
        return f"+{g}" if g > 0 else str(g)
    except (TypeError, ValueError):
        return str(gd or "")


def slide_inner(s, teams, cfg):
    k = s["kind"]
    if k == "cover":
        out = f'<div class="kicker">{e(s["kicker"])}</div>' + mega(s["mega"], s.get("mega_cls", ""))
        if s.get("sub"):
            out += f'<div class="sub"><span class="bar"></span>{e(s["sub"])}</div>'
        if s.get("feature"):
            out += feature(s["feature"], teams, cfg)
        if s.get("swipe"):
            out += f'<div class="swipe">{s["swipe"]}</div>'  # already escaped by the planner
        return out, ""
    if k == "results":
        head = f'<div class="kicker">{e(s["kicker"])}</div>'
        return head + '<div class="rows">' + "".join(match_row(m, teams, cfg) for m in s["rows"]) + "</div>", ""
    if k == "fixtures":
        head = f'<div class="sub"><span class="bar"></span>{e(s["league"])}</div><div class="kicker">{e(s["kicker"])}</div>'
        return head + '<div class="rows compact">' + "".join(fixture_row(m, teams, cfg) for m in s["rows"]) + "</div>", ""
    if k == "table":
        head = f'<div class="sub"><span class="bar"></span>{e(s["league"])}</div><div class="kicker">{e(s["kicker"])}</div>'
        return head + table_html(s["rows"], teams, cfg) + f'<div class="note">{e(s.get("note", ""))}</div>', ""
    if k == "story":
        chips = []
        if s.get("rumour"):
            chips.append('<span class="chip warn">Unconfirmed</span>')
        chips.append(f'<span class="chip">{e(s["source"])}</span>')
        by_name = s.get("team_ids", {})
        for t in s.get("teams", [])[:2]:
            chips.append(f'<span class="chip team">{team_img(t, by_name.get(t), teams, cfg)}{e(short_name(t))}</span>')
        out = f'<div class="num">{s["n"]:02d}</div><div class="chips">{"".join(chips)}</div><div class="hl">{e(s["headline"])}</div>'
        if s.get("context"):
            out += f'<div class="ctx">{e(s["context"])}</div>'
        verb = "Reported by" if s.get("rumour") else "Source:"
        out += f'<div class="credit">{verb} <b>{e(s["source"])}</b>. Full story linked on {e(cfg.get("site_label", "our site"))}</div>'
        return out, ""
    if k == "end":
        out = (f'<div class="bigcrest"><img src="{logo()}" alt=""></div>' + mega(["Breathe. Eat.", "Sleep. Football."]) +
               f'<p>{e(s.get("line", "Results, fixtures and headlines every day."))}<br><b>Follow BES FC</b> · full scores at the link in bio</p>')
        return out, "end"
    raise ValueError(k)


def build_page(post, fmt, teams, cfg):
    total = len(post["slides"])
    parts = []
    for i, s in enumerate(post["slides"]):
        inner, body_cls = slide_inner(s, teams, cfg)
        lg = s.get("lg") or LEAGUE_COLOURS.get(post.get("league") or "", "#7b2ff7")
        pill, pill_cls = s.get("pill") or post.get("pill") or "BES FC", s.get("pill_cls", "")
        parts.append(frame(inner, lg=lg, pill=pill, pill_cls=pill_cls, page=i + 1, total=total, cfg=cfg, body_cls=body_cls))
    return f'<!DOCTYPE html><html><head><meta charset="utf-8">{head()}</head><body class="{fmt}">' + "".join(parts) + FIT_JS + "</body></html>"
