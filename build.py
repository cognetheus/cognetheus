#!/usr/bin/env python3
"""
Press the drawn sheets: subset the fonts and ink them into the SVGs.

src/*.svg carry a /*@FONTS@*/ marker. For each sheet this collects the
characters it actually sets, subsets Archivo and Martian Mono down to exactly
those glyphs, and writes them in as base64 @font-face rules -- so GitHub
renders the real typefaces with no external request, and an <img> SVG (which
may not fetch anything) still gets its type.

Layout features, kerning included, are dropped on purpose: draw.py positions
every string from the raw advance widths, so with no kerning the rendered text
matches the measurement exactly and no label can drift into its neighbour.

Both faces are variable, so one file per family covers every weight and width
the sheet uses.

    python draw.py && python build.py
"""

import base64, io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
IMG = os.path.join(HERE, "img")
FONTS = os.path.join(HERE, "fonts")

FAMILIES = {
    "Archivo": ("Archivo-var-latin.woff2", "100 900", "62% 125%"),
    "MartianMono": ("MartianMono-var-latin.woff2", "100 800", "75% 112.5%"),
}

TEXT_RE = re.compile(r"<(?:text|title)\b[^>]*>(.*?)</(?:text|title)>", re.S)
ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'"}


def chars_used(svg):
    found = set()
    for chunk in TEXT_RE.findall(svg):
        for ent, ch in ENTITIES.items():
            chunk = chunk.replace(ent, ch)
        found.update(chunk)
    found.update(" ")
    return found


def subset(path, text):
    from fontTools import subset as ftsubset
    from fontTools.ttLib import TTFont
    opts = ftsubset.Options()
    opts.flavor = "woff2"
    opts.layout_features = []          # no kerning: metrics stay predictable
    opts.name_IDs = [1, 2, 3, 6]
    opts.name_legacy = False
    opts.notdef_outline = False
    opts.recalc_bounds = True
    opts.drop_tables += ["DSIG"]
    font = TTFont(path)
    ftsubset.Subsetter(options=opts).subset_fonts = None  # keep linters quiet
    sub = ftsubset.Subsetter(options=opts)
    sub.populate(text="".join(sorted(text)))
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    font.close()
    return buf.getvalue()


def face_rule(family, data, weight, stretch):
    b64 = base64.b64encode(data).decode("ascii")
    return (f"@font-face{{font-family:'{family}';font-style:normal;"
            f"font-weight:{weight};font-stretch:{stretch};"
            f"font-display:block;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


def main():
    if not os.path.isdir(SRC):
        raise SystemExit("no src/ -- run draw.py first")
    os.makedirs(IMG, exist_ok=True)
    cache, total = {}, 0
    names = sorted(f for f in os.listdir(SRC) if f.endswith(".svg"))
    if not names:
        raise SystemExit("src/ holds no sheets -- run draw.py first")

    for name in names:
        with open(os.path.join(SRC, name), encoding="utf-8") as f:
            svg = f.read()
        used = chars_used(svg)
        # only carry the families this sheet actually sets -- a stamp that is
        # all Martian Mono has no business shipping an Archivo subset
        wanted = {"Archivo": 'class="A' in svg, "MartianMono": 'class="M' in svg}
        rules = []
        for family, (fname, weight, stretch) in FAMILIES.items():
            if not wanted.get(family):
                continue
            key = (family, "".join(sorted(used)))
            if key not in cache:
                cache[key] = subset(os.path.join(FONTS, fname), used)
            rules.append(face_rule(family, cache[key], weight, stretch))
        out = svg.replace("/*@FONTS@*/", "".join(rules))
        if out == svg:
            print(f"  !! {name}: no /*@FONTS@*/ marker found", file=sys.stderr)
        path = os.path.join(IMG, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        total += len(out)
        fams = "+".join(k[0] for k, v in wanted.items() if v)
        print(f"  press  {name:22s} {len(out):>8,} bytes  ({len(used)} glyphs, {fams})")
    print(f"  press  {'total':22s} {total:>8,} bytes across {len(names)} sheets")


if __name__ == "__main__":
    main()
