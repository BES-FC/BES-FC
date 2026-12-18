# BES FC social posting run: plan -> write captions -> render slides -> send to Publer -> update the queue page.
# Usage: python3 -I social/scripts/run.py --queue <dir>
#   <dir> holds state.json (what has been posted), posts.json, index.html and the slide images.
# Settings live in social/config.json. SOCIAL_MODE=preview|draft|schedule overrides "mode" for one run.
import argparse, datetime, json, os, shutil, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I does not add the script folder
from common import load_config, load_teams, local, now_utc, day_label, time_label  # noqa: E402
import captions, plan, publer, queue_page  # noqa: E402


def load_json(path, default):
    try:
        return json.load(open(path))
    except Exception:
        return default


def stamp(t, cfg):
    lt = local(t, cfg)
    return f"{day_label(lt)}, {time_label(lt)} {cfg.get('tz_label', 'ET')}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_queue"))
    ap.add_argument("--dry", action="store_true", help="plan and print only; render nothing, send nothing")
    a = ap.parse_args()

    cfg, teams, now = load_config(), load_teams(), now_utc()
    q = os.path.abspath(a.queue)
    os.makedirs(q, exist_ok=True)
    state = load_json(os.path.join(q, "state.json"), {})
    for k in ("events", "news", "keys"):
        state.setdefault(k, {})
    manifest = load_json(os.path.join(q, "posts.json"), [])
    print(f"mode: {cfg['mode']}   now: {stamp(now, cfg)}")

    data = plan.load_data(cfg)
    posts = plan.plan(data, state, cfg, teams, now)
    print(f"{len(posts)} post(s) planned: " + ", ".join(p["id"] for p in posts))
    if a.dry:
        for p in posts:
            captions.write(p, cfg)
            print("\n==", p["id"], f"({len(p['slides'])} slides)\n" + p["caption"])
        return 0

    today = now.strftime("%Y-%m-%d")
    renderer = None
    if posts:
        from render import Renderer
        renderer = Renderer()
    failures = 0
    try:
        for i, p in enumerate(posts):
            if p.get("stories"):
                captions.improve_stories(p, cfg)
            captions.write(p, cfg)
            rel = f"{today}/{p['id']}"
            out = os.path.join(q, rel)
            os.makedirs(out, exist_ok=True)
            files = {}
            if cfg.get("instagram", {}).get("enabled", True):
                files["ig"] = renderer.render(p, "ig", teams, cfg, out)
            if cfg.get("tiktok", {}).get("enabled", True):
                files["tt"] = renderer.render(p, "tt", teams, cfg, out)
            open(os.path.join(out, "caption.txt"), "w").write(p["caption"] + "\n")
            open(os.path.join(out, "tiktok-title.txt"), "w").write(p["tiktok_title"] + "\n")

            when = now + datetime.timedelta(minutes=cfg.get("first_post_delay_minutes", 20) + i * cfg.get("spacing_minutes", 60))
            if cfg["mode"] == "preview":
                status, msg = "preview", ""
            else:
                try:
                    status, msg = publer.publish(p, files, cfg, cfg["mode"], when)
                except Exception as ex:
                    status, msg = "failed", str(ex)[:400]
                    traceback.print_exc()
            if status == "failed":
                failures += 1
            print(f"{p['id']}: {status} {msg}")

            entry = {"id": p["id"], "type": p["type"], "league": p.get("league"), "created": now.isoformat(),
                     "created_label": stamp(now, cfg), "when_label": stamp(when, cfg), "status": status, "message": msg,
                     "caption": p["caption"], "tiktok_title": p["tiktok_title"],
                     "ig": [f"{rel}/{os.path.basename(f)}" for f in files.get("ig", [])],
                     "tt": [f"{rel}/{os.path.basename(f)}" for f in files.get("tt", [])]}
            if p.get("stories"):
                entry["sources"] = [{"title": s["orig_title"], "link": s["link"], "source": s["source"]} for s in p["stories"]]
            manifest = [m for m in manifest if m.get("id") != p["id"]] + [entry]
            # mark as done even if sending failed, so a broken post is never sent twice; it stays on the queue page
            for ev in p.get("mark_events", []):
                state["events"][ev] = today
            for n in p.get("mark_news", []):
                state["news"][n] = today
            for k in p.get("mark_keys", []):
                state["keys"][k] = today
    finally:
        if renderer:
            renderer.close()

    # keep the queue small: posts from the last few days; remember what was posted for 30 days
    keep_from = (now - datetime.timedelta(days=cfg.get("queue_days", 3))).strftime("%Y-%m-%d")
    manifest = [m for m in manifest if m.get("created", "")[:10] >= keep_from]
    for name in os.listdir(q):
        if len(name) == 10 and name[4] == "-" and os.path.isdir(os.path.join(q, name)) and name < keep_from:
            shutil.rmtree(os.path.join(q, name), ignore_errors=True)
    forget = (now - datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    for k in ("events", "news", "keys"):
        state[k] = {x: d for x, d in state[k].items() if d >= forget}

    json.dump(state, open(os.path.join(q, "state.json"), "w"), indent=0)
    json.dump(manifest, open(os.path.join(q, "posts.json"), "w"), ensure_ascii=False, indent=0)
    queue_page.write(os.path.join(q, "index.html"), manifest, cfg)
    open(os.path.join(q, ".nojekyll"), "w").close()
    print(f"queue: {len(manifest)} post(s) on the page, {failures} failed this run")
    return 1 if failures and failures == len(posts) else 0


if __name__ == "__main__":
    sys.exit(main())
