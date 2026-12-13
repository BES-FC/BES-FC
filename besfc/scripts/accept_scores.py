# Usage: accept_scores.py <new.json> <scores.json> -- keeps the new scores only if every European league came back with events
# (MLS may be empty in its off-season, so it is not required).
import json, sys, shutil
try:
    new = json.load(open(sys.argv[1]))
    ok = all(len(l.get("events") or []) > 0 for l in new["leagues"] if l["name"] != "MLS")
except Exception as ex:
    print("unreadable", ex); ok = False
if ok:
    shutil.move(sys.argv[1], sys.argv[2]); print("scores updated")
else:
    print("kept previous scores")
