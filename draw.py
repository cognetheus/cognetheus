#!/usr/bin/env python3
"""
Draw the Cognetheus broadside: a two-ink risograph sheet, rendered as SVG.

The sheet is set in two spot inks on newsprint, the way a riso job is:

    ink A  fluorescent orange  #ff6c2f   display type, register marks, emphasis
    ink B  blue                #37569a   every data mark; screened to 4 tones
    A x B  overprint           #37241c   body type (multiply of the two inks)

Colour is not a matter of taste here. The 4-step blue density ramp and the
blue/orange emphasis pair were both run through the data-viz validator
(OKLCH lightness band, chroma floor, CVD separation, contrast vs the paper)
and both pass; the ramp's light end clears the 2:1 ordinal floor at 2.07:1.
Orange sits at 2.48:1, under the 3:1 bar, so every mark it carries is also
directly labelled and repeated in the README's table view.

Output is src/*.svg with a /*@FONTS@*/ marker where build.py injects the
subset, base64 @font-face rules. Run draw.py then build.py.
"""

import base64, datetime, json, os, re, sys, urllib.error, urllib.request
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
FONTS = os.path.join(HERE, "fonts")
CACHE = os.path.join(HERE, "data.json")

LOGIN = "cognetheus"

# ---------------------------------------------------------------- the sheet ---

W = 880                      # sheet width; every card is this wide
M = 34                       # outer margin

PAPER   = "#f4f0e6"
INK_A   = "#ff6c2f"          # fluorescent orange
INK_B   = "#37569a"          # blue
INK     = "#37241c"          # A x B overprint -- body type, 12.9:1 on paper
MUTE    = "#776961"          # 4.64:1 -- every secondary label
FAINT   = "#b4aba1"          # ticks and rules only, never type
RULE    = "#cac3ba"          # hairline rules
HAIR    = "#dbd5cc"          # the faintest rule the paper will hold
RAMP    = ["#9da9c3", "#7b8db5", "#5972a8", "#37569a"]   # 46/64/82/100% blue

# ------------------------------------------------------------------- content --

NAME      = "HASSAN ALI"
ROLE      = "LEAD AI ENGINEER"
HOUSE     = "COGNETHEUS"
WHERE     = "LAHORE, PK"
SINCE     = "2022"
STATEMENT = [
    "I build retrieval systems and the plumbing underneath them.",
    "Mostly healthcare. Mostly in production.",
]
NOW = [
    ("CAREREQUEST AI", "Patient-access platform: voice triage, a deterministic",
                        "clinical safety layer, EU data residency."),
    ("CODERZHUNT",      "Team lead. Full-stack and AI delivery across healthcare,",
                        "commerce BI, logistics and HR."),
    ("OPEN",            "Taking senior AI and full-stack engagements: architecture",
                        "reviews, 0-to-1 builds, RAG that has to hold up."),
]
STAMPS = [
    ("site",     "COGNETHEUS.DEV"),
    ("linkedin", "LINKEDIN"),
    ("upwork",   "UPWORK"),
    ("mail",     "EMAIL"),
    ("cv",       "RESUME"),
]

PROJECTS = [
    ("Wispa", "Workplace Collaboration Suite", "May 2026 - present",
     "Workplace communication and project management: tasks, real-time messaging,"
     " push, location-based attendance.",
     "Flutter · Dart · ASP.NET Core · C#"),
    ("Buzzbee", "Social Networking & Discovery", "Jan 2026 - Jun 2026",
     "Instagram-style content sharing crossed with Tinder-style discovery."
     " 50K+ downloads on Google Play.",
     "React Native · Flutter · REST APIs"),
    ("Portless", "Enterprise Logistics Platform", "May 2024 - Feb 2025",
     "Greenfield and legacy systems in parallel: tens of thousands of orders every"
     " five minutes across eight platforms.",
     "Nx · TypeScript · Node.js · React Admin"),
    ("NASR AI", "Real Estate Intelligence", "Mar 2026 - present",
     "Consolidates Dubai's property market data (transactions, rentals,"
     " valuations) for intelligent search.",
     "Python · MongoDB · RAG · LLMs"),
    ("Plumbline", "HRMS Platform", "Nov 2026 - present",
     "Employee lifecycle, organizational structures and version-controlled role"
     " definitions.",
     "Go · Vue.js · TypeScript · PostgreSQL"),
    ("Orbion Connect", "Healthcare Expert Marketplace", "Nov 2025 - Feb 2026",
     "Connects medical professionals with organizations: RAG-backed expert"
     " discovery and talent matching.",
     "Python · FastAPI · Next.js · TypeScript"),
]

OSS = [
    ("daddy-reviews",
     "Evidence-first code review for pull requests and whole repositories."),
    ("lead-rescue-ai",
     "Self-healing lead operations on Mastra: every lead delivered exactly once,"
     " lost webhooks backfilled."),
    ("hermecious",
     "Multi-agent sales workflows: discovery, research, qualification, engagement."),
    ("resume-architect",
     "Evidence-driven résumé work for senior engineers: audit, ATS pass, tailoring."),
]

MONTHS = ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]

# ------------------------------------------------------------ font metrics ----
# The fonts get embedded, so their real advance widths are knowable. Measuring
# instead of guessing is what keeps a label from ever overrunning its mark.

class Face:
    """One instance of a variable font, able to measure a string."""

    def __init__(self, path, axes):
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        font = TTFont(path)
        if "fvar" in font:
            font = instantiateVariableFont(font, axes, inplace=True,
                                           updateFontNames=False)
        self.upem = font["head"].unitsPerEm
        self.cmap = font.getBestCmap()
        self.widths = {g: font["hmtx"][g][0] for g in font.getGlyphOrder()}
        font.close()

    def width(self, text, size, track=0.0):
        total = 0
        for ch in text:
            g = self.cmap.get(ord(ch)) or self.cmap.get(ord("?"))
            total += self.widths.get(g, 0)
        w = total * size / self.upem
        return w + track * max(0, len(text) - 1)


_FACES = {}

def face(family, wght=400, wdth=100):
    key = (family, wght, wdth)
    if key not in _FACES:
        path = os.path.join(FONTS, "Archivo-var-latin.woff2" if family == "archivo"
                                   else "MartianMono-var-latin.woff2")
        _FACES[key] = Face(path, {"wght": wght, "wdth": wdth})
    return _FACES[key]


