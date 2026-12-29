# Publer API client: uploads slide images and creates Instagram carousel + TikTok photo posts (as drafts or scheduled).
# Docs: https://publer.com/docs  (API needs a Publer Business or Enterprise plan)
#
# Find your account IDs:   PUBLER_API_KEY=... python3 -I social/scripts/publer.py accounts
import json, os, sys, time, urllib.error, urllib.request, uuid

BASE = os.environ.get("PUBLER_BASE", "https://app.publer.com/api/v1")


class PublerError(Exception):
    pass


class Publer:
    def __init__(self, key, workspace=None):
        self.key, self.workspace, self._last = key, workspace, 0.0

    def _req(self, method, path, body=None, raw=None, ctype="application/json", workspace=True):
        wait = 1.3 - (time.time() - self._last)  # stay under 100 requests per 2 minutes
        if wait > 0:
            time.sleep(wait)
        headers = {"Authorization": f"Bearer-API {self.key}", "Accept": "application/json"}
        if workspace and self.workspace:
            headers["Publer-Workspace-Id"] = self.workspace
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
        if data is not None:
            headers["Content-Type"] = ctype
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
        for attempt in range(3):
            self._last = time.time()
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    txt = r.read().decode() or "{}"
                    return json.loads(txt)
            except urllib.error.HTTPError as ex:
                msg = ex.read().decode(errors="replace")[:500]
                if ex.code == 429 and attempt < 2:
                    time.sleep(30)
                    continue
                raise PublerError(f"{method} {path} -> HTTP {ex.code}: {msg}")
            except urllib.error.URLError as ex:
                if attempt < 2:
                    time.sleep(5)
                    continue
                raise PublerError(f"{method} {path} -> {ex}")

    def me(self):
        return self._req("GET", "/me", workspace=False)

    def workspaces(self):
        d = self._req("GET", "/workspaces", workspace=False)
        return d if isinstance(d, list) else d.get("workspaces") or d.get("data") or []

    def accounts(self):
        d = self._req("GET", "/accounts")
        return d if isinstance(d, list) else d.get("accounts") or d.get("data") or []

    def upload(self, path):
        boundary = "----besfc" + uuid.uuid4().hex
        name = os.path.basename(path)
        parts = []
        for k, v in (("in_library", "false"),):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: image/jpeg\r\n\r\n'.encode())
        parts.append(open(path, "rb").read())
        parts.append(f"\r\n--{boundary}--\r\n".encode())
        d = self._req("POST", "/media", raw=b"".join(parts), ctype=f"multipart/form-data; boundary={boundary}")
        d = d.get("data", d) if isinstance(d, dict) else d
        if not isinstance(d, dict) or not d.get("id"):
            raise PublerError(f"upload of {name} returned no media id: {str(d)[:300]}")
        return d

    def schedule(self, bulk):
        d = self._req("POST", "/posts/schedule", body={"bulk": bulk})
        job = d.get("job_id") or (d.get("data") or {}).get("job_id")
        if not job:
            raise PublerError(f"no job_id in response: {str(d)[:300]}")
        return job

    def job(self, job_id, timeout=180):
        t0, last = time.time(), {}
        while time.time() - t0 < timeout:
            d = self._req("GET", f"/job_status/{job_id}")
            last = d.get("data", d) if isinstance(d.get("data"), dict) and "status" in d.get("data", {}) else d
            st = last.get("status")
            if st in ("complete", "completed", "failed", "interrupted"):
                return last
            time.sleep(3)
        last["status"] = last.get("status") or "timeout"
        return last


def failures_of(job):
    p = job.get("payload") or job.get("result") or {}
    f = p.get("failures") if isinstance(p, dict) else None
    out = []
    if isinstance(f, dict):
        for v in f.values():
            for item in (v if isinstance(v, list) else [v]):
                if isinstance(item, dict):
                    out.append(f"{item.get('provider') or item.get('account_name') or 'account'}: {item.get('message') or item}")
                else:
                    out.append(str(item))
    elif isinstance(f, list):
        out = [str(x) for x in f]
    return out


def publish(post, files, cfg, mode, when_utc):
    """Upload the slides and create the post in Publer. Returns (status, message)."""
    key = os.environ.get("PUBLER_API_KEY")
    if not key:
        return "preview", "Publer is not connected yet (add the PUBLER_API_KEY secret), so this post was only rendered."
    client = Publer(key, os.environ.get("PUBLER_WORKSPACE_ID") or None)
    if not client.workspace:
        ws = client.workspaces()
        if not ws:
            return "failed", "No Publer workspace found for this API key."
        client.workspace = str(ws[0].get("id"))
    ig_id, tt_id = os.environ.get("PUBLER_INSTAGRAM_ID"), os.environ.get("PUBLER_TIKTOK_ID")
    use_ig = bool(ig_id) and cfg.get("instagram", {}).get("enabled", True) and files.get("ig")
    use_tt = bool(tt_id) and cfg.get("tiktok", {}).get("enabled", True) and files.get("tt")
    if not (use_ig or use_tt):
        return "preview", "No Publer account IDs set (PUBLER_INSTAGRAM_ID / PUBLER_TIKTOK_ID), so nothing was sent."
    when = when_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    networks, accounts = {}, []
    if use_ig:
        media = [{"id": client.upload(f)["id"], "type": "photo"} for f in files["ig"][:10]]
        networks["instagram"] = {"type": "photo", "text": post["caption"], "media": media}
        accounts.append({"id": ig_id, "scheduled_at": when})
    if use_tt:
        tc = cfg.get("tiktok", {})
        media = [{"id": client.upload(f)["id"], "type": "photo"} for f in files["tt"][:35]]
        networks["tiktok"] = {"type": "photo", "title": post["tiktok_title"], "text": post["caption"], "media": media,
                              "details": {"privacy": tc.get("privacy", "PUBLIC_TO_EVERYONE"), "comment": bool(tc.get("allow_comments", True)),
                                          "auto_add_music": bool(tc.get("auto_add_music", True)), "promotional": False, "paid": False,
                                          "reminder": False}}
        accounts.append({"id": tt_id, "scheduled_at": when})
    state = "scheduled" if mode == "schedule" else "draft"
    job = client.job(client.schedule({"state": state, "posts": [{"networks": networks, "accounts": accounts}]}))
    fails = failures_of(job)
    if job.get("status") not in ("complete", "completed") or fails:
        return "failed", "; ".join(fails) or f"Publer job ended with status {job.get('status')}"
    where = " + ".join(n for n, u in (("Instagram", use_ig), ("TikTok", use_tt)) if u)
    return ("scheduled" if state == "scheduled" else "drafted"), f"{where} via Publer"


def main():
    if len(sys.argv) < 2 or sys.argv[1] != "accounts":
        print("usage: publer.py accounts")
        return 2
    key = os.environ.get("PUBLER_API_KEY")
    if not key:
        print("Set PUBLER_API_KEY first (Publer > Settings > Access & Login > API Keys).")
        return 1
    c = Publer(key)
    ws = c.workspaces()
    if not ws:
        print("No workspaces returned for this key.")
        return 1
    for w in ws:
        c.workspace = str(w.get("id"))
        print(f"\nWorkspace: {w.get('name')}   ->  PUBLER_WORKSPACE_ID = {w.get('id')}")
        for a in c.accounts():
            hint = {"instagram": "PUBLER_INSTAGRAM_ID", "tiktok": "PUBLER_TIKTOK_ID"}.get(a.get("provider"), "")
            print(f"  {a.get('provider'):<10} {a.get('type') or '':<12} {a.get('name')}   id = {a.get('id')}   {('->  ' + hint) if hint else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
