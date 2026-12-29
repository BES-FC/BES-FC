# Writes the post queue page (index.html): every recent post with its slides, caption and status,
# so posts can be checked on a phone and, if needed, saved and posted by hand.
import html

e = html.escape
LABEL = {"results": "Results", "fixtures": "Fixtures", "tables": "Tables", "headlines": "Headlines", "rumours": "Rumour mill"}
STATUS = {"preview": ("Ready to post by hand", "#b3a8c7"), "drafted": ("Waiting in Publer drafts", "#18c5ff"),
          "scheduled": ("Scheduled in Publer", "#c6ff00"), "failed": ("Not sent, see note", "#ff3d7f")}


def imgs(paths, alt):
    return "".join(f'<a href="{e(p)}" download><img loading="lazy" src="{e(p)}" alt="{e(alt)} slide {i + 1}"></a>' for i, p in enumerate(paths))


def card(p):
    label, colour = STATUS.get(p.get("status"), ("", "#b3a8c7"))
    title = LABEL.get(p["type"], p["type"].title()) + (f" · {p['league']}" if p.get("league") else "")
    when = f"<span>Goes out {e(p['when_label'])}</span>" if p.get("when_label") and p.get("status") in ("scheduled", "drafted") else ""
    srcs = ""
    if p.get("sources"):
        srcs = "<details><summary>Original stories</summary><ol>" + "".join(
            f'<li><a href="{e(s["link"])}" target="_blank" rel="noopener">{e(s["title"])}</a> <small>{e(s["source"])}</small></li>' for s in p["sources"]) + "</ol></details>"
    tabs, panes = [], []
    for k, name in (("ig", "Instagram 4:5"), ("tt", "TikTok 9:16")):
        if p.get(k):
            tabs.append(f'<button data-k="{k}" aria-pressed="{str(not tabs).lower()}">{name}</button>')
            panes.append(f'<div class="strip" data-k="{k}" {"" if len(panes) == 0 else "hidden"}>{imgs(p[k], title)}</div>')
    note = f'<p class="note">{e(p["message"])}</p>' if p.get("message") else ""
    return f"""<article>
<header><h2>{e(title)}</h2><span class="st" style="--c:{colour}">{e(label)}</span></header>
<div class="meta"><span>Made {e(p.get('created_label', ''))}</span>{when}</div>{note}
<div class="tabs">{''.join(tabs)}</div>{''.join(panes)}
<div class="cap"><div class="caph"><b>Caption</b><button class="copy">Copy caption</button></div><pre>{e(p.get('caption', ''))}</pre></div>
<div class="cap small"><div class="caph"><b>TikTok title</b><button class="copy">Copy</button></div><pre>{e(p.get('tiktok_title', ''))}</pre></div>
{srcs}</article>"""


def write(path, manifest, cfg):
    posts = sorted(manifest, key=lambda p: p.get("created", ""), reverse=True)
    body = "".join(card(p) for p in posts) or '<p class="empty">No posts yet. The next run will add them here.</p>'
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<meta name="theme-color" content="#12061f"><title>BES FC · Social post queue</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Anton&family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:#0d0718;color:#f4efff;font:16px/1.5 Inter,system-ui,sans-serif}}
.top{{background:#12061f;padding:18px max(16px,4vw);border-bottom:4px solid #7b2ff7}}.top h1{{font:400 34px/1.1 Anton,Impact,sans-serif;margin:0}}
.top p{{margin:6px 0 0;color:#b3a8c7;font-size:15px}}main{{max-width:900px;margin:0 auto;padding:16px max(12px,3vw) 60px;display:grid;gap:18px}}
article{{background:#171026;border:1px solid #2a1f3d;border-radius:16px;padding:16px}}
header{{display:flex;justify-content:space-between;gap:10px;align-items:center;flex-wrap:wrap}}h2{{font:400 26px/1.1 Anton,Impact,sans-serif;margin:0}}
.st{{font-weight:800;font-size:13px;color:#12061f;background:var(--c);border-radius:999px;padding:4px 10px}}
.meta{{display:flex;gap:14px;flex-wrap:wrap;color:#b3a8c7;font-size:14px;margin-top:4px}}.note{{color:#ffd1e1;font-size:14px;margin:8px 0 0}}
.tabs{{display:flex;gap:8px;margin:12px 0 8px}}.tabs button,.copy{{font:700 14px Inter,sans-serif;border:2px solid #7b2ff7;background:transparent;color:#f4efff;border-radius:999px;padding:6px 12px;min-height:36px;cursor:pointer}}
.tabs button[aria-pressed=true]{{background:#7b2ff7}}
.strip{{display:flex;gap:8px;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:6px}}.strip[hidden]{{display:none}}.strip a{{flex:none;scroll-snap-align:start}}
.strip img{{display:block;height:300px;width:auto;border-radius:10px;background:#12061f}}
.cap{{margin-top:12px;background:#0d0718;border-radius:12px;padding:10px 12px}}.caph{{display:flex;justify-content:space-between;align-items:center;gap:8px}}
pre{{white-space:pre-wrap;font:15px/1.5 Inter,sans-serif;margin:8px 0 0}}.cap.small pre{{font-weight:600}}
details{{margin-top:10px}}summary{{cursor:pointer;font-weight:700}}details a{{color:#c6ff00}}details small{{color:#b3a8c7}}.empty{{color:#b3a8c7}}
</style></head><body>
<div class="top"><h1>BES FC · Social post queue</h1><p>Posts made in the last {int(cfg.get('queue_days', 3))} days. Tap a slide to save it. Times are {e(cfg.get('tz_label', 'ET'))}.</p></div>
<main>{body}</main>
<script>
document.querySelectorAll('article').forEach(a=>{{
  a.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{{
    a.querySelectorAll('.tabs button').forEach(x=>x.setAttribute('aria-pressed',x===b));
    a.querySelectorAll('.strip').forEach(s=>s.hidden=s.dataset.k!==b.dataset.k);
  }});
  a.querySelectorAll('.copy').forEach(b=>b.onclick=async()=>{{
    const t=b.closest('.cap').querySelector('pre').innerText;
    try{{await navigator.clipboard.writeText(t);b.textContent='Copied'}}catch(err){{b.textContent='Select and copy'}}
    setTimeout(()=>b.textContent=b.textContent==='Copied'?(b.closest('.small')?'Copy':'Copy caption'):b.textContent,1500);
  }});
}});
</script></body></html>"""
    open(path, "w").write(page)
