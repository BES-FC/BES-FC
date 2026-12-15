// BES FC TikTok videos built from the site's own feeds (scores.json + news.json).
// Usage: node social/tiktok/make_tiktok.js <besfc_dir> <out_dir> [name filter]
// Writes 1080x1920 30fps silent MP4s, still-image carousels in photos/<name>/ (PHOTOS_ONLY=1 skips video), plus captions.md (add music inside TikTok).
// Colours follow the logo: purple #b562d8, lilac #e6ccf5, white on deep purple-black.
// Backgrounds: free Unsplash photos in social/tiktok/backgrounds/ (see CREDITS.md), tinted purple.
// Rules: no club photos or badges, headlines credited to their publisher, rumours labelled.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const bgPhoto = (n) => 'data:image/jpeg;base64,' + fs.readFileSync(path.join(__dirname, 'backgrounds', n + '.jpg')).toString('base64');

const BES = process.argv[2] || 'besfc';
const OUT = process.argv[3] || '/tmp/tiktok';
const ONLY = process.argv[4];
const FPS = 30;
const HANDLES = 'TikTok @besfc · IG @besfootballcommunity';
const logo = 'data:image/png;base64,' + fs.readFileSync(path.join(BES, 'logo.png')).toString('base64');
const scores = JSON.parse(fs.readFileSync(path.join(BES, 'scores.json'), 'utf8'));
const news = JSON.parse(fs.readFileSync(path.join(BES, 'news.json'), 'utf8'));

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const noEmoji = (s) => s.replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, '').trim();
const goals = (e) => [+e.intHomeScore, +e.intAwayScore];
const fmtDay = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

// Results window: the last 4 days that have finished matches.
const finished = scores.leagues.flatMap((l) => l.events.filter((e) => e.strStatus === 'FT' && e.intHomeScore != null).map((e) => ({ ...e, league: l.name })));
const lastDay = finished.map((e) => e.dateEvent).sort().pop();
const since = lastDay ? new Date(Date.parse(lastDay) - 3 * 864e5).toISOString().slice(0, 10) : '';
const recent = finished.filter((e) => e.dateEvent >= since);
const range = recent.length ? `${fmtDay(recent.map((e) => e.dateEvent).sort()[0])} – ${fmtDay(lastDay)}` : '';

