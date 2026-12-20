"""Build the animated "solar system" SVGs used by the profile README.

The sun is the avatar, planets are languages, and each planet's moons are its
repositories. Data comes from the GitHub REST and GraphQL APIs. Run locally
with GITHUB_TOKEN set (for example `GITHUB_TOKEN=$(gh auth token)`), or let
the scheduled workflow in .github/workflows/solar.yml run it.
"""

import base64
import datetime as dt
import json
import math
import os
import random
import urllib.request
from html import escape
from pathlib import Path

LOGIN = "CodeByLiad"
NAME = "MD Liad"
TAGLINE = "JUNIOR DEVELOPER | LEARNING BY BUILDING"
ROLE = "Frontend or full-stack engineer. Building and sharing work in public."
OUT = Path(__file__).resolve().parent.parent / "assets"

# Project cards, in display order. "repo" is None for a private repository.
PROJECTS = [
    {
        "name": "Tidyra",
        "repo": "Tidyra",
        "description": "Understand your Android storage. Decide what goes. "
        "Nothing happens without your approval. On-device AI, no ads, no trackers.",
        "tags": ["Kotlin"],
    },
    {
        "name": "VantaTrack",
        "repo": None,
        "description": "Modular business OS for agencies & SMEs: 13 interconnected "
        "products (CRM, Ad Engine, and more) on a monorepo with per-product "
        "Postgres schemas and unified JWT auth.",
        "tags": ["Node.js", "PostgreSQL", "React"],
    },
    {
        "name": "Spine",
        "repo": "spine",
        "description": "A Claude Code plugin bringing disciplined, repeatable "
        "AI-assisted engineering workflows to any codebase: skills, subagents, "
        "slash commands, hook-based enforcement.",
        "tags": ["Claude Code", "Automation"],
    },
    {
        "name": "lockout",
        "repo": "lockout",
        "description": "Offline-first strength training tracker for Android. "
        "Flutter + SQLite, neubrutalist UI, nutrition targets, 175-exercise "
        "catalog with in-app form videos.",
        "tags": ["Dart", "Flutter"],
    },
]
FEATURED = [p["repo"] for p in PROJECTS if p["repo"]]
# Public repos never shown as moons or comets (their code still counts toward languages).
HIDDEN = {"wend", "wishplay", "wishplay-release"}

LANG_COLORS = {
    "Kotlin": "#A97BFF", "Dart": "#00B4AB", "HTML": "#E34C26",
    "TypeScript": "#3178C6", "C++": "#F34B7D", "Shell": "#89E051",
    "JavaScript": "#F1E05A", "Python": "#3572A5", "CSS": "#8C5CD6",
    "Java": "#B07219", "Swift": "#F05138", "Go": "#00ADD8", "Rust": "#DEA584",
    "C": "#7A8B99", "C#": "#178600", "Node.js": "#5FA04E",
    "PostgreSQL": "#4169E1", "React": "#61DAFB", "Flutter": "#47C5FB",
    "Claude Code": "#D97757", "Automation": "#8AA39B",
}
LANG_ABBR = {
    "Kotlin": "K", "Dart": "D", "HTML": "H", "TypeScript": "TS", "C++": "C++",
    "Shell": "$", "JavaScript": "JS", "Python": "Py", "CSS": "C",
}

BG_TOP, BG_BOTTOM = "#0E2420", "#08130F"
TEXT, MUTED, SOFT = "#E6F4EE", "#8AA39B", "#B9CDC6"
GOLD = "#F2C94C"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
PAD = 9  # transparent margin around every card
EMAIL = "mdliad.se@gmail.com"
PORTFOLIO_URL = "https://codebyliad.netlify.app"
GITHUB_MARK = (
    "M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49"
    "-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 "
    "1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59"
    ".82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 "
    "1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 "
    "3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42"
    "-3.58-8-8-8z"
)
# Dark outline that keeps labels readable when a moon passes behind them.
HALO = f'stroke="{BG_BOTTOM}" stroke-width="3" paint-order="stroke"'


# ---------------------------------------------------------------- pure helpers

def wrap(text, width, max_lines):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    lines.append(line)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,:;") + "…"
    return lines


