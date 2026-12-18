# BES FC social posts

This folder turns the site's own data into Instagram carousels and TikTok photo posts, three times a day, and sends them to Publer so they go out on both accounts.

Every post is a designed BES FC card with our own text. Scores, fixtures and tables come from TheSportsDB (facts, laid out in our design). Headlines are credited to the outlet that reported them, and publisher photos are never used. This keeps the account clear of Instagram's and TikTok's rules against reposted, unoriginal content.

## What gets posted

| Post | When | Slides |
| --- | --- | --- |
| Results, one per league | After a league's round of games has finished | Cover with the standout result, all scores, follow card |
| Today in football | Once a day, morning run | Up to 5 credited headlines, one club per story |
| This weekend | Thursdays | Every kick-off for the next 5 days, in ET |
| Top of the table | Mondays | Top 5 in each league |
| Rumour mill (off by default) | Daily if switched on | Unconfirmed transfer talk, clearly labelled and credited |

Runs happen at 06:05 ET daily, 13:35 ET on weekends and 18:35 ET daily (`.github/workflows/social.yml`). A post is never made twice. Each run sends at most 6 posts, spaced an hour apart; anything extra waits for the next run.

## The post queue page

Every post, with its slides, caption and status, appears at **https://bes-fc.github.io/BES-FC/social/** for 3 days. Use it to check posts on your phone. Before Publer is connected, you can also post from it by hand: tap a slide to save it, and copy the caption.

## Setup

**1. Try it in preview mode (no accounts needed).**
On GitHub, open **Actions → Social posts → Run workflow** and run it. A few minutes later the queue page shows the posts it would have made. Nothing is sent anywhere in preview mode.

**2. Connect your accounts in Publer.**
- Switch Instagram to a Business account and link it to a Facebook Page. Switch TikTok to a Business account.
- Subscribe to Publer's Business plan (the API needs it) and connect both accounts.
- In Publer, go to **Settings → Access & Login → API Keys** and create a key with the Workspaces, Accounts, Posts and Media permissions.

**3. Add the key to GitHub.**
In the repository, open **Settings → Secrets and variables → Actions → New repository secret** and add `PUBLER_API_KEY`.
Then run **Actions → Social posts → Run workflow** with task **list-accounts**. The log prints your workspace and account IDs. Add them as three more secrets:

| Secret | Value |
| --- | --- |
| `PUBLER_WORKSPACE_ID` | the workspace ID |
| `PUBLER_INSTAGRAM_ID` | the Instagram account ID |
| `PUBLER_TIKTOK_ID` | the TikTok account ID |

**4. Start with drafts.**
In `social/config.json`, change `"mode": "preview"` to `"mode": "draft"`. Posts now arrive in Publer as drafts with a time already set. Check them in the Publer app and approve the ones you're happy with.

**5. Go automatic when you trust it.**
After a few weeks of clean drafts, change the mode to `"schedule"`. Posts are then scheduled and published without a review step. You can switch back at any time, or use the Run workflow menu to override the mode for a single run.

**6. Optional: headlines in our own words.**
Add an `ANTHROPIC_API_KEY` secret and each headline card is rewritten in plain language with a short line of context. The rewrite is checked before use: if it adds any number that isn't in the original story, or breaks the house style, the original headline is kept.

Also set the link in your Instagram and TikTok bios to https://bes-fc.github.io/BES-FC/, since the captions point people there.

## Settings (`social/config.json`)

| Setting | What it does |
| --- | --- |
| `mode` | `preview`, `draft` or `schedule` |
| `timezone`, `tz_label` | Kick-off times and dates on the slides |
| `handle` | Your @handle, shown at the bottom of every slide once set |
| `leagues` | Which leagues get posts |
| `posts.*.enabled` | Turn each post type on or off (rumours are off by default) |
| `posts.fixtures.weekday`, `posts.tables.weekday` | Which day those weekly posts go out |
| `posts.headlines.count` | Stories per daily digest |
| `max_posts_per_run`, `spacing_minutes`, `first_post_delay_minutes` | How many posts per run and how far apart they go out |
| `use_badges` | Show club crests on slides; set to `false` to use coloured initials instead |
| `tiktok.privacy`, `tiktok.allow_comments`, `tiktok.auto_add_music` | TikTok post settings |
| `hashtags` | Hashtags per league, for headlines (`_headlines`) and on every post (`_all`) |
| `queue_days` | How long posts stay on the queue page |

## How it works

- `scripts/plan.py` reads the live site data (`live.json`) and decides what to post.
- `scripts/slides.py` and `slides.css` lay out the slides; `scripts/render.py` saves them as JPEGs with headless Chromium, at 1080×1350 for Instagram and 1080×1920 for TikTok (with space left for TikTok's on-screen buttons).
- `scripts/captions.py` writes the captions and the optional AI rewrite.
- `scripts/publer.py` uploads the slides and creates the posts in Publer.
- `scripts/run.py` runs the steps in order and updates the queue page.
- The queue (images, captions and a record of what has been posted) lives on the `social-queue` branch, which is replaced on every run so the main branch never fills up with images. The live site job copies it to `/social/`.

To test locally: `pip install playwright && python -m playwright install chromium`, then
`SOCIAL_OFFLINE=1 python3 -I social/scripts/run.py --queue /tmp/queue` and open `/tmp/queue/index.html`.
Add `--dry` to see the plan and captions without rendering, or set `SOCIAL_NOW=2026-12-17T11:05:00Z` to pretend it is another day.

Fonts: Anton and Inter, both under the SIL Open Font License (see `fonts/`).
