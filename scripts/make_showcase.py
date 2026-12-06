#!/usr/bin/env python3
"""Build the showcase assets: contact sheet, social preview, family GIFs, site data.

    python3 scripts/make_showcase.py              everything below
    python3 scripts/make_showcase.py --site-only  only site/ (looks.json + pages)

  samples/contact-sheet.jpg      every look on one sheet, laid out like a film
                                 contact sheet — numbered frames, edge print
  samples/social-preview.png     1280x640 card for Settings → Social preview
  samples/gifs/<family>.gif      a loop through one family, top of its README
  site/looks.json                what the before/after site reads

Everything is read from presets/ and samples/, so re-run after re-rendering.
Personal/ gets a frame on the contact sheet and a place on the site but no GIF
and no README edit — that folder is kept exactly as used.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
import urllib.parse

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_galleries import FAMILIES, KINDS, kind, presets_in

ORIGINAL = "samples/DSC04687_original.jpg"
# Second sample photo (Lago Pehoé), filed by ingest_renders.py --frame pehoe.
# Its original is the camera's own RAW decode, not a Lightroom flat export.
FRAMES = [("lake", "Lake", ORIGINAL, "samples"),
          ("pehoe", "Pehoé", "samples/pehoe/DSC09289_original.jpg", "samples/pehoe")]
FONTS = "/System/Library/Fonts/"
EDGE_FONT = FONTS + "Supplemental/DIN Condensed Bold.ttf"
CAPTION_FONT = FONTS + "Avenir Next Condensed.ttc"
TITLE_FONT = FONTS + "Avenir Next.ttc"

FILM_BASE = (18, 16, 14)
SPROCKET = (46, 41, 36)
EDGE_INK = (232, 150, 58)       # the orange of a Kodak edge print
CAPTION_INK = (222, 216, 204)

GIF_WIDTH = 480
GIF_COLORS = 64
GIF_MS = 900
GIF_LINE = "<!-- family-loop -->"

# (family heading, sample dir, folder, stem, preset path, caption, mono)
Look = tuple[str, str, str, str, str, str, bool]
Made = tuple[str, tuple[int, int]]


def split_line(items: list[Look]) -> str:
    n = sum(1 for it in items if kind(it[2]) == "sims")
    return f"{n} film & camera simulations · {len(items) - n} presets"


def families_of(items: list[Look]) -> list[str]:
    """Family headings in first-seen order."""
    fams: list[str] = []
    for it in items:
        if it[0] not in fams:
            fams.append(it[0])
    return fams


def font(path: str, size: int, index: int = 0) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype(path, size, index=index)
    except OSError:
        return ImageFont.load_default()


def looks() -> list[Look]:
    """[(family heading, sample dir, folder, stem, preset path, caption, mono)]"""
    out: list[Look] = []
    for folder, sample_dir, heading, _, _ in FAMILIES:
        if not os.path.isdir(os.path.join("presets", folder)):
            continue
        for stem, preset, caption, mono in presets_in(folder):
            if os.path.exists(f"samples/{sample_dir}/{stem}.jpg"):
                out.append((heading, sample_dir, folder, stem, preset, caption, mono))
    return out


def fit(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.ImageFont, width: int) -> str:
    """Shorten text with an ellipsis until it fits width."""
    if draw.textlength(text, font=fnt) <= width:
        return text
    while text and draw.textlength(text + "…", font=fnt) > width:
        text = text[:-1]
    return text.rstrip() + "…"


# --- contact sheet -------------------------------------------------------------

def contact_sheet(items: list[Look], out: str = "samples/contact-sheet.jpg") -> Made:
    cols, fw, fh, gap, margin = 10, 240, 160, 14, 40
    top, bottom = 36, 44                      # edge band above, caption below
    row_h = top + fh + bottom
    rows = -(-len(items) // cols)
    header = 110
    W = margin * 2 + cols * fw + (cols - 1) * gap
    H = header + rows * row_h + margin
    sheet = Image.new("RGB", (W, H), FILM_BASE)
    d = ImageDraw.Draw(sheet)

    title = font(TITLE_FONT, 40, index=2)     # Demi Bold
    sub = font(TITLE_FONT, 20, index=5)
    edge = font(EDGE_FONT, 17)
    cap = font(CAPTION_FONT, 16, index=5)     # Medium

    d.text((margin, 30), "Lightroom Presets & Film Simulations", font=title,
           fill=CAPTION_INK)
    d.text((margin, 78), f"{split_line(items)} · one frame, Lake Villarrica",
           font=sub, fill=(150, 144, 134))

    prev_family = None
    for i, (family, sdir, _, stem, _, caption, _) in enumerate(items):
        r, c = divmod(i, cols)
        x = margin + c * (fw + gap)
        y = header + r * row_h

        # sprocket holes run along the edge band, as on a strip of 35mm
        for sx in range(x + 6, x + fw - 10, 20):
            d.rounded_rectangle((sx, y + 4, sx + 11, y + 13), 2, fill=SPROCKET)
        label = str(i + 1)
        if family != prev_family:
            label += "   " + family.upper()
            prev_family = family
        d.text((x + 2, y + 16), label, font=edge, fill=EDGE_INK)

        im = Image.open(f"samples/thumbs/{sdir}/{stem}.jpg").convert("RGB")
        sheet.paste(im.resize((fw, fh), Image.LANCZOS), (x, y + top))
        d.text((x + 1, y + top + fh + 9), fit(d, caption, cap, fw - 2), font=cap,
               fill=CAPTION_INK)

    sheet.save(out, quality=86, optimize=True, progressive=True)
    return out, sheet.size


# --- social preview ------------------------------------------------------------

SOCIAL_SLICES = ["", "Kodak - Portra_400", "Fujifilm - Velvia",
                 "Leica-style - Chrome", "Kodak - Tri-X_400"]

# one card for the repo and the landing page, one for each half of the site
CARDS = [
    ("samples/social-preview.png", SOCIAL_SLICES,
     "Lightroom Presets & Film Simulations", None),
    ("samples/social-preview-simulations.png", SOCIAL_SLICES,
     "Film & Camera Simulations", "sims"),
    ("samples/social-preview-presets.png",
     ["", "Landscape - Storm_Sky", "Modern - Golden_Hour_Family",
      "Landscape - Andean_Autumn", "Landscape - Red_Filter"],
     "Lightroom Presets", "presets"),
]


def card_subtitle(items: list[Look], only: str | None) -> str:
    if only is None:
        return split_line(items)
    mine = [it for it in items if kind(it[2]) == only]
    return f"{len(mine)} looks · {' · '.join(families_of(mine))}"


def social_preview(items: list[Look], out: str = "samples/social-preview.png",
                   slices: list[str] = SOCIAL_SLICES,
                   title: str = "Lightroom Presets & Film Simulations",
                   only: str | None = None) -> Made:
    W, H = 1280, 640
    by_stem = {it[3]: it for it in items}
    src = Image.open(ORIGINAL).convert("RGB")
    scale = W / src.width
    y0 = (round(src.height * scale) - H) // 2

    def cover(path: str) -> Image.Image:
        im = Image.open(path).convert("RGB")
        im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
        return im.crop((0, y0, W, y0 + H))

    card = Image.new("RGB", (W, H))
    slice_w = W // len(slices)
    labels = []
    for n, stem in enumerate(slices):
        if stem and stem in by_stem:
            it = by_stem[stem]
            im = cover(f"samples/{it[1]}/{stem}.jpg")
            labels.append(it[5])
        else:
            im = cover(ORIGINAL)
            labels.append("Original")
        x = n * slice_w
        card.paste(im.crop((x, 0, x + slice_w, H)), (x, 0))

    # darken the lower third for the title, then draw the slice seams
    shade = Image.new("L", (1, H))
    for y in range(H):
        t = max(0.0, (y - H * 0.38) / (H * 0.40))
        shade.putpixel((0, y), int(235 * min(1.0, t) ** 1.2))
    card.paste(Image.new("RGB", (W, H), (10, 9, 8)), (0, 0),
               shade.resize((W, H)))
    d = ImageDraw.Draw(card)
    for n in range(1, len(slices)):
        d.line((n * slice_w, 0, n * slice_w, H), fill=(245, 240, 230), width=2)

    lab = font(EDGE_FONT, 22)
    for n, text in enumerate(labels):
        d.text((n * slice_w + 14, 16), text.upper(), font=lab, fill=(250, 246, 238),
               stroke_width=2, stroke_fill=(0, 0, 0))

    d.text((64, 470), title,
           font=font(TITLE_FONT, 50, index=2), fill=(250, 246, 238))
    d.text((66, 540), f"{card_subtitle(items, only)} — for RAW from any camera",
           font=font(TITLE_FONT, 24, index=5), fill=(214, 206, 192))
    card.save(out, optimize=True)
    return out, card.size


# --- family GIFs ---------------------------------------------------------------

def gif_frame(path: str, caption: str, fnt: ImageFont.ImageFont) -> Image.Image:
    im = Image.open(path).convert("RGB")
    im = im.resize((GIF_WIDTH, round(GIF_WIDTH * im.height / im.width)), Image.LANCZOS)
    band = 28
    canvas = Image.new("RGB", (GIF_WIDTH, im.height + band), (17, 17, 17))
    canvas.paste(im, (0, 0))
    d = ImageDraw.Draw(canvas)
    w = d.textlength(caption, font=fnt)
    d.text(((GIF_WIDTH - w) / 2, im.height + 6), caption, font=fnt, fill=(235, 235, 235))
    return canvas


def family_gifs(items: list[Look]) -> list[tuple[str, int]]:
    fnt = font(FONTS + "Supplemental/Arial Bold.ttf", 14)
    os.makedirs("samples/gifs", exist_ok=True)
    made = []
    for folder, sdir, heading, _, _ in FAMILIES:
        if folder == "Personal":
            continue
        fam = [it for it in items if it[2] == folder]
        if not fam:
            continue
        frames = [gif_frame(ORIGINAL, "the unedited original", fnt)]
        frames += [gif_frame(f"samples/{sdir}/{it[3]}.jpg", it[5], fnt) for it in fam]
        durations = [GIF_MS * 2] + [GIF_MS] * len(fam)
        pal = [f.convert("P", palette=Image.ADAPTIVE, colors=GIF_COLORS) for f in frames]
        out = f"samples/gifs/{sdir}.gif"
        pal[0].save(out, save_all=True, append_images=pal[1:], duration=durations,
                    loop=0, optimize=True)
        made.append((out, os.path.getsize(out)))
        add_gif_to_readme(folder, sdir, heading)
    return made


def add_gif_to_readme(folder: str, sdir: str, heading: str) -> None:
    """Put the loop straight under the family page's opening line, once."""
    path = f"presets/{folder}/README.md"
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    tag = (f'<p align="center"><img src="../../samples/gifs/{sdir}.gif" width="480" '
           f'alt="the same frame through every {heading} look"></p> {GIF_LINE}')
    lines = [ln for ln in lines if GIF_LINE not in ln]
    # after the H1, its summary paragraph, and the blank line that ends it
    i = 1
    while i < len(lines) and lines[i].strip() == "":
        i += 1
    while i < len(lines) and lines[i].strip() != "":
        i += 1
    lines[i:i] = ["", tag]
    text = "\n".join(lines).replace(tag + "\n\n\n", tag + "\n\n")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


