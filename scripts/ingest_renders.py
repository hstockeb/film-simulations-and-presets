#!/usr/bin/env python3
"""File exported renders into samples/, and build the thumbnails.

    python3 scripts/ingest_renders.py ~/Pictures/Presets_Tests

Every JPEG is matched to a preset by filename — which is why the render set is
built with one RAW copy per preset, named after it, and exported with "original
filename". A render with no matching preset is reported, not guessed at.

Renders land in samples/<family>/ at 1200px on the long edge, thumbnails in
samples/thumbs/<family>/ at 600px. Both are written with sips, which is on
every Mac; nothing else here needs installing.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

FAMILY = {                    # preset folder -> samples/ subfolder
    "Fuji": "fuji",
    "Ilford": "ilford",
    "Kodak": "kodak",
    "Landscape": "landscape",
    "Leica": "leica",
    "Modern Trends": "modern",
    "Personal": "personal",
}
FULL, THUMB = 1200, 600
RED, GREEN, DIM, OFF = "\033[31m", "\033[32m", "\033[2m", "\033[0m"


def resize(src: str, dest: str, px: int) -> None:
    """Write src to dest as a JPEG, px on the long edge (macOS sips)."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    subprocess.run(["sips", "-s", "format", "jpeg", "-Z", str(px),
                    src, "--out", dest],
                   check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)


def main() -> int:
    """Match each exported JPEG to its preset and file it under samples/."""
    ap = argparse.ArgumentParser(
        description="File exported renders into samples/ and build thumbnails.",
        epilog="Renders must be named after their preset (export with "
               '"original filename" from a make_render_set.py folder).')
    ap.add_argument("src_dir", help="folder of exported JPEG renders")
    ap.add_argument("--frame", default="",
                    help="file under samples/<FRAME>/ instead of samples/ "
                         "(a second sample photo, e.g. --frame pehoe)")
    ap.add_argument("--suffix", default="",
                    help='take only JPEGs whose name ends in this suffix and '
                         'strip it (e.g. --suffix " pehoe")')
    args = ap.parse_args()
    src_dir = os.path.abspath(args.src_dir)
    root = os.path.join("samples", args.frame) if args.frame else "samples"
    if not os.path.isdir(src_dir):
        sys.exit(f"no such folder: {src_dir}")
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

    # preset basename -> family, from the presets themselves
    where: dict[str, str] = {}
    for dirpath, _, names in os.walk("presets"):
        top = os.path.relpath(dirpath, "presets").split(os.sep)[0]
        for n in names:
            if n.endswith(".xmp"):
                where[os.path.splitext(n)[0]] = FAMILY.get(top, top.lower())

    renders = sorted(n for n in os.listdir(src_dir) if n.lower().endswith(".jpg")
                     and os.path.splitext(n)[0].endswith(args.suffix))
    if not renders:
        sys.exit(f"no JPEGs in {src_dir}")

    done, orphans = 0, []
    for name in renders:
        stem = os.path.splitext(name)[0]
        stem = stem[: len(stem) - len(args.suffix)] if args.suffix else stem
        family = where.get(stem)
        if family is None:
            orphans.append(stem)
            continue
        src = os.path.join(src_dir, name)
        resize(src, os.path.join(root, family, stem + ".jpg"), FULL)
        resize(src, os.path.join(root, "thumbs", family, stem + ".jpg"), THUMB)
        done += 1

    print(f"{GREEN}OK{OFF}  {done} renders filed into {root}/ (+ thumbs)")
    missing = sorted(set(where) - {os.path.splitext(n)[0] for n in renders})
    if missing:
        print(f"{DIM}{len(missing)} presets have no render yet:{OFF}")
        for m in missing:
            print(f"    {m}")
    if orphans:
        print(f"{RED}{len(orphans)} renders matched no preset:{OFF}")
        for o in orphans:
            print(f"    {o}")
    return 1 if orphans else 0


if __name__ == "__main__":
    sys.exit(main())