const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Anton&family=Inter:wght@400;500;600;700;800&display=swap');
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;overflow:hidden;background:#000;color:#fff;font-family:Inter,sans-serif;position:relative}
.d{font-family:Anton,Impact,sans-serif;text-transform:uppercase;line-height:.95}
.acc{color:#c98be6}
.c{position:absolute;left:0;right:0;text-align:center}
.pill{display:inline-block;background:#b562d8;color:#fff;font-weight:800;padding:24px 46px;border-radius:999px;font-size:44px;text-transform:uppercase;letter-spacing:.04em}
.tag{display:inline-block;font-weight:800;padding:12px 26px;border-radius:999px;font-size:34px;text-transform:uppercase;letter-spacing:.08em}
.logo{background:#fff;border-radius:44px;padding:26px;box-shadow:0 0 90px rgba(181,98,216,.65)}
.panel{background:rgba(18,7,26,.72);border:2px solid rgba(181,98,216,.45);border-radius:36px;padding:40px 44px}
.row{display:grid;grid-template-columns:1fr 160px 1fr;align-items:center;gap:22px;padding:22px 0;border-top:2px solid rgba(201,139,230,.3);font-size:38px;font-weight:700}
.row .h{text-align:right}.row .sc{font-family:Anton,sans-serif;font-size:60px;text-align:center;background:#fff;color:#2a0f3a;border-radius:14px}
.win{color:#d9a6f0}
#bg{position:absolute;left:-54px;top:-96px;width:1188px;height:2112px;object-fit:cover;transform-origin:50% 40%;filter:grayscale(.35) contrast(1.05)}
#tint{position:absolute;inset:0;background:#6a2a8c;mix-blend-mode:color;opacity:.75}
#shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(14,5,22,.6),rgba(14,5,22,.4) 40%,rgba(14,5,22,.7))}
.bar{position:absolute;left:0;top:0;height:12px;background:#b562d8}
`;
// Times for still images (TikTok photo carousel): cover, each slide once it has animated in, end card.
const shots = (S, seg, n, E) => [S - 0.8, ...Array.from({ length: n }, (_, i) => S + i * seg + seg * 0.8), E + 1.5];
const HELP = `
const cl=(x)=>Math.max(0,Math.min(1,x));
const r=(t,a,b)=>cl((t-a)/(b-a));
const eo=(x)=>1-Math.pow(1-x,3);
const vis=(t,a,b,f=.25)=>Math.min(r(t,a,a+f),1-r(t,b-f,b));
const $=(id)=>document.getElementById(id);
`;
const endCard = (line1, line2) => `<div id=end class=c style="top:420px;opacity:0">
  <img src="${logo}" class=logo style="width:380px">
  <div class=d style="font-size:140px;margin-top:50px">${line1}<br><span class=acc>${line2}</span></div>
  <div style="margin-top:56px"><span class=pill>Live scores · link in bio</span></div>
  <div style="font-size:34px;font-weight:600;margin-top:28px;opacity:.85">${HANDLES}</div>
</div>`;
const endSeek = (E) => `{const p=eo(r(t,${E},${E}+.4)); $('end').style.opacity=p; $('end').style.transform='scale('+(.9+.1*p)+')';}`;

// 1. Weekend round-up: every league, latest results.
function roundup() {
  const leagues = scores.leagues.map((l) => ({ name: l.name, ev: recent.filter((e) => e.league === l.name).slice(-6) })).filter((l) => l.ev.length);
  if (!leagues.length) return null;
  const all = leagues.flatMap((l) => l.ev);
  const g = all.reduce((a, e) => a + goals(e)[0] + goals(e)[1], 0);
  const seg = 2.4, S = 2.6, E = S + leagues.length * seg;
  return {
    bg: 'stadium',
    photos: shots(S, seg, leagues.length, E),
    dur: Math.ceil(E + 3),
    caption: `Every result from ${range} in ${leagues.length} leagues: ${all.length} matches, ${g} goals. Which one surprised you? Free live scores at the link in bio.\n#football #soccer #${leagues.map((l) => l.name.replace(/\s/g, '')).join(' #')} #footballtiktok #besfc`,
    html: `
    <div id=cov class=c style="top:400px">
      <div style="font-size:44px;font-weight:800;letter-spacing:.16em" class=acc>${esc(range.toUpperCase())}</div>
      <div class=d style="font-size:220px;margin-top:30px">Weekend<br>round-up</div>
      <div style="display:flex;justify-content:center;gap:80px;margin-top:60px">
        <div><div class=d style="font-size:130px">${all.length}</div><div style="font-size:36px;font-weight:600">matches</div></div>
        <div><div class=d style="font-size:130px">${g}</div><div style="font-size:36px;font-weight:600">goals</div></div></div>
    </div>
    ${leagues.map((l, i) => `<div id=L${i} style="position:absolute;left:50px;right:50px;top:300px;opacity:0" class=panel>
      <div class=d style="font-size:110px;margin-bottom:30px">${esc(l.name)}</div>
      ${l.ev.map((e, j) => { const [h, a] = goals(e);
        return `<div class=row id=L${i}r${j}><div class="h${h > a ? ' win' : ''}">${esc(e.strHomeTeam)}</div><div class=sc>${h}–${a}</div><div class="${a > h ? 'win' : ''}">${esc(e.strAwayTeam)}</div></div>`; }).join('')}
    </div>`).join('')}
    ${endCard('Never miss', 'your club')}`,
    seek: `const N=${leagues.length},S=${S},G=${seg},R=${JSON.stringify(leagues.map((l) => l.ev.length))};
    function seek(t){
      const c=eo(r(t,0,.4)); $('cov').style.opacity=vis(t,0,S,.3); $('cov').style.transform='scale('+(1.15-.15*c)+')';
      for(let i=0;i<N;i++){const a=S+i*G; $('L'+i).style.opacity=vis(t,a,a+G,.2);
        for(let j=0;j<R[i];j++){const p=eo(r(t,a+.1+j*.12,a+.4+j*.12)); const el=$('L'+i+'r'+j); el.style.opacity=p; el.style.transform='translateX('+(120*(1-p))+'px)';}}
      ${endSeek(E)}
    }`,
  };
}

// 2. Biggest wins: top 5 winning margins from the same window, counted down.
function bigWins() {
  const top = recent.filter((e) => goals(e)[0] !== goals(e)[1])
    .sort((x, y) => { const [a, b] = goals(x), [c, d] = goals(y); return Math.abs(c - d) - Math.abs(a - b) || (c + d) - (a + b); })
    .slice(0, 5).reverse();
  if (top.length < 3) return null;
  const seg = 2.3, S = 2.4, E = S + top.length * seg;
  const n = top.length;
  return {
    bg: 'crowd',
    photos: shots(S, seg, top.length, E),
    dur: Math.ceil(E + 3),
    caption: `The ${n} biggest wins from ${range}. #1 was ${top[n - 1].strHomeTeam} ${top[n - 1].intHomeScore}–${top[n - 1].intAwayScore} ${top[n - 1].strAwayTeam}. Who's next? Scores for MLS + Europe's top 5 leagues, link in bio.\n#football #soccer #footballtiktok #goals #besfc`,
    html: `
    <div id=cov class=c style="top:520px">
      <div style="font-size:44px;font-weight:800;letter-spacing:.16em" class=acc>${esc(range.toUpperCase())}</div>
      <div class=d style="font-size:240px;margin-top:30px">Top ${n}<br><span class=acc>biggest wins</span></div>
    </div>
    ${top.map((e, i) => { const [h, a] = goals(e); const w = h > a ? e.strHomeTeam : e.strAwayTeam;
      return `<div id=W${i} class=c style="top:330px;opacity:0;padding:0 70px;text-shadow:0 4px 30px rgba(0,0,0,.6)">
        <div class=d style="font-size:300px" class=acc><span class=acc>#${n - i}</span></div>
        <div style="font-size:40px;font-weight:800;letter-spacing:.14em;margin-top:20px;opacity:.8">${esc(e.league.toUpperCase())} · ${esc(fmtDay(e.dateEvent).toUpperCase())}</div>
        <div class=d style="font-size:96px;margin-top:60px">${esc(e.strHomeTeam)}</div>
        <div id=S${i} class=d style="font-size:260px;margin:20px auto;background:#fff;color:#2a0f3a;border-radius:30px;width:620px;box-shadow:0 0 80px rgba(181,98,216,.7);padding:20px 0">${h}–${a}</div>
        <div class=d style="font-size:96px">${esc(e.strAwayTeam)}</div>
        <div style="font-size:42px;font-weight:700;margin-top:50px" class=acc>${esc(w)} win by ${Math.abs(h - a)}</div>
      </div>`; }).join('')}
    ${endCard('Every goal.', 'One place.')}`,
    seek: `const N=${top.length},S=${S},G=${seg};
    function seek(t){
      const c=eo(r(t,0,.4)); $('cov').style.opacity=vis(t,0,S,.3); $('cov').style.transform='scale('+(1.2-.2*c)+')';
      for(let i=0;i<N;i++){const a=S+i*G; $('W'+i).style.opacity=vis(t,a,a+G,.2);
        const p=eo(r(t,a+.35,a+.75)); $('S'+i).style.transform='scale('+(1.6-.6*p)+')'; $('S'+i).style.opacity=p;}
      ${endSeek(E)}
    }`,
  };
}

// 3. Today's headlines: 5 newest club stories, publisher credited, rumours labelled.
function headlines() {
  const seen = new Set();
  const picks = [];
  for (const it of [...news].sort((a, b) => b.ts.localeCompare(a.ts))) {
    if (!it.teams || !it.teams.length || it.lang !== 'en') continue;
    const key = it.teams[0];
    if (seen.has(key)) continue;
    seen.add(key);
    picks.push(it);
    if (picks.length === 5) break;
  }
  if (picks.length < 3) return null;
  const seg = 3.2, S = 2.2, E = S + picks.length * seg;
  const day = new Date(picks[0].ts).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'America/Toronto' });
  const size = (s) => (s.length > 80 ? 88 : s.length > 55 ? 100 : 120);
  return {
    bg: 'floodlights',
    photos: shots(S, seg, picks.length, E),
    dur: Math.ceil(E + 3),
    caption: `Today's football headlines (${day}): ${picks.map((p) => noEmoji(p.title)).join(' | ')}. Sources: ${[...new Set(picks.map((p) => p.source))].join(', ')}. Full stories at the link in bio.\n#football #soccer #footballnews #footballtiktok #besfc`,
    sources: picks.map((p) => `${p.source}: ${p.link}`),
    html: `
    <div id=cov class=c style="top:560px">
      <div style="font-size:44px;font-weight:800;letter-spacing:.16em" class=acc>${esc(day.toUpperCase())}</div>
      <div class=d style="font-size:230px;margin-top:30px">Today in<br><span class=acc>football</span></div>
    </div>
    ${picks.map((p, i) => `<div id=N${i} style="position:absolute;left:60px;right:60px;top:520px;opacity:0" class=panel>
      <div style="display:flex;gap:18px;align-items:center">
        <span class=tag style="background:#fff;color:#2a0f3a">${i + 1} / ${picks.length}</span>
        ${p.rumour ? '<span class=tag style="background:transparent;color:#e6ccf5;border:3px dashed #e6ccf5">Rumour</span>' : '<span class=tag style="background:#b562d8;color:#fff">News</span>'}
      </div>
      <div class=d style="font-size:${size(p.title)}px;margin-top:70px;line-height:1.05">${esc(noEmoji(p.title))}</div>
      <div style="font-size:36px;font-weight:600;margin-top:60px;opacity:.75">via ${esc(p.source)}</div>
    </div>`).join('')}
    <div id=bar class=bar style="width:0"></div>
    ${endCard('Read it all', 'on BES FC')}`,
    seek: `const N=${picks.length},S=${S},G=${seg},E=${E};
    function seek(t){
      const c=eo(r(t,0,.4)); $('cov').style.opacity=vis(t,0,S,.3); $('cov').style.transform='scale('+(1.15-.15*c)+')';
      for(let i=0;i<N;i++){const a=S+i*G, p=eo(r(t,a,a+.4)); $('N'+i).style.opacity=vis(t,a,a+G,.25); $('N'+i).style.transform='translateY('+(80*(1-p))+'px)';}
      $('bar').style.width=(t>=S&&t<E?(1080*(t-S)/(E-S)):0)+'px';
      ${endSeek(E)}
    }`,
  };
}

async function render(browser, v, name) {
  const dir = fs.mkdtempSync('/tmp/tiktok-frames-');
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.setContent(`<!doctype html><meta charset=utf-8><style>${CSS}</style><body><img id=bg src="${bgPhoto(v.bg)}"><div id=tint></div><div id=shade></div>${v.html}<script>${HELP}${v.seek}
const _seek=seek; window.seek=(t)=>{document.getElementById('bg').style.transform='scale('+(1+0.08*t/${v.dur})+')'; _seek(t);};</script>`, { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);
  if (process.env.STILLS) { // preview: STILLS="1,5,9" saves stills at those seconds instead of a video
    for (const t of process.env.STILLS.split(',')) {
      await page.evaluate((t) => window.seek(t), +t);
      await page.screenshot({ path: path.join(OUT, `${name}-${t}s.jpg`), type: 'jpeg', quality: 85 });
    }
    await page.close(); fs.rmSync(dir, { recursive: true }); return;
  }
  const pdir = path.join(OUT, 'photos', name.replace(/\.mp4$/, ''));
  fs.mkdirSync(pdir, { recursive: true });
  for (const [i, t] of v.photos.entries()) {
    await page.evaluate((t) => window.seek(t), t);
    await page.screenshot({ path: path.join(pdir, `${String(i + 1).padStart(2, '0')}.jpg`), type: 'jpeg', quality: 90 });
  }
  if (process.env.PHOTOS_ONLY) { await page.close(); fs.rmSync(dir, { recursive: true }); console.log(name, 'photos'); return; }
  const n = Math.round(v.dur * FPS);
  for (let f = 0; f < n; f++) {
    await page.evaluate((t) => window.seek(t), f / FPS);
    await page.screenshot({ path: `${dir}/${String(f).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 90 });
  }
  await page.close();
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', `${dir}/%04d.jpg`,
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-preset', 'medium', '-movflags', '+faststart', path.join(OUT, name)]);
  fs.rmSync(dir, { recursive: true });
  console.log(name);
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const jobs = [['01-weekend-roundup.mp4', roundup], ['02-biggest-wins.mp4', bigWins], ['03-todays-headlines.mp4', headlines]];
  let md = `# BES FC TikTok drafts\n\nBuilt from the site feeds (scores updated ${scores.updated || 'n/a'}). Add music in TikTok.\n`;
  for (const [name, fn] of jobs) {
    if (ONLY && !name.includes(ONLY)) continue;
    const v = fn();
    if (!v) { console.log(`${name}: skipped (not enough data)`); continue; }
    await render(browser, v, name);
    md += `\n## ${name}\n\n${v.caption}\n`;
    if (v.sources) md += `\nSources:\n${v.sources.map((s) => `- ${s}`).join('\n')}\n`;
  }
  fs.writeFileSync(path.join(OUT, 'captions.md'), md);
  await browser.close();
})();