def mono_w(text, size, track=0.0, wght=400, wdth=100):
    return face("mono", wght, wdth).width(text, size, track)

def arch_w(text, size, track=0.0, wght=400, wdth=100):
    return face("archivo", wght, wdth).width(text, size, track)

# ------------------------------------------------------------------- data -----

QUERY = """
query($login:String!){
  user(login:$login){
    name login createdAt
    repositories(ownerAffiliations:OWNER, isFork:false, first:100,
                 orderBy:{field:PUSHED_AT, direction:DESC}){
      totalCount
      nodes{
        name isPrivate
        languages(first:10, orderBy:{field:SIZE, direction:DESC}){
          edges{ size node{ name } }
        }
      }
    }
    contributionsCollection{
      totalCommitContributions
      totalPullRequestContributions
      totalRepositoriesWithContributedCommits
      restrictedContributionsCount
      contributionCalendar{
        totalContributions
        weeks{ contributionDays{ date contributionCount weekday } }
      }
    }
  }
}
"""

# Languages GitHub counts that say nothing about what someone actually builds.
LANG_SKIP = {"HTML", "CSS", "SCSS", "Less", "Dockerfile", "Makefile", "Shell",
             "Batchfile", "PowerShell", "Procfile", "Mustache", "Handlebars",
             "EJS", "Blade", "Hack", "Roff", "Nix", "CMake", "Jinja"}


def graphql(token):
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}",
                 "Content-Type": "application/json",
                 "User-Agent": "cognetheus-broadside"})
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = json.load(r)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"][0].get("message", "graphql error"))
    return payload["data"]["user"]


def derive(user):
    """Turn the API payload into exactly the numbers the sheet prints."""
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]

    days = [(d["date"], d["contributionCount"])
            for w in cal["weeks"] for d in w["contributionDays"]]
    days.sort()
    today = datetime.date.today().isoformat()
    days = [(d, n) for d, n in days if d <= today]

    # 12 calendar months, oldest first
    per_month = OrderedDict()
    for d, n in days:
        per_month.setdefault(d[:7], 0)
        per_month[d[:7]] += n
    months = list(per_month.items())[-12:]

    best_key, best_n = max(months, key=lambda kv: kv[1]) if months else ("", 0)
    rec_day, rec_n = max(days, key=lambda kv: kv[1]) if days else ("", 0)

    # current streak, counting back from the most recent day that has data
    streak = 0
    for _, n in reversed(days):
        if n > 0:
            streak += 1
        elif streak:
            break
    # a day with no commits yet shouldn't break a live streak
    if days and days[-1][1] == 0:
        streak = 0
        for _, n in reversed(days[:-1]):
            if n > 0:
                streak += 1
            else:
                break

    sizes = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            nm = e["node"]["name"]
            if nm in LANG_SKIP:
                continue
            sizes[nm] = sizes.get(nm, 0) + e["size"]
    ranked = sorted(sizes.items(), key=lambda kv: -kv[1])
    total_bytes = sum(sizes.values()) or 1
    pcts = [(k, 100.0 * v / total_bytes) for k, v in ranked]
    # a row has to be worth printing: 1% or it joins the tail
    langs = [(k, p) for k, p in pcts if p >= 1.0][:7]
    rest = 100.0 - sum(p for _, p in langs)
    if rest >= 1.0:
        langs.append(("Other", rest))

    return {
        "as_of": today,
        "login": user["login"],
        "since": user["createdAt"][:4],
        "total": cal["totalContributions"],
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "private": cc["restrictedContributionsCount"],
        "repos": user["repositories"]["totalCount"],
        "touched": cc["totalRepositoriesWithContributedCommits"],
        "streak": streak,
        "best_month": {"key": best_key, "n": best_n},
        "record_day": {"date": rec_day, "n": rec_n},
        "months": months,
        "days": days[-182:],          # 26 weeks for the calendar block
        "langs": langs,
    }


def load_data():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        try:
            data = derive(graphql(token))
            with open(CACHE, "w", encoding="utf-8", newline="\n") as f:
                json.dump(data, f, indent=1, sort_keys=True)
                f.write("\n")
            print(f"  data   live from the API, {data['total']} contributions")
            if data["private"] == 0:
                print("  warn   the API reported no private contributions.\n"
                      "         If that is wrong the token cannot see them: add a\n"
                      "         PROFILE_TOKEN secret with read:user.",
                      file=sys.stderr)
            return data
        except (urllib.error.URLError, urllib.error.HTTPError,
                RuntimeError, KeyError, TimeoutError) as exc:
            print(f"  data   API unavailable ({exc}); falling back to the cache",
                  file=sys.stderr)
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            data = json.load(f)
        print(f"  data   cached, {data['total']} contributions")
        return data
    raise SystemExit("no GH_TOKEN and no data.json -- cannot draw the sheet")

# ------------------------------------------------------------ svg plumbing ----

def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def n(v):
    """Trim a float so the output is stable and the files stay small."""
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def txt(x, y, s, size=12, mono=True, wght=400, wdth=100, fill=INK,
        track=0.0, cls="", opacity=None, upper=False):
    """A run of text, always anchored at its start -- x is measured, never guessed."""
    s = str(s)
    if upper:
        s = s.upper()
    fam = "M" if mono else "A"
    bits = [f'<text x="{n(x)}" y="{n(y)}" class="{fam}{(" " + cls) if cls else ""}"',
            f'font-size="{n(size)}"']
    vary = []
    if wght != 400:
        vary.append(f"'wght' {int(wght)}")
    if wdth != 100:
        vary.append(f"'wdth' {n(wdth)}")
    style = []
    if vary:
        style.append("font-variation-settings:" + ",".join(vary))
    if track:
        style.append(f"letter-spacing:{n(track)}px")
    if style:
        bits.append(f'style="{";".join(style)}"')
    bits.append(f'fill="{fill}"')
    if opacity is not None:
        bits.append(f'opacity="{n(opacity)}"')
    return " ".join(bits) + f">{esc(s)}</text>"


