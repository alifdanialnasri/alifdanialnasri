"""Cyberpunk GitHub profile generator.

Fetches live stats from the GitHub GraphQL API, then draws every panel of the
profile as a self-contained animated SVG in ./assets and rewrites README.md.
Nothing on the profile depends on a third-party image service.

Usage:
  python tools/cyber/build.py            # fetch + render (needs a token)
  python tools/cyber/build.py --offline  # render from saved data only
  python tools/cyber/build.py --sample   # render with fake data (local preview)

Environment:
  PROFILE_TOKEN  optional classic PAT (read:user). Adds private contributions.
  GITHUB_TOKEN   provided by GitHub Actions. Public data only.

Standard library only. If the API fails, the last saved data is reused, so a
flaky API never blanks the profile.
"""
import base64
import datetime as dt
import html
import json
import os
import pathlib
import random
import sys
import textwrap
import urllib.request

# ════════════════════════════ EDIT ME ════════════════════════════
USER = "alifdanialnasri"
NAME = "ALIF DANIAL NASRI"
HANDLE = "Nyc"
TAGLINE = "> NETRUNNER // IoT · AI · FULL-STACK"
LOCATION = "MALAYSIA"

LINKS = [  # (label, value shown, url) — leave url "" to hide a link
    ("WEBSITE", "alifdanialnasri.com", "https://alifdanialnasri.com"),
    ("COMMS", "alifdanialnasri@outlook.com", "mailto:alifdanialnasri@outlook.com"),
    ("LINKEDIN", "connect", ""),  # paste your LinkedIn URL here
    ("GITHUB", "@alifdanialnasri", "https://github.com/alifdanialnasri"),
]

PROFILE = [
    ("HANDLE", "Nyc"),
    ("NAME", "Alif Danial Nasri"),
    ("SECTOR", "Malaysia"),
    ("CLASS", "IT Student -- IoT & AI"),
    ("ROLES", "OutSystems Dev | Founder @ Nyctora Tech"),
    ("MISSION", "Ship real ML/AI systems: sensor -> model -> dashboard"),
]

STATUS = [  # (label, percent, state)
    ("SleepSense FYP", 90, "BUILDING"),
    ("Self-hosted IoT grid", 70, "ONLINE"),
    ("Machine Learning", 60, "LEVELING UP"),
    ("Edge AI on MCUs", 40, "LOADING"),
]

PROJECTS = [  # title, tag, description, tech, state, repo url ("" = no link)
    ("SLEEPSENSE", "// AI + IoT sleep assistant",
     "Smart bedside device for my Final Year Project. ESP32 + environment sensors feed a PWA that tracks sleep conditions.",
     ["ESP32", "PWA", "AI"], "BUILDING", ""),
    ("DATA_STREAM", "// event-driven file pipeline",
     "Backend services that queue and process uploaded files, with a live dashboard for job status.",
     ["FastAPI", "RabbitMQ", "React"], "ONLINE", ""),
    ("IoT GRID", "// self-hosted broker node",
     "Mosquitto MQTT broker + Node-RED on my own VPS, exposed through Cloudflare Tunnel, for ESP32 testing.",
     ["MQTT", "Node-RED", "Cloudflare"], "ONLINE", ""),
    ("JOB_SCANNER", "// modular job-source connectors",
     "Connector-based job aggregator focused on Malaysian listings in Kedah and Penang.",
     ["Python", "REST API"], "BUILDING", ""),
    ("PORTFOLIO CMS", "// self-hosted dynamic CV",
     "CV website with an admin panel and drag-and-drop sections.",
     ["Node.js", "Express", "SQLite"], "ONLINE", ""),
    ("MEGA_UPLOAD", "// OutSystems large-file uploader",
     "Reusable client-action library: metadata extraction + Web Worker chunked upload for big files.",
     ["OutSystems", "JavaScript"], "ONLINE", ""),
]

STACK = [  # edit freely — only list what you actually use
    ("LANG", ["Python", "JavaScript", "C++ (Arduino)", "SQL"]),
    ("BACKEND", ["FastAPI", "Node.js", "Express", "RabbitMQ", "SQLite"]),
    ("FRONTEND", ["React", "PWA", "OutSystems", "HTML/CSS"]),
    ("IoT", ["ESP32", "Arduino", "MQTT", "Node-RED"]),
    ("AI / ML", ["RapidMiner", "Machine Learning", "Statistics"]),
    ("OPS", ["Linux VPS", "Cloudflare Tunnel", "AWS", "Git"]),
]

CERTS = [  # (name, issuer, date)
    ("Machine Learning Professional", "RapidMiner (Altair)", "OCT 2026"),
    ("Getting Started with Networking", "AWS Educate", "--"),
]
# ═════════════════════════════════════════════════════════════════

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
DATA = HERE / "data" / "stats.json"