def streaks(days):
    """Return (current, longest) runs of days with contributions."""
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    # Today may still be empty; that should not break the current streak.
    tail = counts[:-1] if counts and counts[-1] == 0 else counts
    current = 0
    for c in reversed(tail):
        if not c:
            break
        current += 1
    return current, longest


def assign_moons(planets, repos, featured, per_planet=2):
    """Map each planet (language) to its moons: featured repos first, then most recently pushed."""
    rank = {name.lower(): i for i, name in enumerate(featured)}
    moons = {}
    for planet in planets:
        own = [r for r in repos if r.get("language") == planet]
        own.sort(key=lambda r: r["pushed_at"], reverse=True)
        own.sort(key=lambda r: rank.get(r["name"].lower(), len(rank)))
        moons[planet] = [r["name"] for r in own[:per_planet]]
    return moons


def pick_comets(repos, taken, limit=4, featured=()):
    """Repos that are not moons become comets: featured first, then most recently pushed."""
    taken = {name.lower() for name in taken}
    rank = {name.lower(): i for i, name in enumerate(featured)}
    rest = [r for r in repos if r["name"].lower() not in taken]
    rest.sort(key=lambda r: r["pushed_at"], reverse=True)
    rest.sort(key=lambda r: rank.get(r["name"].lower(), len(rank)))
    return [r["name"] for r in rest[:limit]]


# ---------------------------------------------------------------- data

