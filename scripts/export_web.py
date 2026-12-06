#!/usr/bin/env python3
"""Copy the viewer data into the website repo (hernanstockebrand.com /presets).

    python3 scripts/export_web.py ~/Repos/hernanstockebrand_com

Writes <site>/public/presets-assets/: looks.json (from site/looks.json), every
sample the viewer uses (both sample photos, full size and thumbnails) and the
.xmp presets, so each look downloads from the website itself. Run
make_showcase.py --site-only first. The folder is replaced as a whole.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import urllib.parse


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    site = os.path.abspath(os.path.expanduser(sys.argv[1]))
    if not os.path.isdir(os.path.join(site, "public")):
        sys.exit(f"no public/ in {site}")
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    data = json.load(open("site/looks.json", encoding="utf-8"))

    paths = {f["original"] for f in data.get("frames", [])} | {data["original"], "samples/social-preview.png"}
    for fam in data["families"]:
        for L in fam["looks"]:
            paths |= {L["image"], L["thumb"], L["preset"]}
            for fr in L.get("frames", {}).values():
                paths |= {fr["image"], fr["thumb"]}

    dest = os.path.join(site, "public", "presets-assets")
    shutil.rmtree(dest, ignore_errors=True)
    for p in sorted(paths):
        src = urllib.parse.unquote(p)
        out = os.path.join(dest, src)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copy2(src, out)
    with open(os.path.join(dest, "looks.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print(f"OK  {len(paths)} files + looks.json -> {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