# --- site data -----------------------------------------------------------------

def site_data(items: list[Look], out: str = "site/looks.json") -> str:
    q = urllib.parse.quote
    fams = []
    for folder, sdir, heading, _, blurb in FAMILIES:
        fam = [it for it in items if it[2] == folder]
        if not fam:
            continue
        fams.append({
            "name": heading, "blurb": blurb, "slug": sdir, "kind": kind(folder),
            "looks": [{
                "name": it[5], "mono": it[6],
                "image": q(f"samples/{sdir}/{it[3]}.jpg"),
                "thumb": q(f"samples/thumbs/{sdir}/{it[3]}.jpg"),
                "preset": q(it[4]),
                "frames": {fid: {"image": q(f"{root}/{sdir}/{it[3]}.jpg"),
                                 "thumb": q(f"{root}/thumbs/{sdir}/{it[3]}.jpg")}
                           for fid, _, _, root in FRAMES
                           if os.path.exists(f"{root}/{sdir}/{it[3]}.jpg")},
            } for it in fam],
        })
    data = {"original": q(ORIGINAL),
            "frames": [{"id": fid, "name": nm, "original": q(orig)}
                       for fid, nm, orig, _ in FRAMES if os.path.exists(orig)],
            "count": len(items), "summary": split_line(items),
            "kinds": [{"id": k, "name": n} for k, n in KINDS], "families": fams}
    os.makedirs("site", exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    return out


# --- site pages ----------------------------------------------------------------

SITE = "https://hstockeb.github.io/film-simulations-and-presets/"
REPO = "https://github.com/hstockeb/film-simulations-and-presets"
FONTS_CSS = ("https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600"
             "&family=Inter:wght@400;500;600&display=swap")
SITE_NAME = "Film Simulations & Presets"
CARD_SIZE = (1280, 640)        # the social cards social_preview() draws
SAMPLE_SIZE = (1200, 800)      # every render in samples/<family>/
THUMB_SIZE = (600, 400)        # every render in samples/thumbs/<family>/

# a frame of film in the edge-print orange, for the browser tab
FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" rx="6" fill="#12100e"/>
<rect x="5" y="9" width="22" height="14" rx="2" fill="#e8963a"/>
<g fill="#12100e"><rect x="7" y="10.5" width="3" height="2" rx=".5"/>\
<rect x="14.5" y="10.5" width="3" height="2" rx=".5"/>\
<rect x="22" y="10.5" width="3" height="2" rx=".5"/>\
<rect x="7" y="19.5" width="3" height="2" rx=".5"/>\
<rect x="14.5" y="19.5" width="3" height="2" rx=".5"/>\
<rect x="22" y="19.5" width="3" height="2" rx=".5"/></g>
</svg>
"""

# page dir, kind, <title>, heading, share card, one-line pitch, the door's look
SECTIONS = [
    ("simulations", "sims", "Film & Camera Simulations", "Film &amp; Camera Simulations",
     "samples/social-preview-simulations.png",
     "Kodak, Fuji, Ilford and Leica looks for Lightroom — drag across one photograph to see every one.",
     "Kodak - Portra_400"),
    ("presets", "presets", "Presets", "Presets",
     "samples/social-preview-presets.png",
     "Landscape, modern and personal looks for Lightroom — drag across one photograph to see every one.",
     "Landscape - Storm_Sky"),
]


def head(title: str, desc: str, card: str, root: str, path: str) -> str:
    """<head> with description, canonical, Open Graph and Twitter tags.

    path is the page's place under SITE ("" or "simulations/"); every URL a
    crawler reads is absolute, because share previews do not resolve relative ones.
    """
    e = html.escape
    url = SITE + path
    image = SITE + card
    alt = f"The same photograph split into slices, each developed with a different look — {title}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#12100e">
<link rel="icon" href="{root}favicon.svg" type="image/svg+xml">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(SITE_NAME)}">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{image}">
<meta property="og:image:width" content="{CARD_SIZE[0]}">
<meta property="og:image:height" content="{CARD_SIZE[1]}">
<meta property="og:image:alt" content="{e(alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{image}">
<meta name="twitter:image:alt" content="{e(alt)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{FONTS_CSS.replace("&", "&amp;")}" rel="stylesheet">
<link href="{root}app.css" rel="stylesheet">
</head>
"""


def switcher(current: str) -> str:
    links = ['<a href="../{}/"{}>{}</a>'.format(
                 d, ' aria-current="page"' if d == current else "",
                 "Film simulations" if k == "sims" else "Presets")
             for d, k, *_ in SECTIONS]
    return '<nav class="switch" aria-label="Sections">{}</nav>'.format("".join(links))


SKIP = '<a class="skip" href="#main">Skip to content</a>'


def section_page(d: str, k: str, title: str, heading: str, card: str, pitch: str) -> str:
    w, h = SAMPLE_SIZE
    return head(f"{title} for Lightroom", pitch + " Free, CC BY 4.0, for RAW from any camera.",
                card, "../", d + "/") + f"""<body data-kind="{k}" data-root="../">
{SKIP}
<header>
  <div>
    <h1><a class="home" href="../">{heading}</a></h1>
    <p id="summary"></p>
  </div>
  <div class="actions">
    {switcher(d)}
    <a class="btn primary" id="dl-all" href="#">Download all (.zip)</a>
    <a class="btn" href="{REPO}">GitHub</a>
  </div>
</header>

<main id="main" tabindex="-1">
  <section class="stage" aria-label="Before and after">
    <div class="compare" id="compare" tabindex="0" role="slider"
         aria-label="Divider between the original and the look" aria-describedby="hint"
         aria-valuemin="0" aria-valuemax="100" aria-valuenow="50" aria-valuetext="50% original, 50% look">
      <img id="before" alt="the unedited original" width="{w}" height="{h}" decoding="async">
      <img id="after" class="after" alt="" width="{w}" height="{h}" decoding="async">
      <div class="handle" aria-hidden="true"></div>
      <span class="tag left edge" aria-hidden="true">Original</span>
      <span class="tag right edge" id="tag-look" aria-hidden="true"></span>
    </div>
    <div class="caption">
      <div aria-live="polite" aria-atomic="true">
        <div class="edge" id="cap-family"></div>
        <h2 id="cap-name"></h2>
      </div>
      <div class="frames" id="frames" role="group" aria-label="Sample photo"></div>
      <a class="btn" id="dl-one" download>Download preset (.xmp)</a>
    </div>
    <p class="hint" id="hint">Drag across the photo · <kbd>←</kbd> <kbd>→</kbd> move the divider · <kbd>↑</kbd> <kbd>↓</kbd> step through the looks</p>
    <noscript><p class="nojs">The viewer needs JavaScript. Every look is also in the
    <a href="{REPO}">GitHub repository</a>.</p></noscript>
  </section>

  <aside id="list" aria-label="Looks"></aside>
</main>

{FOOTER}
<script src="../app.js"></script>
</body>
</html>
"""


FOOTER = """<footer>
  Every image is the same frame, developed at the same exposure — what changes is only the look.
  Import the .zip as it is — Lightroom Classic: Presets panel → + → Import Presets; Lightroom: File → Import Profiles &amp; Presets.
  Free to use, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
</footer>"""


def landing_page(items: list[Look]) -> str:
    q = urllib.parse.quote
    w, h = SAMPLE_SIZE
    by_stem = {it[3]: it for it in items}
    doors = []
    for d, k, _title, heading, _, pitch, pick in SECTIONS:
        mine = [it for it in items if kind(it[2]) == k]
        it = by_stem[pick]
        doors.append(f"""  <a class="door" href="{d}/">
    <div class="frame">
      <img src="{q(ORIGINAL)}" alt="" width="{w}" height="{h}" decoding="async">
      <img class="look" src="{q(f"samples/{it[1]}/{it[3]}.jpg")}" alt="" width="{w}" height="{h}" decoding="async">
    </div>
    <div class="count edge">{len(mine)} looks · {" · ".join(families_of(mine))}</div>
    <h2>{heading}</h2>
    <p>{pitch}</p>
    <span class="go" aria-hidden="true">Explore →</span>
  </a>""")
    summary = html.escape(split_line(items))
    zip_all = REPO + "/releases/latest/download/Film-Simulations-and-Presets.zip"
    return head("Film Simulations & Presets for Lightroom",
                f"{split_line(items)} for Lightroom, for RAW from any camera. Free, CC BY 4.0.",
                "samples/social-preview.png", "", "") + f"""<body>
{SKIP}
<header>
  <div>
    <h1>Film Simulations &amp; Presets</h1>
    <p>{summary} · for Lightroom, on RAW from any camera</p>
  </div>
  <div class="actions">
    <a class="btn primary" href="{zip_all}">Download all {len(items)} (.zip)</a>
    <a class="btn" href="{REPO}">GitHub</a>
  </div>
</header>

<main class="landing" id="main" tabindex="-1">
  <p>Two collections. The simulations reach for how a real film or a camera maker renders
  light; the presets are looks of their own. Hover to see one, then step inside to
  compare every look against the untouched original.</p>
  <div class="doors">
{chr(10).join(doors)}
  </div>
</main>

{FOOTER}
</body>
</html>
"""


def site_pages(items: list[Look]) -> list[str]:
    written = []
    pages = [("site/index.html", landing_page(items)), ("site/favicon.svg", FAVICON)]
    for d, k, title, heading, card, pitch, _ in SECTIONS:
        os.makedirs("site/" + d, exist_ok=True)
        pages.append((f"site/{d}/index.html", section_page(d, k, title, heading, card, pitch)))
    for path, text in pages:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--site-only", action="store_true",
                    help="write only site/ (looks.json, pages, favicon); leave the "
                         "contact sheet, social cards, GIFs and family READMEs alone")
    args = ap.parse_args(argv)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    items = looks()
    print(f"{len(items)} looks")
    if not args.site_only:
        made = [("contact sheet", contact_sheet(items))]
        made += [("social card", social_preview(items, out, sl, t, only))
                 for out, sl, t, only in CARDS]
        for label, (path, size) in made:
            print(f"wrote {label} {path} {size[0]}x{size[1]}, "
                  f"{os.path.getsize(path) / 1e6:.2f} MB")
        for path, nbytes in family_gifs(items):
            print(f"wrote {path}, {nbytes / 1e6:.2f} MB")
    print(f"wrote {site_data(items)}")
    for path in site_pages(items):
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
