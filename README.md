# BES FC — Breathe Eat Sleep Football Community

Fan site with live scores and news for MLS, Premier League, La Liga, Bundesliga and Serie A.

Live site: https://bes-fc.github.io/BES-FC/

- `.github/workflows/live.yml` runs every 5 minutes: fetches scores (TheSportsDB) and headlines (publisher RSS), rebuilds the page and publishes it to GitHub Pages. Open pages pick up new data from `live.json` every minute.
- `.github/workflows/daily.yml` runs once a day: refreshes club details, badges and a few free-licence stadium photos from Wikimedia Commons, and saves them here.
- `besfc/template.html` is the page; `besfc/scripts/` are the data scripts.

BES FC is a fan community and is not affiliated with any club or league.
