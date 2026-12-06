#!/usr/bin/env python3
"""Generate the render galleries in the README and in each preset folder.

    python3 scripts/make_galleries.py

Writes only the block between <!-- gallery:start --> and <!-- gallery:end -->,
so the prose around it is hand-written and survives a rebuild:

  README.md                    one representative render per family
  presets/<Family>/README.md   that family's full grid, split colour/monochrome

Links are built from the files actually on disk, so a render that does not exist
cannot be linked to, and a new one is picked up by re-running this. Images live
only in samples/; the folder pages point back at them rather than keeping a
second copy of 79 JPEGs.
"""

from __future__ import annotations

import argparse
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import NamedTuple

NS = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
      "crs": "http://ns.adobe.com/camera-raw-settings/1.0/"}
CRS = "{http://ns.adobe.com/camera-raw-settings/1.0/}"
START, END = "<!-- gallery:start -->", "<!-- gallery:end -->"
REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

# preset folder, samples/ folder, heading, the render that represents it on the
# front page, one-line description
FAMILIES = [
    ("Fuji", "fuji", "Fuji", "Fujifilm - Velvia",
     "camera film simulations + the film stocks they were named after"),
    ("Ilford", "ilford", "Ilford", "Ilford - HP5_Plus",
     "British black & white stocks"),
    ("Kodak", "kodak", "Kodak", "Kodak - Portra_400",
     "negative, slide and cine emulsions"),
    ("Landscape", "landscape", "Landscape", "Landscape - Storm_Sky",
     "land-first colour — green as a subject, not a distraction"),
    ("Leica", "leica", "Leica", "Leica-style - Chrome",
     "the aesthetic direction of Leica's in-camera Looks"),
    ("Modern Trends", "modern", "Modern Trends", "Modern - Golden_Hour_Family",
     "current editorial and social looks"),
    ("Personal", "personal", "Personal", "Vicuna_2026",
     "hand-built from single trips — not camera-agnostic"),
]


# The collection is two things: emulations of real films and camera looks, and
# presets that are simply looks of their own.
SIMULATIONS = {"Fuji", "Ilford", "Kodak", "Leica"}
KINDS = [("sims", "Film & camera simulations"), ("presets", "Presets")]
KIND_BLURB = {
    "sims": "Emulations of real film stocks and of camera makers' built-in looks.",
    "presets": "Looks of their own — not modelled on any film or camera.",
}


class Preset(NamedTuple):
    """One preset file, as the galleries need it."""

    stem: str      # filename without .xmp — also the render's filename
    path: str      # path to the .xmp, relative to the repo root
    caption: str   # what Lightroom shows (ShortName, else Name)
    mono: bool


def kind(folder: str) -> str:
    """Which half of the collection a preset folder belongs to."""
    return "sims" if folder in SIMULATIONS else "presets"


def meta(path: str) -> tuple[str, bool]:
    """(caption Lightroom shows, is black & white) for one preset file."""
    desc = ET.parse(path).getroot().find("rdf:RDF/rdf:Description", NS)
    if desc is None:
        raise ValueError(f"{path}: no rdf:Description")

    def text(tag: str) -> str:
        # The Personal/ presets carry an empty <crs:ShortName> rather than none
        # at all, so an element being present is not the same as it having a
        # caption — fall through on empty text too.
        li = desc.find(f"crs:{tag}/rdf:Alt/rdf:li", NS)
        return li.text.strip() if li is not None and li.text else ""

    # Name is "<code> - <title>" (presets/numbers.json); the caption drops the code.
    caption = text("ShortName") or re.sub(r"^[A-Z]\d{2} - ", "", text("Name") or "") \
        or os.path.basename(path)
    return caption, desc.get(CRS + "ConvertToGrayscale") == "True"


def presets_in(folder: str) -> list[Preset]:
    """Every preset of one family, sorted by caption."""
    out = []
    for dirpath, _, names in os.walk(os.path.join("presets", folder)):
        for n in sorted(names):
            if n.endswith(".xmp"):
                p = os.path.join(dirpath, n)
                caption, mono = meta(p)
                out.append(Preset(os.path.splitext(n)[0], p, caption, mono))
    return sorted(out, key=lambda r: r.caption.lower())


def q(p: str) -> str:
    """URL-quote a repo path for a Markdown/HTML link."""
    return urllib.parse.quote(p)


def esc(s: str) -> str:
    """Escape text for an HTML attribute or element body."""
    return s.replace("&", "&amp;").replace('"', "&quot;")


