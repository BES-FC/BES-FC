# Usage: accept_scores.py <new.json> <scores.json>
# Merges league by league: a league that came back with events replaces the old copy, a league that came back
# empty (TheSportsDB rate limit, network blip) keeps its previous events, so one bad fetch never freezes the others.
# MLS may be legitimately empty in its off-season, so an empty MLS replaces the old one only if the old one is empty too.
import json, sys, os
try:
    new = json.load(open(sys.argv[1]))
except Exception as ex:
    print("unreadable", ex); print("kept previous scores"); sys.exit(0)
try:
    old = json.load(open(sys.argv[2]))
except Exception:
    old = {"leagues": []}
prev = {l.get("id"): l for l in old.get("leagues", [])}
merged, fresh = [], 0
for l in new.get("leagues", []):
    p = prev.get(l.get("id"))
    if l.get("events") or not p:
        merged.append(l); fresh += 1
    else:
        if not l.get("table"): l["table"] = p.get("table", [])
        l["events"] = p.get("events", [])
        merged.append(l); print("kept previous", l.get("name"))
if fresh:
    new["leagues"] = merged
    json.dump(new, open(sys.argv[2], "w")); print("scores updated", fresh, "of", len(merged), "leagues fresh")
else:
    print("kept previous scores")
try: os.remove(sys.argv[1])
except Exception: pass