def width_of(s, size, mono=True, wght=400, wdth=100, track=0.0, upper=False):
    if upper:
        s = str(s).upper()
    f = mono_w if mono else arch_w
    # browsers add letter-spacing after the final glyph too, so allow for
    # one more unit than the advance widths alone imply
    return f(str(s), size, track, wght, wdth) + track


def rule(x1, y, x2, stroke=RULE, w=1, cls="", dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    c = f' class="{cls}"' if cls else ""
    return (f'<line x1="{n(x1)}" y1="{n(y)}" x2="{n(x2)}" y2="{n(y)}" '
            f'stroke="{stroke}" stroke-width="{n(w)}"{d}{c}/>')


def vrule(x, y1, y2, stroke=RULE, w=1, cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<line x1="{n(x)}" y1="{n(y1)}" x2="{n(x)}" y2="{n(y2)}" '
            f'stroke="{stroke}" stroke-width="{n(w)}"{c}/>')


def rect(x, y, w, h, fill, rx=0, cls="", opacity=None, delay=None):
    a = [f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"']
    if rx:
        a.append(f'rx="{n(rx)}"')
    a.append(f'fill="{fill}"')
    if cls:
        a.append(f'class="{cls}"')
    if opacity is not None:
        a.append(f'opacity="{n(opacity)}"')
    if delay is not None:
        a.append(f'style="animation-delay:{n(delay)}s"')
    return " ".join(a) + "/>"


def halftone(pid, colour, coverage, cell=5.0, angle=45):
    """A dot screen. Coverage is the inked fraction; the dots do the rest."""
    import math
    r = math.sqrt(max(0.0, min(1.0, coverage)) * cell * cell / math.pi)
    return (f'<pattern id="{pid}" width="{n(cell)}" height="{n(cell)}" '
            f'patternUnits="userSpaceOnUse" patternTransform="rotate({angle})">'
            f'<circle cx="{n(cell/2)}" cy="{n(cell/2)}" r="{n(r)}" fill="{colour}"/>'
            f'</pattern>')


def grain(seed=20261208, cell=64, specks=58):
    """Paper tooth: a tiled field of specks. Seeded, so redraws stay byte-stable."""
    state = seed
    def rnd():
        nonlocal state
        state = (1103515245 * state + 12345) % 2147483648
        return state / 2147483648
    out = [f'<pattern id="grain" width="{cell}" height="{cell}" '
           f'patternUnits="userSpaceOnUse">']
    for _ in range(specks):
        x, y = rnd() * cell, rnd() * cell
        r = 0.34 + rnd() * 0.62
        o = 0.04 + rnd() * 0.13
        out.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" '
                   f'fill="{INK}" opacity="{n(o)}"/>')
    out.append("</pattern>")
    return "".join(out)


def register(x, y, size=9, cls="inkA"):
    """A printer's registration crosshair."""
    h = size / 2
    return (f'<g class="{cls}" stroke="{INK_A}" stroke-width="1" fill="none">'
            f'<line x1="{n(x-h-3)}" y1="{n(y)}" x2="{n(x+h+3)}" y2="{n(y)}"/>'
            f'<line x1="{n(x)}" y1="{n(y-h-3)}" x2="{n(x)}" y2="{n(y+h+3)}"/>'
            f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(h)}"/></g>')


def inkbar(x, y, label=True):
    """The ink control strip a printer leaves in the margin.

    It is also this sheet's legend: the four blue blocks are the exact tones
    the calendar uses, lightest to densest.
    """
    out, sw, gap = [], 13, 3
    for i, c in enumerate(RAMP):
        out.append(rect(x + i * (sw + gap), y, sw, sw, c))
    end = x + 4 * (sw + gap)
    out.append(rect(end + 4, y, sw, sw, INK_A))
    if label:
        out.append(txt(x, y + sw + 11, "LESS", 8, track=0.8, fill=MUTE))
        w = width_of("MORE", 8, track=0.8)
        out.append(txt(end - 3 - w, y + sw + 11, "MORE", 8, track=0.8, fill=MUTE))
    return "".join(out), end + 4 + sw


# ------------------------------------------------------------------- styles ---

BASE_CSS = """
/*@FONTS@*/
.A{font-family:'Archivo',system-ui,sans-serif}
.M{font-family:'MartianMono','SFMono-Regular',Consolas,monospace}
.inkA,.inkB{mix-blend-mode:multiply}
.reg{animation:reg .92s cubic-bezier(.17,.89,.26,1) both}
.regA{animation:regA 1.02s cubic-bezier(.17,.89,.26,1) both}
.up{animation:up .64s cubic-bezier(.2,.8,.2,1) both}
.pop{animation:pop .40s cubic-bezier(.2,.9,.2,1) both;transform-box:fill-box;
     transform-origin:center}
.rise{animation:rise .68s cubic-bezier(.2,.86,.2,1) both;transform-box:fill-box;
      transform-origin:center bottom}
.grow{animation:grow .72s cubic-bezier(.2,.86,.2,1) both;transform-box:fill-box;
      transform-origin:left center}
.pen{stroke-dasharray:var(--len);stroke-dashoffset:var(--len);
     animation:pen .9s cubic-bezier(.3,.7,.2,1) both}
.set{animation:set .5s steps(1) both}
.cur{animation:cur 1.05s steps(1) infinite}
@keyframes reg{from{transform:translate(-5px,3px)}}
@keyframes regA{from{transform:translate(6px,-4px)}}
@keyframes up{from{opacity:0;transform:translateY(7px)}}
@keyframes pop{from{opacity:0;transform:scale(.35)}}
@keyframes rise{from{transform:scaleY(0)}}
@keyframes grow{from{transform:scaleX(0)}}
@keyframes pen{to{stroke-dashoffset:0}}
@keyframes set{from{opacity:0}}
@keyframes cur{50%{opacity:0}}
@media(prefers-reduced-motion:reduce){
  *{animation:none!important;stroke-dashoffset:0!important}
}
"""


def sheet(name, height, body, defs="", marks=True, title=""):
    """Wrap a card as one printed sheet: paper, tooth, register marks, ink."""
    extra = "".join([
        grain(),
        halftone("htA", INK_A, 0.42),
        halftone("htA2", INK_A, 0.70),
        halftone("htB", INK_B, 0.34),
        defs,
    ])
    corners = ""
    if marks:
        corners = "".join([register(M - 12, M - 12), register(W - M + 12, M - 12),
                           register(M - 12, height - M + 12),
                           register(W - M + 12, height - M + 12)])
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" '
        f'width="{W}" height="{height}" role="img" '
        f'aria-label="{esc(title or name)}">'
        f"<title>{esc(title or name)}</title>"
        f"<defs>{extra}</defs>"
        f"<style>{BASE_CSS}</style>"
        f'<rect width="{W}" height="{height}" fill="{PAPER}"/>'
        f'<rect width="{W}" height="{height}" fill="url(#grain)"/>'
        f"{corners}{body}"
        f"</svg>"
    )
    return svg