def plural(n: int, word: str) -> str:
    """'1 preset', '2 presets'."""
    return f"{n} {word}{'' if n == 1 else 's'}"


def cell(stem: str, preset: str, caption: str, sample_dir: str, up: str,
         sub: str | None = None, width: int = 33,
         alt: str | None = None) -> str | None:
    """One gallery <td>, or None when the render is not on disk."""
    full = f"samples/{sample_dir}/{stem}.jpg"
    thumb = f"samples/thumbs/{sample_dir}/{stem}.jpg"
    if not os.path.exists(full):
        return None
    link = sub or f'<a href="{up}{q(preset)}">preset&nbsp;.xmp</a>'
    return (f'<td width="{width}%" align="center"><a href="{up}{q(full)}">'
            f'<img src="{up}{q(thumb)}" width="100%" alt="{esc(alt or caption)}"></a>'
            f'<br><b>{esc(caption)}</b><br><sub>{link}</sub></td>')


def grid(cells: list[str], per_row: int = 3) -> str:
    """Lay cells out in an HTML table, padding the last row."""
    if not cells:
        return ""
    out = ["<table>"]
    width = 100 // per_row
    for i in range(0, len(cells), per_row):
        row = cells[i:i + per_row]
        out.append("<tr>")
        out += row
        out += [f'<td width="{width}%"></td>'] * (per_row - len(row))
        out.append("</tr>")
    out.append("</table>")
    return "\n".join(out)


def splice(path: str, block: str, fallback_header: str | None = None) -> str:
    """Replace the marked region in path, keeping everything around it."""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            s = fh.read()
        if START in s and END in s:
            pre, rest = s.split(START, 1)
            _, post = rest.split(END, 1)
            new = pre + START + "\n\n" + block.rstrip() + "\n\n" + END + post
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)
            return "updated"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write((fallback_header or "") + START + "\n\n" + block.rstrip()
                 + "\n\n" + END + "\n")
    return "created"


def main() -> int:
    """Rebuild the front-page grid and every family page's grid."""
    ap = argparse.ArgumentParser(
        description=__doc__.split("\n\n")[0],
        epilog="Only the text between the gallery markers is rewritten.")
    ap.add_argument("--repo", default=REPO,
                    help="repository root (default: the folder above scripts/)")
    args = ap.parse_args()
    os.chdir(args.repo)

    # --- front page: one render per family, linking to the family's page,
    # split into the simulations and the presets that are looks of their own ---
    cells: dict[str, list[str]] = {"sims": [], "presets": []}
    for folder, sample_dir, heading, pick, blurb in FAMILIES:
        rows = presets_in(folder)
        if not rows:
            continue
        stem = pick if any(r.stem == pick for r in rows) else rows[0].stem
        page = f"presets/{folder}/README.md"
        sub = '{}<br><a href="{}"><b>{} →</b></a>'.format(
            blurb, q(page), plural(len(rows), "preset"))
        c = cell(stem, page, heading, sample_dir, "", sub=sub, width=33,
                 alt=f"{heading} family sample")
        if c:
            cells[kind(folder)].append(c)
    count = {k: sum(len(presets_in(f[0])) for f in FAMILIES if kind(f[0]) == k)
             for k in cells}
    front = "\n\n".join(
        f"### {name} · {count[k]}\n\n{KIND_BLURB[k]}\n\n{grid(cells[k])}"
        for k, name in KINDS if cells[k])
    print("README.md front grid: {}".format(splice("README.md", front)))

    # --- one page per family, prose preserved ---
    for folder, sample_dir, heading, _, blurb in FAMILIES:
        rows = presets_in(folder)
        colour = [r for r in rows if not r.mono]
        mono = [r for r in rows if r.mono]
        parts = []
        for label, group in (("Colour", colour), ("Monochrome", mono)):
            cs = [c for c in (cell(r.stem, r.path, r.caption, sample_dir, "../../")
                              for r in group) if c]
            if not cs:
                continue
            parts.append((f"## {label}\n\n{grid(cs)}") if (colour and mono)
                         else grid(cs))
        path = os.path.join("presets", folder, "README.md")
        header = f"# {heading}\n\n{blurb[0].upper() + blurb[1:]}.\n\n"
        state = splice(path, "\n\n".join(parts), fallback_header=header)
        shown = sum(1 for r in rows
                    if os.path.exists(f"samples/{sample_dir}/{r.stem}.jpg"))
        print(f"  {path:<34} {len(rows):2d} presets, {shown:2d} rendered  ({state})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