def api(url, body=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": LOGIN}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch():
    user = api(f"https://api.github.com/users/{LOGIN}")
    if user["login"].lower() != LOGIN.lower():
        raise SystemExit(f"expected user {LOGIN}, API returned {user['login']}")
    repos = api(f"https://api.github.com/users/{LOGIN}/repos?per_page=100&type=owner")
    repos = [r for r in repos if not r["fork"] and r["name"].lower() != LOGIN.lower()]

    totals = {}
    for repo in repos:
        for lang, size in api(repo["languages_url"]).items():
            totals[lang] = totals.get(lang, 0) + size
    all_bytes = sum(totals.values()) or 1
    langs = sorted(totals.items(), key=lambda kv: -kv[1])[:5]
    langs = [(name, size / all_bytes) for name, size in langs]

    by_name = {r["name"].lower(): r for r in repos}
    for project in PROJECTS:
        repo = by_name.get((project["repo"] or "").lower())
        project["stars"] = repo["stargazers_count"] if repo else None
        project["forks"] = repo["forks_count"] if repo else None

    calendar = None
    if os.environ.get("GITHUB_TOKEN"):
        query = """query($login:String!){user(login:$login){contributionsCollection{
          contributionCalendar{totalContributions weeks{contributionDays{
          date contributionCount contributionLevel}}}}}}"""
        res = api("https://api.github.com/graphql",
                  {"query": query, "variables": {"login": LOGIN}})
        user_data = (res.get("data") or {}).get("user")
        if res.get("errors") or not user_data:
            raise SystemExit(f"contribution query failed: {res.get('errors')}")
        calendar = user_data["contributionsCollection"]["contributionCalendar"]

    with urllib.request.urlopen(user["avatar_url"] + "&s=200", timeout=30) as resp:
        avatar = (f"data:{resp.headers.get_content_type()};base64,"
                  + base64.b64encode(resp.read()).decode())

    shown = [r for r in repos if r["name"].lower() not in HIDDEN]
    moons = assign_moons([name for name, _ in langs], shown, FEATURED)
    return {
        "followers": user["followers"],
        "public_repos": user["public_repos"],
        "stars": sum(r["stargazers_count"] for r in repos),
        "langs": langs,
        "moons": moons,
        "comets": pick_comets(shown, sum(moons.values(), []), featured=FEATURED),
        "calendar": calendar,
        "avatar": avatar,
    }


# ---------------------------------------------------------------- svg helpers

def color(name):
    return LANG_COLORS.get(name, MUTED)


def abbr(name):
    return LANG_ABBR.get(name, name[:2])


def frame(w, h, body, defs="", radius=14):
    """Card of w x h, surrounded by PAD of transparent margin so stacked cards get a gap."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w + 2 * PAD}" height="{h + 2 * PAD}" '
        f'viewBox="0 0 {w + 2 * PAD} {h + 2 * PAD}">\n<defs>\n'
        f'<linearGradient id="bg" x1="0" y1="0" x2="0.3" y2="1">'
        f'<stop offset="0" stop-color="{BG_TOP}"/><stop offset="1" stop-color="{BG_BOTTOM}"/>'
        f"</linearGradient>\n{defs}</defs>\n"
        f'<g transform="translate({PAD} {PAD})">\n'
        f'<rect width="{w}" height="{h}" rx="{radius}" fill="url(#bg)"/>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{radius}" fill="none" '
        f'stroke="#1F3A34"/>\n{body}\n</g>\n</svg>\n'
    )


def starfield(w, h, count, seed, twinkle=0.25):
    rnd = random.Random(seed)
    out = []
    for _ in range(count):
        x, y = rnd.uniform(6, w - 6), rnd.uniform(6, h - 6)
        r = rnd.choice([0.5, 0.7, 0.9, 1.2])
        base = rnd.uniform(0.25, 0.8)
        dot = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#FFFFFF" opacity="{base:.2f}"'
        if rnd.random() < twinkle:
            dur = rnd.uniform(2, 5)
            dot += (f'><animate attributeName="opacity" values="{base:.2f};1;0.1;{base:.2f}" '
                    f'dur="{dur:.1f}s" begin="-{rnd.uniform(0, dur):.1f}s" '
                    f'repeatCount="indefinite"/></circle>')
        else:
            dot += "/>"
        out.append(dot)
    return "\n".join(out)


def shooting_stars(specs, names):
    """specs: (start_x, start_y, dx, dy, period_s, delay_s) per star; names label the stars."""
    defs, body = [], []
    travel = 0.3  # share of the period the star is visible
    for i, (x, y, dx, dy, period, delay) in enumerate(specs):
        name = names[i] if i < len(names) else ""
        tag = (f'<text x="-8" y="22" text-anchor="end" font-family="{MONO}" font-size="13" '
               f'font-weight="700" fill="{TEXT}" {HALO}>{escape(name)}</text>' if name else "")
        angle = math.degrees(math.atan2(dy, dx))
        defs.append(
            f'<linearGradient id="tail{i}" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#FFFFFF" stop-opacity="0.95"/></linearGradient>'
        )
        body.append(
            f'<g opacity="0">'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="{x} {y};{x + dx} {y + dy};{x + dx} {y + dy}" '
            f'keyTimes="0;{travel};1" dur="{period}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;1;1;0;0" '
            f'keyTimes="0;0.02;{travel * 0.7:.3f};{travel};1" dur="{period}s" '
            f'begin="{delay}s" repeatCount="indefinite"/>'
            f'<g transform="rotate({angle:.1f})">'
            f'<rect x="-130" y="-1" width="130" height="2" rx="1" fill="url(#tail{i})"/>'
            f'<circle r="2.4" fill="#FFFFFF"/></g>{tag}</g>'
        )
    return "\n".join(defs), "\n".join(body)


def ellipse_path(cx, cy, rx, ry):
    return (f"M {cx + rx:.1f},{cy} A {rx:.1f},{ry:.1f} 0 1,1 {cx - rx:.1f},{cy} "
            f"A {rx:.1f},{ry:.1f} 0 1,1 {cx + rx:.1f},{cy}")


def circle_path(d):
    return f"M {d:.1f},0 A {d:.1f},{d:.1f} 0 1,1 {-d:.1f},0 A {d:.1f},{d:.1f} 0 1,1 {d:.1f},0"


def avatar_circle(href, cx, cy, r, clip_id, ring=3):
    return (
        f'<clipPath id="{clip_id}"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#E8A33C"/>'
        f'<image href="{href}" x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" '
        f'clip-path="url(#{clip_id})" preserveAspectRatio="xMidYMid slice"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{GOLD}" stroke-width="{ring}"/>'
    )


def label(x, y, text, size=13, fill=GOLD, weight=700, spacing=2.5, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" '
            f'font-weight="{weight}" letter-spacing="{spacing}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(text)}</text>')


# ---------------------------------------------------------------- cards

def solar_system(data):
    w, h, cx, cy = 760, 440, 380, 222
    rings = [88, 132, 178, 228, 285]
    ratio = 0.4
    body = [starfield(w, h, 170, seed=7)]

    for rx in rings:
        body.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{rx * ratio:.1f}" fill="none" '
                    f'stroke="#9FD8C8" stroke-opacity="0.16" stroke-dasharray="3 5"/>')
    body.append(
        f'<circle cx="{cx}" cy="{cy}" r="110" fill="url(#glow)">'
        f'<animate attributeName="r" values="102;118;102" dur="5s" repeatCount="indefinite"/>'
        f"</circle>"
    )
    body.append(avatar_circle(data["avatar"], cx, cy, 38, "sun"))

    for i, (name, share) in enumerate(data["langs"]):
        rx = rings[i]
        dur = 24 + i * 10
        phase = (i * 0.37 + 0.1) % 1
        r = 12 + 12 * math.sqrt(share)
        moons = ""
        for j, moon in enumerate(data["moons"].get(name, [])):
            d = r + 14 + j * 14
            moons += (
                f'<g><animateMotion path="{circle_path(d)}" dur="{6 + j * 3}s" '
                f'begin="-{j * 2.5:.1f}s" repeatCount="indefinite"/>'
                f'<circle r="3.4" fill="{TEXT}"/>'
                f'<text x="6" y="-5" font-family="{MONO}" font-size="12" fill="{SOFT}" {HALO}>'
                f'{escape(moon)}</text></g>'
            )
        mark = abbr(name)
        size = r * {1: 0.95, 2: 0.72}.get(len(mark), 0.56)
        letter = (f'<text y="{size * 0.36:.1f}" text-anchor="middle" font-family="{SANS}" '
                  f'font-size="{size:.1f}" font-weight="800" fill="#FFFFFF">{escape(mark)}</text>')
        body.append(
            f'<g><animateMotion path="{ellipse_path(cx, cy, rx, rx * ratio)}" dur="{dur}s" '
            f'begin="-{dur * phase:.1f}s" repeatCount="indefinite"/>'
            f'<circle r="{r + 5:.1f}" fill="{color(name)}" opacity="0.18"/>'
            f'<circle r="{r:.1f}" fill="{color(name)}"/>'
            f'<circle r="{r:.1f}" fill="url(#shade)"/>{letter}{moons}'
            f'<text y="{r + 19:.1f}" text-anchor="middle" font-family="{MONO}" font-size="13" '
            f'font-weight="700" fill="#D4E8E1" {HALO}>{escape(name)} {share * 100:.0f}%</text></g>'
        )

    tail_defs, tails = shooting_stars([
        (-80, 40, 380, 215, 12, 0.5),
        (260, -40, 340, 190, 14, 4),
        (470, 0, 300, 170, 13, 8),
        (20, 220, 300, 170, 15, 11),
    ], data["comets"])
    body.append(tails)
    body.append(label(24, 34, f"SOLAR SYSTEM · @{LOGIN.upper()}", fill=TEXT))
    body.append(label(w - 24, h - 18, "planets = languages · moons = repos · comets = projects",
                      size=12, fill=MUTED, weight=400, spacing=0.5, anchor="end"))

    defs = (
        f'<radialGradient id="glow"><stop offset="0" stop-color="{GOLD}" stop-opacity="0.55"/>'
        f'<stop offset="0.45" stop-color="{GOLD}" stop-opacity="0.18"/>'
        f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>\n'
        f'<radialGradient id="shade" cx="0.35" cy="0.3" r="0.8">'
        f'<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.35"/>'
        f'<stop offset="0.6" stop-color="#000000" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="#000000" stop-opacity="0.35"/></radialGradient>\n'
        f"{tail_defs}\n"
    )
    return frame(w, h, "\n".join(body), defs)


def sun_card(data):
    w, h = 900, 236
    body = [
        starfield(w, h, 60, seed=11),
        label(40, 52, "THE SUN"),
        f'<text x="40" y="102" font-family="{SANS}" font-size="40" font-weight="800" '
        f'fill="{TEXT}">{escape(NAME)}</text>',
        f'<text x="40" y="140" font-family="{SANS}" font-size="19" fill="{SOFT}">'
        f"{escape(TAGLINE)}</text>",
        f'<text x="40" y="166" font-family="{SANS}" font-size="17" fill="{SOFT}">'
        f"{escape(ROLE)}</text>",
        label(40, 204, f'{data["followers"]} followers · {data["public_repos"]} public repositories · '
                       f'★ {data["stars"]} stars', size=15, fill=MUTED, weight=400, spacing=0.5),
        '<circle cx="790" cy="118" r="90" fill="url(#glow)"/>',
        avatar_circle(data["avatar"], 790, 118, 68, "me", ring=4),
    ]
    defs = (f'<radialGradient id="glow"><stop offset="0.6" stop-color="{GOLD}" stop-opacity="0.35"/>'
            f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>\n')
    return frame(w, h, "\n".join(body), defs)


def chip(x, y, name):
    width = 34 + len(name) * 8
    svg = (
        f'<rect x="{x}" y="{y - 17}" width="{width}" height="24" rx="5" fill="{color(name)}" '
        f'fill-opacity="0.16" stroke="{color(name)}" stroke-opacity="0.6"/>'
        f'<circle cx="{x + 12}" cy="{y - 5}" r="4.5" fill="{color(name)}"/>'
        f'<text x="{x + 23}" y="{y}" font-family="{MONO}" font-size="13" fill="{TEXT}">'
        f"{escape(name)}</text>"
    )
    return svg, width


def moon_card(index, project):
    w, h = 440, 236
    body = [
        starfield(w, h, 28, seed=20 + index),
        label(24, 40, f"MOON {index:02d}"),
        f'<g transform="translate(404 33)"><circle r="8" fill="#A97BFF"/>'
        f'<ellipse rx="15" ry="4" fill="none" stroke="#C9B3FF" stroke-width="1.4" '
        f'transform="rotate(-12)"/></g>',
        f'<text x="24" y="80" font-family="{MONO}" font-size="23" font-weight="700" '
        f'fill="{TEXT}">{escape(project["name"])}</text>',
    ]
    for n, line in enumerate(wrap(project["description"], 46, 3)):
        body.append(f'<text x="24" y="{112 + n * 23}" font-family="{SANS}" font-size="15.5" '
                    f'fill="{SOFT}">{escape(line)}</text>')

    x, y = 24, 212
    if project["stars"] is None:
        body.append(label(x, y, "private", fill=MUTED, weight=400, spacing=0.5))
        x += 76
    else:
        body.append(label(x, y, f'★ {project["stars"]}  ⑂ {project["forks"]}',
                          fill=MUTED, weight=400, spacing=0.5))
        x += 92
    for tag in project["tags"]:
        svg, width = chip(x, y, tag)
        body.append(svg)
        x += width + 8
    return frame(w, h, "\n".join(body))


def planets_card(data):
    langs = data["langs"]
    w, h = 900, 100 + 46 * len(langs)
    top = max((share for _, share in langs), default=1)
    body = [starfield(w, h, 50, seed=31), label(40, 50, "PLANETS")]
    for i, (name, share) in enumerate(langs):
        y = 98 + i * 46
        bar = 470 * share / top
        body.append(
            f'<rect x="40" y="{y - 16}" width="26" height="26" rx="6" fill="{color(name)}"/>'
            f'<text x="53" y="{y + 1.5}" text-anchor="middle" font-family="{SANS}" font-size="11" '
            f'font-weight="800" fill="#FFFFFF">{escape(abbr(name))}</text>'
            f'<text x="80" y="{y + 3}" font-family="{SANS}" font-size="17" font-weight="600" '
            f'fill="{TEXT}">{escape(name)}</text>'
            f'<rect x="250" y="{y - 8}" width="470" height="10" rx="5" fill="#FFFFFF" fill-opacity="0.08"/>'
            f'<rect x="250" y="{y - 8}" width="{bar:.1f}" height="10" rx="5" fill="{color(name)}">'
            f'<animate attributeName="width" from="0" to="{bar:.1f}" dur="1.4s" begin="{i * 0.15:.2f}s" '
            f'calcMode="spline" keySplines="0.2 0.8 0.2 1" keyTimes="0;1" fill="freeze"/></rect>'
            + label(860, y + 3, f"{share * 100:.0f}%", size=15, fill=SOFT, weight=400,
                    spacing=0, anchor="end")
        )
    return frame(w, h, "\n".join(body))


def orbit_card(data):
    cal = data["calendar"]
    w, h = 900, 260
    body = [starfield(w, h, 50, seed=41), label(40, 50, "ORBIT LOG · 26 WEEKS")]
    levels = {"NONE": "#1C2F2B", "FIRST_QUARTILE": "#24496B", "SECOND_QUARTILE": "#2F63A6",
              "THIRD_QUARTILE": "#5B8DEF", "FOURTH_QUARTILE": GOLD}
    for col, week in enumerate(cal["weeks"][-26:]):
        for day in week["contributionDays"]:
            row = dt.date.fromisoformat(day["date"]).isoweekday() % 7
            x, y = 40 + col * 19, 78 + row * 22
            fill = levels.get(day["contributionLevel"], levels["NONE"])
            cell = f'<rect x="{x}" y="{y}" width="15" height="18" rx="3" fill="{fill}"'
            if day["contributionLevel"] != "NONE":
                cell += (f'><animate attributeName="opacity" from="0" to="1" dur="0.5s" '
                         f'begin="{col * 0.04:.2f}s" fill="freeze"/></rect>')
            else:
                cell += "/>"
            body.append(cell)

    current, longest = streaks([d for wk in cal["weeks"] for d in wk["contributionDays"]])
    stats = [("DAYS IN ORBIT", f"{current} day" + ("" if current == 1 else "s")),
             ("LONGEST ORBIT", f"{longest} day" + ("" if longest == 1 else "s")),
             ("REVOLUTIONS THIS YEAR", str(cal["totalContributions"]))]
    for i, (name, value) in enumerate(stats):
        y = 92 + i * 56
        body.append(label(590, y, name, size=12, fill=MUTED, weight=400, spacing=2))
        body.append(f'<text x="590" y="{y + 29}" font-family="{SANS}" font-size="28" '
                    f'font-weight="800" fill="{TEXT}">{escape(value)}</text>')
    return frame(w, h, "\n".join(body))


def legend_card():
    w, h = 900, 100
    body = [
        starfield(w, h, 30, seed=51),
        label(40, 40, "LEGEND"),
        f'<text x="40" y="74" font-family="{SANS}" font-size="17" fill="{SOFT}">'
        "Planets are languages, moons are repositories, comets are my other projects. "
        "Refreshed daily.</text>",
    ]
    return frame(w, h, "\n".join(body))


def button(text, icon, width):
    h = 56
    body = [
        starfield(width, h, 10, seed=60 + width),
        f'<g transform="translate(24 {h / 2 - 11})">{icon}</g>',
        f'<text x="58" y="{h / 2 + 5.5}" font-family="{MONO}" font-size="16" font-weight="700" '
        f'fill="{TEXT}">{escape(text)}</text>',
    ]
    return frame(width, h, "\n".join(body), radius=h / 2)


def contact_buttons():
    github = f'<path d="{GITHUB_MARK}" fill="{GOLD}" transform="scale(1.375)"/>'
    mail = (f'<rect x="0.5" y="2.5" width="23" height="17" rx="3" fill="none" stroke="{GOLD}" '
            f'stroke-width="2"/><path d="M2 5 L12 12.5 L22 5" fill="none" stroke="{GOLD}" '
            f'stroke-width="2" stroke-linejoin="round"/>')
    globe = (f'<circle cx="12" cy="11" r="10" fill="none" stroke="{GOLD}" stroke-width="2"/>'
             f'<ellipse cx="12" cy="11" rx="4.5" ry="10" fill="none" stroke="{GOLD}" stroke-width="2"/>'
             f'<path d="M2 11 H22" fill="none" stroke="{GOLD}" stroke-width="2"/>')
    return {
        "contact-github.svg": button("GitHub", github, 170),
        "contact-portfolio.svg": button("Portfolio", globe, 190),
        "contact-email.svg": button(EMAIL, mail, 300),
    }


def main():
    data = fetch()
    OUT.mkdir(exist_ok=True)
    files = {
        "solar-system.svg": solar_system(data),
        "sun.svg": sun_card(data),
        "planets.svg": planets_card(data),
        "legend.svg": legend_card(),
        **contact_buttons(),
    }
    for i, project in enumerate(PROJECTS, start=1):
        files[f"moon-{i}.svg"] = moon_card(i, project)
    if data["calendar"]:
        files["orbit-log.svg"] = orbit_card(data)
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
        print(f"wrote assets/{name} ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()