def put(name, svg):
    os.makedirs(SRC, exist_ok=True)
    path = os.path.join(SRC, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
    print(f"  draw   {name:22s} {len(svg):>7,} bytes")

# ------------------------------------------------------------------- pieces ---

def penrule(x1, y, x2, stroke=INK, w=2, delay=0.0, dur=0.9):
    """A rule the pen draws left to right."""
    length = abs(x2 - x1)
    return (f'<line x1="{n(x1)}" y1="{n(y)}" x2="{n(x2)}" y2="{n(y)}" '
            f'stroke="{stroke}" stroke-width="{n(w)}" '
            f'stroke-dasharray="{n(length)}" stroke-dashoffset="{n(length)}" '
            f'style="animation:pen {n(dur)}s cubic-bezier(.3,.7,.2,1) '
            f'{n(delay)}s both"/>')


def fit(s, limit, size, mono=True, wght=400, wdth=100, track=0.0, where=""):
    """Measure before setting. A line that will not fit is a bug, not a surprise."""
    w = width_of(s, size, mono=mono, wght=wght, wdth=wdth, track=track)
    if w > limit:
        print(f"  !! {where}: {w - limit:.0f}px too wide -- {s[:48]!r}",
              file=sys.stderr)
    return s


def eyebrow(y, label, meta="", delay=0.1):
    """A section head: the name, a rule across the measure, a note at the end."""
    out = []
    lw = width_of(label, 10, track=3.0, wght=700, upper=True)
    out.append(txt(M, y, label, 10, wght=700, track=3.0, fill=INK,
                   upper=True, cls="up"))
    right = W - M
    if meta:
        mw = width_of(meta, 8.5, track=1.1, upper=True)
        right = W - M - mw - 16
        out.append(txt(W - M - mw, y - 1, meta, 8.5, track=1.1, fill=MUTE,
                       upper=True, cls="up"))
    out.append(penrule(M + lw + 14, y - 4, right, RULE, 1, delay, 0.8))
    return "".join(out)


def tile(x, y, value, label, width, delay=0.0):
    """One stat tile: the figure in type ink, its name under a blue rule."""
    out = [f'<g class="up" style="animation-delay:{n(delay)}s">']
    out.append(txt(x, y, value, 46, mono=False, wght=800, wdth=112, fill=INK))
    out.append("</g>")
    vw = width_of(value, 46, mono=False, wght=800, wdth=112)
    out.append(f'<g class="grow" style="animation-delay:{n(delay + .12)}s">')
    out.append(rect(x, y + 11, min(max(vw, 34), width - 12), 3, INK_B))
    out.append("</g>")
    out.append(txt(x, y + 30, label, 8.5, track=1.2, fill=MUTE, upper=True,
                   cls="up"))
    return "".join(out)

# -------------------------------------------------------------------- cards ---

def card_masthead(d):
    h = 300
    body = []

    # top margin strip -- the slug line, and the ink control strip
    slug = f"{HOUSE} BROADSIDE · No. 01 · {WHERE}"
    body.append(txt(M, 48, slug, 8.5, track=1.4, fill=MUTE, cls="up"))
    bar, bar_end = inkbar(W - M - 83, 38, label=False)
    body.append(f'<g class="inkB up" style="animation-delay:.3s">{bar}</g>')
    body.append(rule(M, 62, W - M, HAIR))

    # the name, set to the full measure: size falls out of the width, not a guess
    measure = W - 2 * M
    unit = arch_w(NAME, 100, 0, 900, 125) / 100.0
    size = measure / unit
    base = 152

    body.append(f'<g transform="translate(3.5,-2.5)">'
                f'<g class="regA">'
                f'{txt(M, base, NAME, size, mono=False, wght=900, wdth=125, fill=INK_A)}'
                f"</g></g>")
    body.append(f'<g class="reg">'
                f'{txt(M, base, NAME, size, mono=False, wght=900, wdth=125, fill=INK)}'
                f"</g>")
    body.append(penrule(M, 172, W - M, INK, 2.5, 0.5, 1.0))

    # role line
    x = M
    for i, (s, col, wt, tr, sz) in enumerate([
            (ROLE, INK, 700, 3.0, 11),
            ("SENIOR FULL STACK ENGINEER", MUTE, 400, 2.4, 9.5),
            (f"EST. {SINCE}", MUTE, 400, 2.4, 9.5)]):
        if i:
            body.append(rect(x + 4, 192, 3, 3, INK_A))
            x += 15
        body.append(txt(x, 196, s, sz, wght=wt, track=tr, fill=col, upper=True,
                        cls="up"))
        x += width_of(s, sz, wght=wt, track=tr, upper=True)

    for i, line in enumerate(STATEMENT):
        body.append(txt(M, 228 + i * 22, line, 16.5, mono=False, wght=400,
                        fill=INK, cls="up"))

    body.append(rule(M, 262, W - M, HAIR))
    body.append(txt(M, 279, "SET IN ARCHIVO & MARTIAN MONO · TWO INKS ON NEWSPRINT",
                    8.5, track=1.1, fill=MUTE))
    tail = f"RE-INKED {d['as_of'].replace('-', '.')}"
    tw = width_of(tail, 8.5, track=1.1, upper=True)
    body.append(txt(W - M - tw, 279, tail, 8.5, track=1.1, fill=MUTE, upper=True))

    return sheet("masthead", h, "".join(body),
                 title=f"{NAME} -- {ROLE}, {HOUSE}. "
                       f"{' '.join(STATEMENT)}")


def card_signal(d):
    h = 206
    body = [eyebrow(56, "Signal",
                    f"twelve months to {d['as_of'].replace('-', '.')}")]
    col = (W - 2 * M) / 4.0
    tiles = [(f"{d['total']:,}", "contributions"),
             (f"{d['commits']:,}", "commits"),
             (f"{d['repos']}", "repositories"),
             (f"{d['touched']}", "repos touched")]
    for i, (v, lab) in enumerate(tiles):
        body.append(tile(M + i * col, 122, v, lab, col, delay=0.16 + i * 0.08))
        if i:
            body.append(vrule(M + i * col - 16, 92, 142, HAIR))
    note = (f"{d['private']:,} of these landed in private repositories, "
            f"so the sheet undercounts the work")
    body.append(rule(M, 168, W - M, HAIR))
    body.append(txt(M, 186, note, 9, track=0.4, fill=MUTE, upper=True))
    return sheet("signal", h, "".join(body),
                 title=f"Signal: {d['total']} contributions in the last twelve "
                       f"months, {d['commits']} commits, {d['repos']} "
                       f"repositories, {d['touched']} repos touched.")


def card_cadence(d):
    h = 286
    months = d["months"]
    vals = [v for _, v in months]
    peak = max(vals) if vals else 0
    step = max(10, -(-peak // 4))
    top = max(step * 2, -(-peak // step) * step) if peak else step

    x0, x1 = M + 34, W - M
    base, roof = 234, 104
    body = [eyebrow(56, "Cadence", "contributions by month")]

    # axis: two ticks only, hairline and solid, carrying what isn't labelled
    for t in (0, top // 2, top):
        y = base - (t / top) * (base - roof)
        body.append(rule(x0 - 8, y, x1, HAIR if t else RULE))
        lab = f"{t:,}"
        lw = width_of(lab, 8.5)
        body.append(txt(x0 - 14 - lw, y + 3, lab, 8.5, fill=MUTE))

    slot = (x1 - x0) / len(months) if months else 1
    bw = min(24.0, slot - 10)
    hot = max(range(len(months)), key=lambda i: vals[i]) if months else -1
    for i, (key, v) in enumerate(months):
        cx = x0 + i * slot + (slot - bw) / 2
        bh = (v / top) * (base - roof) if top else 0
        last = i == len(months) - 1
        fill = INK_A if i == hot else INK_B
        body.append(f'<g class="rise" style="animation-delay:{n(.2 + i * .045)}s">')
        if bh > 4:
            body.append(f'<path d="M{n(cx)} {n(base)} V{n(base - bh + 4)} '
                        f'q0 -4 4 -4 h{n(bw - 8)} q4 0 4 4 V{n(base)} Z" '
                        f'fill="{fill}" class="{"inkA" if i == hot else "inkB"}"/>')
        elif v:
            body.append(rect(cx, base - max(bh, 1.5), bw, max(bh, 1.5), fill))
        body.append("</g>")

        mi = int(key[5:7]) - 1
        body.append(txt(cx + (bw - width_of(MONTHS[mi], 8.5, track=.6)) / 2, base + 16,
                        MONTHS[mi], 8.5, track=.6, fill=MUTE))
        # label the extreme and the live month; nothing else
        if i == hot or last:
            lab = f"{v:,}"
            lw = width_of(lab, 10.5, wght=700)
            body.append(txt(cx + (bw - lw) / 2, base - bh - 9, lab, 10.5,
                            wght=700, fill=INK, cls="up",
                            opacity=None))
        if last:
            tag = "so far"
            tw = width_of(tag, 8, track=.9, upper=True)
            body.append(txt(cx + (bw - tw) / 2, base + 27, tag, 8, track=.9,
                            fill=FAINT, upper=True))

    bm = d["best_month"]
    if bm["key"]:
        y, mo = bm["key"].split("-")
        note = (f"busiest month {MONTHS[int(mo) - 1]} {y} at {bm['n']:,} "
                f"· printed in orange")
        body.append(txt(M, 272, note, 8.5, track=.7, fill=MUTE, upper=True))
    return sheet("cadence", h, "".join(body),
                 title="Contributions by month over the last twelve months; the "
                       "busiest month is highlighted.")


def card_press(d):
    h = 292
    days = d["days"]
    # rebuild calendar columns, Sunday first, from the dates themselves
    cols, cur = [], []
    for date, cnt in days:
        wd = (datetime.date.fromisoformat(date).weekday() + 1) % 7
        if wd == 0 and cur:
            cols.append(cur)
            cur = []
        if not cols and not cur and wd:
            cur = [None] * wd        # pad the first, partial week
        cur.append((date, cnt, wd))
    if cur:
        cols.append(cur)
    cols = cols[-26:]

    nz = sorted(c for _, c in days if c > 0)
    def q(p):
        return nz[min(len(nz) - 1, int(len(nz) * p))] if nz else 1
    cuts = [max(1, q(.30)), max(2, q(.58)), max(3, q(.82))]
    cuts = sorted(set(cuts)) or [1, 2, 3]
    while len(cuts) < 3:
        cuts.append(cuts[-1] + 1)

    def bucket(c):
        if c <= 0:
            return -1
        for i, cut in enumerate(cuts):
            if c <= cut:
                return i
        return 3

    cell, gap = 16, 4
    pitch = cell + gap
    gx, gy = M + 26, 112
    body = [eyebrow(56, "The press run", f"{len(cols)} weeks, one block a day")]

    for r, lab in ((1, "M"), (3, "W"), (5, "F")):
        body.append(txt(M, gy + r * pitch + cell - 4, lab, 8.5, fill=MUTE))

    seen = None
    for ci, colv in enumerate(cols):
        first = next((v for v in colv if v), None)
        if first:
            mo = first[0][5:7]
            if mo != seen:
                seen = mo
                body.append(txt(gx + ci * pitch, gy - 8, MONTHS[int(mo) - 1],
                                8.5, track=.6, fill=MUTE))
        for v in colv:
            if not v:
                continue
            date, cnt, wd = v
            x, y = gx + ci * pitch, gy + wd * pitch
            b = bucket(cnt)
            delay = 0.18 + (ci * 7 + wd) * 0.0035
            if b < 0:
                body.append(f'<rect x="{n(x)}" y="{n(y)}" width="{cell}" '
                            f'height="{cell}" fill="none" stroke="{HAIR}" '
                            f'stroke-width="1" class="pop" '
                            f'style="animation-delay:{n(delay)}s"/>')
            else:
                body.append(f'<g class="inkB">'
                            + rect(x, y, cell, cell, RAMP[b], 1.5, "pop", delay=delay)
                            + "</g>")

    # key: the ramp, with the range each tone stands for
    kx = gx + 26 * pitch + 26
    body.append(txt(kx, gy + 4, "key", 8.5, track=1.6, fill=INK, wght=700, upper=True))
    ranges = [f"1-{cuts[0]}" if cuts[0] > 1 else "1",
              f"{cuts[0]+1}-{cuts[1]}", f"{cuts[1]+1}-{cuts[2]}",
              f"{cuts[2]+1}+"]
    body.append(f'<rect x="{n(kx)}" y="{n(gy + 18)}" width="14" height="14" '
                f'fill="none" stroke="{HAIR}"/>')
    body.append(txt(kx + 22, gy + 29, "none", 8.5, fill=MUTE))
    for i, rg in enumerate(ranges):
        yy = gy + 18 + (i + 1) * 21
        body.append(f'<g class="inkB">{rect(kx, yy, 14, 14, RAMP[i], 1.5)}</g>')
        body.append(txt(kx + 22, yy + 11, rg, 8.5, fill=MUTE))

    rec = d["record_day"]
    body.append(rule(M, 262, W - M, HAIR))
    if rec["date"]:
        y, mo, dd = rec["date"].split("-")
        body.append(txt(M, 280,
                        f"heaviest sheet {MONTHS[int(mo)-1]} {int(dd)}, {y} "
                        f"at {rec['n']} in the day", 8.5, track=.7, fill=MUTE,
                        upper=True))
    tail = f"streak {d['streak']} days"
    tw = width_of(tail, 8.5, track=.7, upper=True)
    body.append(txt(W - M - tw, 280, tail, 8.5, track=.7, fill=MUTE, upper=True))
    return sheet("press", h, "".join(body),
                 title=f"Daily contributions over the last {len(cols)} weeks, "
                       f"drawn as a block per day in four ink densities.")


def card_stack(d):
    langs = d["langs"]
    h = 118 + len(langs) * 25 + 44
    body = [eyebrow(56, "What it's written in", "by bytes, own repositories")]
    peak = max((p for _, p in langs), default=1)
    lx, bx = M, M + 124
    bmax = W - M - 58 - bx
    for i, (name, pct) in enumerate(langs):
        y = 104 + i * 25
        body.append(txt(lx, y + 11, name, 10.5, fill=INK if i < 3 else MUTE,
                        wght=600 if i < 3 else 400, cls="up"))
        bw = max(2.0, (pct / peak) * bmax)
        body.append(f'<g class="grow" style="animation-delay:{n(.2 + i * .06)}s">')
        body.append(f'<g class="inkB"><path d="M{n(bx)} {n(y)} '
                    f'h{n(bw - 4)} q4 0 4 4 v6 q0 4 -4 4 H{n(bx)} Z" '
                    f'fill="{INK_B}"/></g>')
        body.append("</g>")
        body.append(txt(bx + bw + 9, y + 11, f"{pct:.1f}%", 9.5, wght=600,
                        fill=INK, cls="up"))
    y = 104 + len(langs) * 25 + 12
    body.append(rule(M, y, W - M, HAIR))
    body.append(txt(M, y + 18,
                    "markup, config and lockfiles left out · this is the code",
                    8.5, track=.7, fill=MUTE, upper=True))
    return sheet("stack", h, "".join(body),
                 title="Languages by bytes across own repositories: "
                       + ", ".join(f"{k} {v:.1f}%" for k, v in langs))


def card_now(d):
    h = 338
    body = [eyebrow(56, "On press", "what I'm actually doing")]
    y = 100
    for i, (org, l1, l2) in enumerate(NOW):
        dl = 0.18 + i * 0.14
        body.append(f'<g class="inkA">{rect(M, y - 9, 7, 7, INK_A, 0, "pop", delay=dl)}</g>')
        body.append(txt(M + 17, y, org, 10, wght=700, track=2.6, fill=INK,
                        upper=True, cls="up"))
        ow = width_of(org, 10, wght=700, track=2.6, upper=True)
        body.append(penrule(M + 17 + ow + 12, y - 4, W - M, HAIR, 1, dl + .1, .7))
        body.append(f'<g class="up" style="animation-delay:{n(dl + .14)}s">')
        body.append(txt(M + 17, y + 24, l1, 14.5, mono=False, fill=INK))
        body.append(txt(M + 17, y + 44, l2, 14.5, mono=False, fill=INK))
        body.append("</g>")
        y += 70
    body.append(rule(M, 308, W - M, HAIR))
    line = "case studies at cognetheus.dev/projects"
    body.append(txt(M, 326, line, 8.5, track=1.0, fill=MUTE, upper=True))
    lw = width_of(line, 8.5, track=1.0, upper=True)
    body.append(f'<g class="inkA">'
                f'<rect x="{n(M + lw + 8)}" y="318" width="7" height="9" '
                f'fill="{INK_A}" class="cur"/></g>')
    return sheet("now", h, "".join(body),
                 title="On press: " + " / ".join(f"{o}: {a} {b}" for o, a, b in NOW))


def card_work(d):
    """The work index: a catalogue entry per project.

    Three lines each -- name and what it is, what it does, what it is built
    with -- with the dates hung in the right margin. Every line is measured
    against the measure before it is set.
    """
    rows, pitch, y0 = PROJECTS, 76, 116
    h = y0 + len(rows) * pitch + 40
    body = [eyebrow(56, "Selected work", "six of them")]
    for i, (name, sub, dates, desc, stack) in enumerate(rows):
        y = y0 + i * pitch
        dl = 0.16 + i * 0.06
        body.append(f'<g class="inkA">'
                    + rect(M, y - 10, 7, 7, INK_A, 0, "pop", delay=dl) + "</g>")
        x = M + 17
        body.append(txt(x, y, name, 15, mono=False, wght=700, fill=INK, cls="up"))
        x += width_of(name, 15, mono=False, wght=700)
        body.append(rect(x + 7, y - 5, 3, 3, INK_A))
        body.append(txt(x + 17, y, sub, 12.5, mono=False, fill=MUTE, cls="up"))
        used = x + 17 + width_of(sub, 12.5, mono=False)

        dw = width_of(dates, 8.5, track=.5, upper=True)
        if used > W - M - dw - 24:
            print(f"  !! work/{name}: title row crowds the dates", file=sys.stderr)
        body.append(txt(W - M - dw, y - 1, dates, 8.5, track=.5, fill=MUTE,
                        upper=True, cls="up"))

        fit(desc, W - 2 * M - 17, 13.5, mono=False, where=f"work/{name}")
        body.append(f'<g class="up" style="animation-delay:{n(dl + .1)}s">'
                    + txt(M + 17, y + 23, desc, 13.5, mono=False, fill=MUTE)
                    + "</g>")
        body.append(txt(M + 17, y + 42, stack, 8.5, track=.5, fill=MUTE,
                        cls="up"))
        body.append(rule(M, y + 54, W - M, HAIR))
    body.append(txt(M, h - 18,
                    "architecture write-ups at cognetheus.dev/projects",
                    8.5, track=1.0, fill=MUTE, upper=True))
    return sheet("work", h, "".join(body),
                 title="Selected work: "
                       + " / ".join(f"{a}, {b}: {d}" for a, b, _, d, _ in rows))


def card_oss(d):
    rows, pitch, y0 = OSS, 54, 112
    h = y0 + len(rows) * pitch + 18
    body = [eyebrow(56, "Open source", "github.com/cognetheus")]
    for i, (name, desc) in enumerate(rows):
        y = y0 + i * pitch
        dl = 0.16 + i * 0.07
        body.append(f'<g class="inkA">'
                    + rect(M, y - 9, 7, 7, INK_A, 0, "pop", delay=dl) + "</g>")
        body.append(txt(M + 17, y, name, 11, wght=700, track=.6, fill=INK,
                        cls="up"))
        fit(desc, W - 2 * M - 17, 13.5, mono=False, where=f"oss/{name}")
        body.append(f'<g class="up" style="animation-delay:{n(dl + .1)}s">'
                    + txt(M + 17, y + 20, desc, 13.5, mono=False, fill=MUTE)
                    + "</g>")
        body.append(rule(M, y + 32, W - M, HAIR))
    return sheet("oss", h, "".join(body),
                 title="Open source: " + " / ".join(f"{a}: {b}" for a, b in rows))


def card_contact(d):
    h = 248
    body = [eyebrow(56, "Work with me", WHERE)]
    body.append(txt(M, 116, "Senior full-stack and AI engagements.", 27,
                    mono=False, wght=700, wdth=104, fill=INK, cls="up"))
    for i, line in enumerate([
            "Architecture reviews, 0-to-1 builds, and retrieval systems that have",
            "to survive contact with production."]):
        fit(line, W - 2 * M, 15, mono=False, where="contact")
        body.append(txt(M, 150 + i * 21, line, 15, mono=False, fill=MUTE,
                        cls="up"))
    body.append(rule(M, 196, W - M, HAIR))
    chans = ["cognetheus.dev", "linkedin.com/in/cognetheus",
             "upwork", "cognetheus@gmail.com"]
    x = M
    for i, c in enumerate(chans):
        if i:
            body.append(rect(x + 3, 211, 3, 3, INK_A))
            x += 14
        body.append(txt(x, 215, c, 9.5, track=.5, fill=INK, cls="up"))
        x += width_of(c, 9.5, track=.5)
    tail = "the stamps above are the live links"
    tw = width_of(tail, 8.5, track=.9, upper=True)
    body.append(txt(W - M - tw, 215, tail, 8.5, track=.9, fill=MUTE, upper=True))
    return sheet("contact", h, "".join(body),
                 title="Work with me: senior full-stack and AI engagements. "
                       "Architecture reviews, 0-to-1 builds, and retrieval "
                       "systems that have to survive contact with production. "
                       + ", ".join(chans))


def card_colophon(d):
    """The colophon: what the sheet was printed with, and how.

    A broadside earns one. It is also where the method goes on the record --
    the inks, the type, the press, and the fact that the colour was measured
    rather than chosen.
    """
    h = 360
    body = [eyebrow(56, "Colophon", f"rev {d['as_of'].replace('-', '.')}")]

    # the inks, with the actual ink beside each name
    body.append(txt(M, 104, "inks", 9, wght=700, track=2.0, fill=INK, upper=True))
    inks = [(INK_A, "Fluorescent orange", INK_A.upper(),
             "display type, register marks, the emphasised bar"),
            (INK_B, "Blue", INK_B.upper(),
             "every data mark, screened to four densities"),
            (INK, "Overprint", INK.upper(),
             "body type, where the two inks cross")]
    for i, (col, name, hexv, role) in enumerate(inks):
        y = 124 + i * 26
        body.append(f'<g class="inkB">'
                    + rect(M, y, 13, 13, col, 1.5, "pop", delay=.18 + i * .07)
                    + "</g>")
        body.append(txt(M + 22, y + 10, name, 10.5, mono=False, wght=600,
                        fill=INK, cls="up"))
        body.append(txt(M + 158, y + 10, hexv, 9, track=.4, fill=MUTE, cls="up"))
        body.append(txt(M + 232, y + 10, role, 10.5, mono=False, fill=MUTE,
                        cls="up"))

    body.append(rule(M, 214, W - M, HAIR))

    # type and press, side by side
    body.append(txt(M, 234, "type", 9, wght=700, track=2.0, fill=INK, upper=True))
    body.append(txt(M, 254, "Archivo for display, Martian Mono for figures",
                    10.5, mono=False, fill=MUTE))
    body.append(txt(M, 270, "and labels. Both subset to the glyphs each sheet",
                    10.5, mono=False, fill=MUTE))
    body.append(txt(M, 286, "sets, then inlined, because an SVG loaded as",
                    10.5, mono=False, fill=MUTE))
    body.append(txt(M, 302, "an image cannot fetch anything.",
                    10.5, mono=False, fill=MUTE))

    body.append(vrule(M + 420, 226, 306, HAIR))
    body.append(txt(M + 446, 234, "press", 9, wght=700, track=2.0, fill=INK,
                    upper=True))
    body.append(txt(M + 446, 254, "A GitHub Action, nightly at 02:10 UTC. The",
                    10.5, mono=False, fill=MUTE))
    body.append(txt(M + 446, 270, "figures come live from the GraphQL API.",
                    10.5, mono=False, fill=MUTE))
    body.append(txt(M + 446, 286, "The colour was measured, not chosen: ramp",
                    10.5, mono=False, fill=MUTE))
    body.append(txt(M + 446, 302, "and pair both cleared a palette validator.",
                    10.5, mono=False, fill=MUTE))

    body.append(rule(M, 320, W - M, HAIR))
    body.append(txt(M, 340, "every figure on these sheets is listed in numbers.md",
                    8.5, track=1.0, fill=MUTE, upper=True))
    rev = f"sheet {d['as_of'].replace('-', '.')}"
    rw = width_of(rev, 8.5, track=1.0, upper=True)
    body.append(txt(W - M - rw, 340, rev, 8.5, track=1.0, fill=MUTE, upper=True))

    return sheet("colophon", h, "".join(body),
                 title="Colophon. Inks: fluorescent orange #ff6c2f for display, "
                       "blue #37569a for data, their overprint #37241c for body "
                       "type. Set in Archivo and Martian Mono. Printed by a "
                       "GitHub Action nightly at 02:10 UTC from live GraphQL "
                       "figures.")


def card_stamp(key, label):
    """A rubber stamp.

    Drawn at the size it is shown. Scaling an SVG down shrinks its type with
    it, and a label set for a 52px stamp is unreadable at 34. The interior is
    left as bare paper so the words sit at 12.9:1 -- the orange frames the
    stamp, it does not sit behind the reading.
    """
    h, pad, size, track = 38, 14, 11, 1.4
    tw = width_of(label, size, wght=700, track=track, upper=True)
    w = int(tw + pad * 2 + 8)
    tilt = {"site": -1.2, "linkedin": .9, "upwork": -.7, "mail": 1.1, "cv": -.9}[key]
    i, fw, fh = 2.5, 0, 0
    fw, fh = w - i * 2, h - i * 2
    body = [
        f'<g transform="rotate({tilt} {w/2} {h/2})">',
        f'<rect x="{n(i)}" y="{n(i)}" width="{n(fw)}" height="{n(fh)}" rx="2.5" '
        f'fill="{PAPER}"/>',
        f'<g class="inkA">'
        f'<rect x="{n(i)}" y="{n(i)}" width="{n(fw)}" height="{n(fh)}" rx="2.5" '
        f'fill="none" stroke="{INK_A}" stroke-width="2.2"/>'
        f'<rect x="{n(i + 3.4)}" y="{n(i + 3.4)}" width="{n(fw - 6.8)}" '
        f'height="{n(fh - 6.8)}" rx="1.5" fill="none" stroke="{INK_A}" '
        f'stroke-width=".7" opacity=".7"/></g>',
        txt(pad + 4, h / 2 + size * 0.35, label, size, wght=700, track=track,
            fill=INK, upper=True),
        "</g>",
    ]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" role="img" aria-label="{esc(label)}">'
            f"<title>{esc(label)}</title>"
            f'<defs>{grain(seed=991 + len(label), cell=48, specks=22)}</defs>'
            f"<style>{BASE_CSS}</style>"
            f'<rect width="{w}" height="{h}" fill="{PAPER}"/>'
            f'<rect width="{w}" height="{h}" fill="url(#grain)"/>'
            f'{"".join(body)}</svg>')


def write_table(d):
    """Every figure on the sheet, as text.

    The orange emphasis ink sits at 2.48:1 on this paper -- under the 3:1 bar --
    so the marks it carries owe the reader relief: a direct label on the sheet,
    and this table, which also gives anyone on a screen reader the numbers
    without the pictures.
    """
    bm, rec = d["best_month"], d["record_day"]
    out = [
        "# The numbers on the sheet",
        "",
        f"Re-inked {d['as_of']}. Written by `draw.py`; do not edit by hand.",
        "",
        "## Signal, last twelve months",
        "",
        "| | |",
        "|---|---|",
        f"| Contributions | {d['total']:,} |",
        f"| Commits | {d['commits']:,} |",
        f"| Pull requests | {d['prs']:,} |",
        f"| In private repositories | {d['private']:,} |",
        f"| Repositories | {d['repos']} |",
        f"| Repositories contributed to | {d['touched']} |",
        f"| Current streak | {d['streak']} days |",
        "",
        "## Contributions by month",
        "",
        "| Month | Contributions |",
        "|---|---:|",
    ]
    for key, v in d["months"]:
        y, mo = key.split("-")
        star = " (busiest)" if key == bm["key"] else ""
        out.append(f"| {MONTHS[int(mo) - 1].title()} {y}{star} | {v:,} |")
    out += ["", f"Busiest day: {rec['date']} at {rec['n']}.", "",
            "## Languages by bytes, own repositories", "",
            "| Language | Share |", "|---|---:|"]
    for name, pct in d["langs"]:
        out.append(f"| {name} | {pct:.1f}% |")
    out += ["", "Markup, styling, config and lockfiles are excluded.", ""]
    path = os.path.join(HERE, "NUMBERS.md")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    print("  write  NUMBERS.md")


def main():
    print("drawing the broadside")
    d = load_data()
    # The sheets that get printed, in the order they are read. cadence and oss
    # are drawn but left off the run: cadence says the same thing as the press
    # run, and the repositories are already listed on the profile page itself.
    for name, card in (("masthead", card_masthead), ("signal", card_signal),
                       ("press", card_press), ("stack", card_stack),
                       ("now", card_now), ("work", card_work),
                       ("contact", card_contact), ("colophon", card_colophon)):
        put(f"{name}.svg", card(d))
    for key, label in STAMPS:
        put(f"stamp-{key}.svg", card_stamp(key, label))
    write_table(d)


if __name__ == "__main__":
    main()
