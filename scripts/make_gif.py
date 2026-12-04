#!/usr/bin/env python3
"""Build the animated preview GIF used at the top of the README.

    python3 scripts/make_gif.py

Cycles the unedited original and a spread of looks over the same frame, each
captioned with the name it carries in Lightroom. Deliberately a selection, not
all 79: every frame carries its own colour palette, so a full set lands around
3 MB, which is not something to put at the top of a README. The static grids
further down cover everything.

Frames are read from samples/, so re-run this after re-rendering. Needs
Pillow (pip install pillow). --out and --font override the defaults below.
"""

from __future__ import annotations

import argparse
import os
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

NS = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
      "crs": "http://ns.adobe.com/camera-raw-settings/1.0/"}

WIDTH = 560
COLORS = 64
MS = 900                      # per frame; the original gets a longer beat
OUT = "samples/preview.gif"
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

# A spread across families, colour and monochrome, mild to extreme. Names are
# preset filenames without the extension.
PICKS = [
    "Kodak - Portra_400", "Kodak - Kodachrome_64", "Kodak - Gold_200",
    "Kodak - Ektar_100",
    "Fujifilm - Velvia", "Fujifilm - Classic_Neg", "Fuji - 400H",
    "Leica-style - Standard", "Leica-style - Chrome", "Leica-style - Bleach",
    "Landscape - Storm_Sky", "Modern - Golden_Hour_Family",
    "Modern - Moody_Dark_Matte (no auto)",
    "Fujifilm - Acros", "Kodak - Tri-X_400",
    "Leica-style - Monochrom High Contrast", "Leica-style - Blue",
]


def short_names() -> dict[str, str]:
    """preset basename -> the ShortName Lightroom shows."""
    out: dict[str, str] = {}
    for dirpath, _, names in os.walk("presets"):
        for n in names:
            if not n.endswith(".xmp"):
                continue
            stem = os.path.splitext(n)[0]
            desc = ET.parse(os.path.join(dirpath, n)).getroot().find(
                "rdf:RDF/rdf:Description", NS)
            li = None if desc is None else desc.find(
                "crs:ShortName/rdf:Alt/rdf:li", NS)
            out[stem] = li.text if li is not None and li.text else stem
    return out


def find_render(stem: str) -> str | None:
    """Path of the full-size render for a preset, or None if not rendered."""
    for family in ("fuji", "ilford", "kodak", "landscape", "leica", "modern",
                   "personal"):
        p = os.path.join("samples", family, stem + ".jpg")
        if os.path.exists(p):
            return p
    return None


def frame(path: str, caption: str,
          font: ImageFont.FreeTypeFont | ImageFont.ImageFont) -> Image.Image:
    """One GIF frame: the render, scaled to WIDTH, captioned underneath."""
    im = Image.open(path).convert("RGB")
    im = im.resize((WIDTH, round(WIDTH * im.height / im.width)), Image.LANCZOS)
    # Caption sits in a band under the image rather than over it, so it never
    # covers the thing being judged.
    band = 30
    canvas = Image.new("RGB", (WIDTH, im.height + band), (17, 17, 17))
    canvas.paste(im, (0, 0))
    d = ImageDraw.Draw(canvas)
    w = d.textlength(caption, font=font)
    d.text(((WIDTH - w) / 2, im.height + 7), caption, font=font,
           fill=(235, 235, 235))
    return canvas


def main() -> int:
    """Assemble the frames and write the GIF."""
    ap = argparse.ArgumentParser(
        description="Build samples/preview.gif from a spread of the renders.")
    ap.add_argument("--out", default=OUT,
                    help="output GIF (default: %(default)s in the repo)")
    ap.add_argument("--font", default=FONT,
                    help="TrueType font for the captions; falls back to "
                         "Pillow's built-in font if missing (default: %(default)s)")
    args = ap.parse_args()
    # Resolve a user-given --out against where they ran from, before chdir.
    out = args.out if args.out == OUT else os.path.abspath(args.out)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    names = short_names()
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont
    try:
        font = ImageFont.truetype(args.font, 15)
    except OSError:
        font = ImageFont.load_default()

    original = "samples/DSC04687_original.jpg"
    if not os.path.exists(original):
        sys.exit(f"missing {original}")

    frames = [frame(original, "the unedited original", font)]
    durations = [MS * 2]
    missing = []
    for stem in PICKS:
        path = find_render(stem)
        if path is None:
            missing.append(stem)
            continue
        frames.append(frame(path, names.get(stem, stem), font))
        durations.append(MS)
    frames.append(frames[0])          # settle back on the original
    durations.append(MS * 2)

    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=COLORS) for f in frames]
    pal[0].save(out, save_all=True, append_images=pal[1:],
                duration=durations, loop=0, optimize=True)

    print(f"wrote {out} — {len(pal)} frames, {os.path.getsize(out) / 1e6:.2f} MB")
    if missing:
        print("no render for: " + ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