BG, PANEL, LINE = "#0D0221", "#130632", "#2A0845"
PINK, CYAN, YELLOW = "#FF2A6D", "#05D9E8", "#F9F002"
TEXT, DIM = "#D1F7FF", "#8A7CB8"
NEON = [PINK, CYAN, YELLOW]
W = 1000
GAP_X, GAP_Y = 8, 14  # transparent margin around every panel (px, in panel units)
MONO_W = 0.54  # Share Tech Mono advance width per em


# ───────────────────────────── data ─────────────────────────────
QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}"""


def fetch(token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": f"{USER}-cyber-profile"})
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.loads(r.read())
    if res.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "?") for e in res["errors"]))
    u = res["data"]["user"]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [[d["date"], d["contributionCount"], d["contributionLevel"]]
            for w in cal["weeks"] for d in w["contributionDays"]]
    return {
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "since": u["createdAt"][:4],
        "followers": u["followers"]["totalCount"],
        "prs": u["pullRequests"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "total": cal["totalContributions"],
        "langs": langs,
        "days": days,
    }


def sample():
    rnd = random.Random(7)
    today = dt.date.today()
    start = today - dt.timedelta(days=today.weekday() + 1 + 52 * 7)
    days, levels = [], ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    for i in range((today - start).days + 1):
        c = 0 if rnd.random() < 0.55 else rnd.choice([1, 1, 2, 3, 5, 8, 13])
        days.append([str(start + dt.timedelta(days=i)), c, levels[min(4, (c + 2) // 3)] if c else "NONE"])
    return {"updated": "SAMPLE DATA", "since": "2022", "followers": 12, "prs": 9, "repos": 17,
            "stars": 6, "total": sum(d[1] for d in days),
            "langs": {"Python": 52000, "JavaScript": 41000, "C++": 18000, "HTML": 12000,
                      "TypeScript": 9000, "CSS": 4000, "Java": 3000},
            "days": days}


def streaks(days):
    counts = [c for _, c, _ in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1  # today not done yet: streak still alive from yesterday
    while i >= 0 and counts[i]:
        cur, i = cur + 1, i - 1
    return cur, longest


# ──────────────────────────── svg kit ────────────────────────────
def esc(s):
    return html.escape(str(s), quote=True)


def font(name):
    b64 = base64.b64encode((HERE / "fonts" / f"{name}.woff2").read_bytes()).decode()
    family, weight = {"orbitron-900": ("Orb", 900), "orbitron-700": ("Orb", 700),
                      "sharetechmono-400": ("STM", 400)}[name]
    return (f"@font-face{{font-family:'{family}';font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


BASE_CSS = """
.m{font-family:'STM',Consolas,Menlo,monospace}
.o{font-family:'Orb','Segoe UI',sans-serif;font-weight:700}
.fade{animation:fade .5s ease-out both}
.blink{animation:blink 1s step-end infinite}
.pulse{animation:pulse 2s ease-in-out infinite}
.scan{animation:scan 8s linear infinite}
@keyframes fade{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}
@keyframes blink{50%{opacity:0}}
@keyframes pulse{50%{opacity:.25}}
@keyframes scan{from{transform:translateY(0)}to{transform:translateY(8px)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""

DEFS = f"""
<filter id="glow" x="-20%" y="-50%" width="140%" height="200%">
  <feGaussianBlur stdDeviation="3" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="glow2" x="-20%" y="-50%" width="140%" height="200%">
  <feGaussianBlur stdDeviation="6" result="b"/>
  <feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<pattern id="lines" width="4" height="4" patternUnits="userSpaceOnUse">
  <rect width="4" height="1" fill="#ffffff" opacity=".035"/>
</pattern>
<linearGradient id="neon" x1="0" x2="1"><stop offset="0" stop-color="{PINK}"/>
  <stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{YELLOW}"/></linearGradient>
"""


def chamfer(x, y, w, h, c=16):
    return (f"M{x+c},{y} H{x+w} V{y+h-c} L{x+w-c},{y+h} H{x} V{y+c} Z")


def frame(w, h, color=PINK, c=16, fill=PANEL):
    """Panel with cut corners, neon edge, scanlines and HUD ticks."""
    p = chamfer(1.5, 1.5, w - 3, h - 3, c)
    return f"""
<path d="{p}" fill="{fill}"/>
<g class="scan"><rect x="0" y="-8" width="{w}" height="{h+16}" fill="url(#lines)"/></g>
<path d="{p}" fill="none" stroke="{color}" stroke-width="1.5" filter="url(#glow)" opacity=".9"/>
<rect x="{w-70}" y="8" width="50" height="3" fill="{color}"/>
<rect x="{w-16}" y="8" width="6" height="3" fill="{color}" class="blink"/>
<rect x="12" y="{h-11}" width="34" height="3" fill="{color}" opacity=".6"/>"""


def heading(code, title, cmd, y=40, color=PINK):
    return f"""
<g class="fade" style="animation-delay:.1s">
  <text x="28" y="{y}" class="m" font-size="15" fill="{color}">[{code}]</text>
  <text x="92" y="{y}" class="o" font-size="19" fill="{TEXT}" letter-spacing="2" filter="url(#glow)">// {esc(title)}</text>
</g>
<g class="fade" style="animation-delay:.35s">
  <text x="28" y="{y+28}" class="m" font-size="15" fill="{DIM}"><tspan fill="{CYAN}">$</tspan> {esc(cmd)}</text>
</g>"""


def svg(w, h, body, *, title, fonts=("sharetechmono-400", "orbitron-700"), css="", frame_color=PINK, framed=True):
    style = "".join(font(f) for f in fonts) + BASE_CSS + css
    inner = (frame(w, h, frame_color) if framed else "") + body
    ow, oh = w + 2 * GAP_X, h + 2 * GAP_Y
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ow}" height="{oh}" viewBox="{-GAP_X} {-GAP_Y} {ow} {oh}" role="img" aria-label="{esc(title)}">
<title>{esc(title)}</title>
<style>{style}</style>
<defs>{DEFS}</defs>
{inner}
</svg>
"""


def mono_w(text, size):
    return len(text) * size * MONO_W


def bar(x, y, w, h, pct, color, delay):
    fill = max(0.0, min(1.0, pct)) * w
    return f"""<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{LINE}"/>
<rect x="{x}" y="{y}" width="0" height="{h}" fill="{color}" filter="url(#glow)">
  <animate attributeName="width" from="0" to="{fill:.1f}" dur="1.2s" begin="{delay:.2f}s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/>
</rect>"""


# ──────────────────────────── panels ────────────────────────────
def build_header(d):
    h, hz = 330, 262  # height, horizon
    sun_r = 92
    stripes = "".join(f'<rect x="0" y="{hz-62+i*13 + i*i}" width="{W}" height="{2+i*1.6:.1f}" fill="black"/>'
                      for i in range(6))
    vlines = "".join(f'<line x1="{W/2 + (i*40)*0.18:.1f}" y1="{hz}" x2="{W/2 + i*95:.1f}" y2="{h}"/>'
                     for i in range(-12, 13))
    hlines = "".join(f'<line x1="0" y1="{hz + 4 + i*12}" x2="{W}" y2="{hz + 4 + i*12}"/>' for i in range(-1, 8))
    tag_w = mono_w(TAGLINE, 21)
    tag_x = W / 2 - tag_w / 2
    n = len(TAGLINE)
    steps = ";".join(f"{tag_w*i/n:.1f}" for i in range(n + 1))
    css = """
@keyframes ga{0%,88%,100%{transform:translate(0,0)}89%{transform:translate(-6px,2px)}91%{transform:translate(5px,-2px)}93%{transform:translate(-3px,0)}95%{transform:translate(0,0)}}
@keyframes gb{0%,88%,100%{transform:translate(0,0)}89%{transform:translate(6px,-2px)}91%{transform:translate(-5px,2px)}93%{transform:translate(3px,0)}95%{transform:translate(0,0)}}
@keyframes flick{0%{opacity:0}8%{opacity:1}12%{opacity:.2}20%{opacity:1}28%{opacity:.5}36%,100%{opacity:1}}
@keyframes floor{from{transform:translateY(0)}to{transform:translateY(12px)}}
@keyframes sweep{from{transform:translateX(-200px)}to{transform:translateX(1200px)}}
.ga{animation:ga 5s linear 1.5s infinite}.gb{animation:gb 5s linear 1.5s infinite}
.flick{animation:flick 1.1s linear .2s both}
.floor{animation:floor .9s linear infinite}
.sweep{animation:sweep 6s linear infinite}
"""
    body = f"""
<defs>
  <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{BG}"/><stop offset=".75" stop-color="#2A0845"/><stop offset="1" stop-color="#4A0E4E"/>
  </linearGradient>
  <linearGradient id="sun" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{YELLOW}"/><stop offset=".55" stop-color="#FF7B54"/><stop offset="1" stop-color="{PINK}"/>
  </linearGradient>
  <mask id="sunmask"><rect width="{W}" height="{h}" fill="white"/>{stripes}<rect y="{hz}" width="{W}" height="{h}" fill="black"/></mask>
  <clipPath id="floorclip"><rect y="{hz}" width="{W}" height="{h-hz}"/></clipPath>
  <clipPath id="typeclip"><rect x="{tag_x:.1f}" y="124" height="34" width="0">
    <animate attributeName="width" values="{steps}" dur="{n*0.045:.2f}s" begin="1s" fill="freeze" calcMode="discrete"/>
  </rect></clipPath>
  <linearGradient id="beam" x1="0" x2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/>
    <stop offset=".5" stop-color="{CYAN}" stop-opacity=".18"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient>
</defs>
<clipPath id="hclip"><rect width="{W}" height="{h}"/></clipPath>
<g clip-path="url(#hclip)">
<rect width="{W}" height="{h}" fill="url(#sky)"/>
<g opacity=".55">{''.join(f'<circle cx="{(i*137)%W}" cy="{(i*61)%170+8}" r="{1 if i%3 else 1.6}" fill="{TEXT}" class="{"pulse" if i%4==0 else ""}" style="animation-delay:{i%7*.3:.1f}s"/>' for i in range(46))}</g>
<circle cx="{W/2}" cy="{hz}" r="{sun_r+28}" fill="{PINK}" opacity=".18" filter="url(#glow2)"/>
<circle cx="{W/2}" cy="{hz}" r="{sun_r}" fill="url(#sun)" mask="url(#sunmask)"/>
<rect y="{hz}" width="{W}" height="{h-hz}" fill="{BG}"/>
<g clip-path="url(#floorclip)" stroke="{PINK}" stroke-width="1.2" opacity=".75">
  <g>{vlines}</g><g class="floor">{hlines}</g>
</g>
<line x1="0" y1="{hz}" x2="{W}" y2="{hz}" stroke="{CYAN}" stroke-width="2" filter="url(#glow)"/>
<rect class="sweep" x="0" y="0" width="160" height="{hz}" fill="url(#beam)"/>
<rect width="{W}" height="{h}" fill="url(#lines)"/>
</g>

<g class="flick" text-anchor="middle">
  <text x="{W/2}" y="98" font-family="'Orb',sans-serif" font-weight="900" font-size="58" letter-spacing="4" fill="{PINK}" opacity=".85" class="ga">{esc(NAME)}</text>
  <text x="{W/2}" y="98" font-family="'Orb',sans-serif" font-weight="900" font-size="58" letter-spacing="4" fill="{CYAN}" opacity=".85" class="gb">{esc(NAME)}</text>
  <text x="{W/2}" y="98" font-family="'Orb',sans-serif" font-weight="900" font-size="58" letter-spacing="4" fill="{TEXT}" filter="url(#glow)">{esc(NAME)}</text>
</g>
<g clip-path="url(#typeclip)">
  <text x="{tag_x:.1f}" y="148" class="m" font-size="21" fill="{CYAN}" filter="url(#glow)">{esc(TAGLINE)}</text>
</g>
<rect x="{tag_x + tag_w + 4:.1f}" y="131" width="11" height="21" fill="{YELLOW}" class="blink" opacity="0">
  <set attributeName="opacity" to="1" begin="{1 + n*0.045:.2f}s"/>
</rect>

<g class="m" font-size="13">
  <circle cx="30" cy="27" r="5" fill="{CYAN}" class="pulse" filter="url(#glow)"/>
  <text x="44" y="32" fill="{CYAN}">SYS://{esc(HANDLE.upper())}.ONLINE</text>
  <text x="{W-24}" y="32" fill="{DIM}" text-anchor="end">LOC: {esc(LOCATION)} // SYNC {esc(d['updated'][:10])}</text>
</g>
<path d="M14,48 V14 H48 M{W-48},14 H{W-14} V48 M14,{h-48} V{h-14} H48 M{W-48},{h-14} H{W-14} V{h-48}"
      fill="none" stroke="{YELLOW}" stroke-width="2" opacity=".8"/>
"""
    return svg(W, h, body, title=f"{NAME} — {TAGLINE}", fonts=("sharetechmono-400", "orbitron-900"),
               css=css, framed=False)


def build_link(label, value, color, n):
    w, h = round((W + 2 * GAP_X) / n - 2 * GAP_X), 80
    size = min(19.0, (w - 48) / (len(value) * MONO_W))
    body = f"""
<text x="24" y="34" class="o" font-size="17" letter-spacing="2" fill="{color}" filter="url(#glow)">&gt; {esc(label)}</text>
<text x="24" y="60" class="m" font-size="{size:.1f}" fill="{TEXT}">{esc(value)}</text>"""
    return svg(w, h, body, title=f"{label}: {value}", frame_color=color)


def build_profile():
    key_w = max(len(k) for k, _ in PROFILE)
    rows = len(PROFILE) + len(STATUS)
    h = 150 + rows * 28 + 30
    parts = [heading("0x01", "NEURAL_PROFILE", "cat ~/identity/profile.sys", color=PINK)]
    y, t = 104, 0.5
    for k, v in PROFILE:
        kx = 48 + key_w * 17 * MONO_W
        parts.append(f'<g class="fade" style="animation-delay:{t:.2f}s" font-size="17">'
                     f'<text x="48" y="{y}" class="m" fill="{CYAN}">{esc(k)}</text>'
                     f'<text x="{kx + 14:.1f}" y="{y}" class="m" fill="{DIM}">::</text>'
                     f'<text x="{kx + 46:.1f}" y="{y}" class="m" fill="{TEXT}">{esc(v)}</text></g>')
        y, t = y + 28, t + 0.12
    y += 14
    parts.append(f'<g class="fade" style="animation-delay:{t:.2f}s"><text x="28" y="{y}" class="m" font-size="15" fill="{DIM}">'
                 f'<tspan fill="{CYAN}">$</tspan> ./status --active</text></g>')
    y, t = y + 32, t + 0.2
    for i, (label, pct, state) in enumerate(STATUS):
        col = NEON[i % 3]
        parts.append(f'<g class="fade" style="animation-delay:{t:.2f}s">'
                     f'<text x="48" y="{y}" class="m" font-size="16" fill="{TEXT}">{esc(label)}</text>'
                     f'{bar(300, y-12, 450, 12, pct/100, col, t+0.2)}'
                     f'<text x="805" y="{y}" class="m" font-size="15" fill="{col}" text-anchor="end">{pct}%</text>'
                     f'<text x="822" y="{y}" class="m" font-size="15" fill="{col}">{esc(state)}</text></g>')
        y, t = y + 28, t + 0.15
    return svg(W, h, "".join(parts), title="Neural profile: " + "; ".join(f"{k} {v}" for k, v in PROFILE))


def build_ops_head():
    body = heading("0x02", "ACTIVE_OPERATIONS", "ls -la ~/ops", color=CYAN)
    return svg(W, 86, body, title="Active operations", frame_color=CYAN)


def build_card(p, i):
    title, tag, desc, tech, state, _repo = p
    col = NEON[i % 3]
    w, h = (W + 2 * GAP_X) // 2 - 2 * GAP_X, 230
    lines = textwrap.wrap(desc, 50)[:3]
    chips, x = [], 26
    for t in tech:
        cw = mono_w(t, 13) + 20
        chips.append(f'<path d="{chamfer(x, h-52, cw, 26, 6)}" fill="{BG}" stroke="{col}" stroke-width="1"/>'
                     f'<text x="{x + cw/2:.1f}" y="{h-34}" class="m" font-size="13" fill="{col}" text-anchor="middle">{esc(t)}</text>')
        x += cw + 10
    state_col = CYAN if state == "ONLINE" else YELLOW
    body = f"""
<g class="fade" style="animation-delay:{.15 + i*.1:.2f}s">
  <text x="26" y="44" class="o" font-size="21" letter-spacing="1.5" fill="{TEXT}" filter="url(#glow)">{esc(title)}</text>
  <circle cx="{w-118}" cy="38" r="4.5" fill="{state_col}" class="pulse"/>
  <text x="{w-108}" y="43" class="m" font-size="13" fill="{state_col}">{esc(state)}</text>
  <text x="26" y="70" class="m" font-size="14" fill="{col}">{esc(tag)}</text>
  {''.join(f'<text x="26" y="{100 + j*22}" class="m" font-size="15" fill="{TEXT}" opacity=".88">{esc(l)}</text>' for j, l in enumerate(lines))}
  {''.join(chips)}
</g>"""
    return svg(w, h, body, title=f"{title} {tag}: {desc} Tech: {', '.join(tech)}", frame_color=col)


def build_stack():
    h = 100 + len(STACK) * 40 + 14
    parts = [heading("0x03", "CYBERWARE_INSTALLED", "scan --implants --all", color=YELLOW)]
    y = 96
    for r, (cat, items) in enumerate(STACK):
        col = NEON[r % 3]
        parts.append(f'<g class="fade" style="animation-delay:{.4 + r*.12:.2f}s">'
                     f'<text x="48" y="{y+18}" class="o" font-size="13" letter-spacing="2" fill="{col}">{esc(cat)}</text>')
        x = 190
        for t in items:
            cw = mono_w(t, 14) + 22
            parts.append(f'<path d="{chamfer(x, y, cw, 28, 7)}" fill="{BG}" stroke="{col}" stroke-opacity=".7"/>'
                         f'<text x="{x + cw/2:.1f}" y="{y+19}" class="m" font-size="14" fill="{TEXT}" text-anchor="middle">{esc(t)}</text>')
            x += cw + 10
        parts.append("</g>")
        y += 40
    return svg(W, h, "".join(parts), title="Tech stack: " + "; ".join(f"{c}: {', '.join(i)}" for c, i in STACK),
               frame_color=YELLOW)


def build_certs():
    h = 120 + len(CERTS) * 34 + 14
    parts = [heading("0x04", "CLEARANCE_CHIPS", "verify --certs", color=PINK)]
    y = 116
    for i, (name, issuer, date) in enumerate(CERTS):
        col = NEON[i % 3]
        parts.append(f'<g class="fade" style="animation-delay:{.4 + i*.15:.2f}s">'
                     f'<rect x="48" y="{y-13}" width="14" height="14" fill="none" stroke="{col}" stroke-width="1.5"/>'
                     f'<path d="M51,{y-6} l3,4 l6,-8" fill="none" stroke="{col}" stroke-width="2"/>'
                     f'<text x="76" y="{y}" class="m" font-size="17" fill="{TEXT}">{esc(name)}</text>'
                     f'<text x="560" y="{y}" class="m" font-size="15" fill="{DIM}">{esc(issuer)}</text>'
                     f'<text x="{W-40}" y="{y}" class="m" font-size="15" fill="{col}" text-anchor="end">{esc(date)}</text></g>')
        y += 34
    return svg(W, h, "".join(parts), title="Certifications: " + "; ".join(f"{n} ({i}, {d})" for n, i, d in CERTS))


def build_stats(d):
    cur, longest = streaks(d["days"])
    tiles = [("CONTRIBUTIONS", f"{d['total']:,}", "last 12 months", PINK),
             ("CURRENT STREAK", f"{cur}", "days", YELLOW),
             ("LONGEST STREAK", f"{longest}", "days, last 12 months", CYAN),
             ("TOTAL STARS", f"{d['stars']:,}", "public repos", PINK),
             ("PUBLIC REPOS", f"{d['repos']:,}", "owned, not forks", CYAN),
             ("FOLLOWERS", f"{d['followers']:,}", "on GitHub", YELLOW),
             ("PULL REQUESTS", f"{d['prs']:,}", "opened", PINK),
             ("ONLINE SINCE", d["since"], "member", CYAN)]
    parts = [heading("0x05", "SYSTEM_DIAGNOSTICS", f"gh stats --user {USER}", color=CYAN)]
    tw, th, gap, x0, y0 = 222, 84, 12, 38, 98
    for i, (label, val, sub, col) in enumerate(tiles):
        x, y = x0 + (i % 4) * (tw + gap), y0 + (i // 4) * (th + gap)
        parts.append(f'<g class="fade" style="animation-delay:{.4 + i*.08:.2f}s">'
                     f'<path d="{chamfer(x, y, tw, th, 10)}" fill="{BG}" stroke="{col}" stroke-opacity=".55"/>'
                     f'<rect x="{x}" y="{y+12}" width="3" height="{th-24}" fill="{col}"/>'
                     f'<text x="{x+18}" y="{y+24}" class="m" font-size="12" letter-spacing="1" fill="{DIM}">{esc(label)}</text>'
                     f'<text x="{x+18}" y="{y+57}" class="o" font-size="28" fill="{col}" filter="url(#glow)">{esc(val)}</text>'
                     f'<text x="{x+18}" y="{y+75}" class="m" font-size="12" fill="{DIM}">{esc(sub)}</text></g>')
    # languages
    total = sum(d["langs"].values()) or 1
    top = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:6]
    y = y0 + 2 * (th + gap) + 30
    parts.append(f'<g class="fade" style="animation-delay:1.1s"><text x="38" y="{y}" class="m" font-size="15" fill="{DIM}">'
                 f'<tspan fill="{CYAN}">$</tspan> lsmod --languages --top 6</text></g>')
    y += 22
    palette = [PINK, CYAN, YELLOW, "#B967FF", "#01FFC3", "#FF8A5B"]
    x, full = 38.0, W - 76
    for i, (name, size) in enumerate(top):
        seg = full * size / total
        parts.append(f'<rect x="{x:.1f}" y="{y}" width="{max(seg-2, 1):.1f}" height="12" fill="{palette[i]}" opacity="0">'
                     f'<animate attributeName="opacity" from="0" to="1" dur=".3s" begin="{1.2 + i*.12:.2f}s" fill="freeze"/></rect>')
        x += seg
    if x < 38 + full - 1:
        parts.append(f'<rect x="{x:.1f}" y="{y}" width="{38 + full - x:.1f}" height="12" fill="{LINE}"/>')
    y += 40
    for i, (name, size) in enumerate(top):
        lx = 38 + (i % 3) * 315
        ly = y + (i // 3) * 26
        parts.append(f'<g class="fade" style="animation-delay:{1.3 + i*.08:.2f}s">'
                     f'<rect x="{lx}" y="{ly-11}" width="12" height="12" fill="{palette[i]}"/>'
                     f'<text x="{lx+22}" y="{ly}" class="m" font-size="15" fill="{TEXT}">{esc(name)}'
                     f'<tspan fill="{DIM}">  {100*size/total:.1f}%</tspan></text></g>')
    h = y + 26 * ((len(top) + 2) // 3) + 6
    alt = (f"Stats: {d['total']} contributions in the last year, current streak {cur} days, longest {longest} days, "
           f"{d['stars']} stars, {d['repos']} repos, {d['followers']} followers, {d['prs']} pull requests. "
           f"Top languages: {', '.join(n for n, _ in top)}.")
    return svg(W, h, "".join(parts), title=alt, frame_color=CYAN)


def build_grid(d):
    days = d["days"]
    lv = {"NONE": "#1C0F3A", "FIRST_QUARTILE": "#5B1A73", "SECOND_QUARTILE": "#A3237E",
          "THIRD_QUARTILE": PINK, "FOURTH_QUARTILE": CYAN}
    first = dt.date.fromisoformat(days[0][0])
    offset = (first.weekday() + 1) % 7  # GitHub weeks start on Sunday
    cell, gap = 13, 3
    weeks = (offset + len(days) + 6) // 7
    gx = (W - weeks * (cell + gap)) / 2 + 14
    gy = 120
    parts = [heading("0x06", "UPLINK_ACTIVITY", "tail -f /var/log/contributions --365d", color=PINK)]
    month_seen = set()
    cells = []
    for i, (date, count, level) in enumerate(days):
        k = i + offset
        wk, wd = divmod(k, 7)
        x, y = gx + wk * (cell + gap), gy + wd * (cell + gap)
        dd = dt.date.fromisoformat(date)
        if dd.day <= 7 and wd == 0 and (dd.year, dd.month) not in month_seen:
            month_seen.add((dd.year, dd.month))
            parts.append(f'<text x="{x:.1f}" y="{gy-10}" class="m" font-size="12" fill="{DIM}">{dd.strftime("%b").upper()}</text>')
        glow = ' filter="url(#glow)"' if level == "FOURTH_QUARTILE" else ""
        cells.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" fill="{lv.get(level, lv["NONE"])}"{glow}>'
                     f'<title>{count} on {date}</title></rect>')
    for wd, name in ((1, "MON"), (3, "WED"), (5, "FRI")):
        parts.append(f'<text x="{gx-10:.1f}" y="{gy + wd*(cell+gap) + 11}" class="m" font-size="11" fill="{DIM}" text-anchor="end">{name}</text>')
    gw, gh = weeks * (cell + gap), 7 * (cell + gap)
    parts.append(f'<g class="fade" style="animation-delay:.5s">{"".join(cells)}</g>')
    parts.append(f"""<defs><linearGradient id="gbeam" x1="0" x2="1">
<stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".85" stop-color="{CYAN}" stop-opacity=".35"/>
<stop offset="1" stop-color="{TEXT}" stop-opacity=".9"/></linearGradient>
<clipPath id="gclip"><rect x="{gx-2:.1f}" y="{gy-2}" width="{gw+2:.1f}" height="{gh+2}"/></clipPath></defs>
<g clip-path="url(#gclip)"><rect class="gsweep" x="{gx-120:.1f}" y="{gy-2}" width="120" height="{gh+2}" fill="url(#gbeam)"/></g>""")
    busiest = max(days, key=lambda r: r[1])
    y = gy + gh + 32
    parts.append(f'<g class="fade" style="animation-delay:1s"><text x="{gx:.1f}" y="{y}" class="m" font-size="15" fill="{TEXT}">'
                 f'{d["total"]:,} contributions in the last year'
                 f'<tspan fill="{DIM}">  //  peak: {busiest[1]} on {busiest[0]}</tspan></text>')
    lx = gx + gw - 5 * (cell + gap) - 70
    parts.append(f'<text x="{lx-8:.1f}" y="{y}" class="m" font-size="12" fill="{DIM}" text-anchor="end">LOW</text>')
    for j, key in enumerate(lv):
        parts.append(f'<rect x="{lx + j*(cell+gap):.1f}" y="{y-11}" width="{cell}" height="{cell}" fill="{lv[key]}"/>')
    parts.append(f'<text x="{lx + 5*(cell+gap) + 4:.1f}" y="{y}" class="m" font-size="12" fill="{DIM}">HIGH</text></g>')
    css = (f"@keyframes gs{{from{{transform:translateX(0)}}to{{transform:translateX({gw+120:.0f}px)}}}}"
           ".gsweep{animation:gs 5s linear 1s infinite}")
    return svg(W, y + 26, "".join(parts), css=css,
               title=f"Contribution grid: {d['total']} contributions in the last year, peak {busiest[1]} on {busiest[0]}.")


def build_pacman_head():
    body = heading("0x07", "DATA_EATER.EXE", "./pacman --eat contributions", color=YELLOW)
    return svg(W, 86, body, title="Pac-Man eats my contributions", frame_color=YELLOW)


def build_footer(d):
    h = 120
    msg = "> CONNECTION CLOSED. THANKS FOR JACKING IN."
    mw = mono_w(msg, 18)
    body = f"""
<rect width="{W}" height="{h}" fill="{BG}"/>
<rect width="{W}" height="{h}" fill="url(#lines)"/>
<rect x="0" y="0" width="{W}" height="3" fill="url(#neon)" filter="url(#glow)"/>
<text x="{W/2 - mw/2:.1f}" y="58" class="m" font-size="18" fill="{CYAN}" filter="url(#glow)">{esc(msg)}</text>
<rect x="{W/2 + mw/2 + 6:.1f}" y="42" width="10" height="20" fill="{PINK}" class="blink"/>
<text x="{W/2}" y="92" class="m" font-size="13" fill="{DIM}" text-anchor="middle">
  auto-generated by tools/cyber/build.py // last sync {esc(d['updated'])}</text>"""
    return svg(W, h, body, title="Connection closed. Thanks for jacking in.", framed=False)


# ──────────────────────────── README ────────────────────────────
def build_readme(cards, links):
    def img(path, alt, width="100%"):
        return f'<img src="./assets/{path}" width="{width}" align="top" alt="{esc(alt)}">'

    link_row = "".join(
        (f'<a href="{esc(url)}">' + img(f"links/{label.lower()}.svg", f"{label}: {value}", f"{100/len(links):.2f}%") + "</a>")
        for label, value, url in links)
    card_rows = []
    for i in range(0, len(cards), 2):
        row = ""
        for name, p in cards[i:i + 2]:
            tag = img(f"cards/{name}.svg", f"{p[0]} {p[1]}: {p[2]}", "50%")
            row += f'<a href="{esc(p[5])}">{tag}</a>' if p[5] else tag
        card_rows.append(row)
    pac = "https://raw.githubusercontent.com/{u}/{u}/output/pacman-contribution-graph{s}.svg"
    return f"""<!-- AUTO-GENERATED by tools/cyber/build.py — edit the config at the top of that file, not this README. -->
<p align="center">
{img("header.svg", f"{NAME} — {TAGLINE}")}
{link_row}
{img("profile.svg", "Neural profile")}
{img("ops.svg", "Active operations")}
{chr(10).join(card_rows)}
{img("stack.svg", "Tech stack")}
{img("certs.svg", "Certifications")}
{img("stats.svg", "GitHub stats")}
{img("grid.svg", "Contribution grid")}
{img("pacman-head.svg", "Pac-Man eats my contributions")}
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="{pac.format(u=USER, s='-dark')}">
  <img src="{pac.format(u=USER, s='')}" width="100%" alt="Pac-Man eating the contribution graph">
</picture>
{img("footer.svg", "Connection closed")}
</p>
"""


# ───────────────────────────── main ─────────────────────────────
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--sample":
        d = sample()
    else:
        d = None
        token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if mode != "--offline" and token:
            try:
                d = fetch(token)
                DATA.parent.mkdir(parents=True, exist_ok=True)
                DATA.write_text(json.dumps(d, indent=1) + "\n")
            except Exception as e:  # keep last good data
                print(f"::warning::GitHub fetch failed, using saved data: {e}", file=sys.stderr)
        if d is None:
            if not DATA.exists():
                sys.exit("No token and no saved data. Run with --sample for a preview.")
            d = json.loads(DATA.read_text())

    out = {
        "header.svg": build_header(d),
        "profile.svg": build_profile(),
        "ops.svg": build_ops_head(),
        "stack.svg": build_stack(),
        "certs.svg": build_certs(),
        "stats.svg": build_stats(d),
        "grid.svg": build_grid(d),
        "pacman-head.svg": build_pacman_head(),
        "footer.svg": build_footer(d),
    }
    links = [l for l in LINKS if l[2]]
    for i, (label, value, _url) in enumerate(links):
        out[f"links/{label.lower()}.svg"] = build_link(label, value, NEON[i % 3], len(links))
    cards = []
    for i, p in enumerate(PROJECTS):
        name = p[0].lower().replace(" ", "-").replace("_", "-")
        out[f"cards/{name}.svg"] = build_card(p, i)
        cards.append((name, p))

    for sub in ("links", "cards"):  # drop stale files from removed links/projects
        for f in (ASSETS / sub).glob("*.svg") if (ASSETS / sub).exists() else []:
            if f"{sub}/{f.name}" not in out:
                f.unlink()
    for rel, content in out.items():
        path = ASSETS / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    (ROOT / "README.md").write_text(build_readme(cards, links), encoding="utf-8")
    print(f"wrote {len(out)} SVGs + README.md ({d['updated']})")


if __name__ == "__main__":
    main()
