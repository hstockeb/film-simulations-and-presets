#!/usr/bin/env python3
"""Correct the converging verticals in every sample render — once.

    python3 scripts/straighten_samples.py --dry-run FILE OUT   # preview one file
    python3 scripts/straighten_samples.py --yes-already-checked  # all samples

ALREADY APPLIED to every sample in the repo: never run it on them again.

The sample frame was shot with the camera tipped slightly up, so verticals
converge: the lamp post on the left leans right, the boat poles and the building
on the right lean left, about 3.7° apart across the frame. Measured roll is
~0.1°, so this is a keystone correction (Lightroom's Upright → Vertical), not a
rotation. The bottom edge stays put and the top is widened, so no border has to
be cropped and every render keeps its 3:2 frame.

Every render is the same frame, so the same correction applies to all of them.
Thumbnails are rebuilt from the corrected full-size images. Re-running would
correct twice — this is a one-off; the long-term fix is Upright in the render set.
"""

from __future__ import annotations

import argparse
import glob
import math
import os
import sys

from PIL import Image

KEYSTONE = -0.0031      # degrees of lean per pixel from centre, at 1200 px wide


def straighten(im: Image.Image) -> Image.Image:
    """Keystone-correct one image, keeping its size."""
    w, h = im.size
    k = KEYSTONE * 1200 / w
    # how far in the top corners must be sampled from for verticals to stand up
    d = math.tan(math.radians(-k * (w / 2))) * h
    quad = (d, 0, 0, h, w, h, w - d, 0)       # UL, LL, LR, UR in the source
    return im.transform(im.size, Image.QUAD, quad, resample=Image.BICUBIC)


def save_like(src_im: Image.Image, im: Image.Image, path: str) -> None:
    """Save im to path with src_im's EXIF, ICC profile and XMP."""
    # Keep the embedded develop settings (XMP) too: they are the record of how
    # each render was made, and dropping them loses that.
    im.save(path, quality=92, subsampling=0, exif=src_im.info.get("exif", b""),
            icc_profile=src_im.info.get("icc_profile"),
            xmp=src_im.info.get("xmp", b""))


def main(argv: list[str] | None = None) -> int:
    """Preview on one file, or straighten every sample (guarded)."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", nargs=2, metavar=("FILE", "OUT"),
                    help="straighten FILE into OUT and touch nothing else")
    ap.add_argument("--yes-already-checked", action="store_true",
                    help="really rewrite every sample (they are already straightened)")
    args = ap.parse_args(argv)
    if args.dry_run:
        src = Image.open(args.dry_run[0])
        save_like(src, straighten(src.convert("RGB")), args.dry_run[1])
        return 0
    if not args.yes_already_checked:
        ap.error("refusing to run: the samples are already straightened. "
                 "Use --dry-run, or --yes-already-checked on fresh renders only.")
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    full = [p for p in glob.glob("samples/**/*.jpg", recursive=True)
            if "/thumbs/" not in p and not p.endswith("contact-sheet.jpg")]
    for p in full:
        src = Image.open(p)
        out = straighten(src.convert("RGB"))
        save_like(src, out, p)
        rel = os.path.relpath(p, "samples")
        thumb = os.path.join("samples/thumbs", rel)
        if os.path.exists(thumb):
            t = Image.open(thumb)
            save_like(t, out.resize(t.size, Image.LANCZOS), thumb)
    print(f"straightened {len(full)} renders (+ thumbnails)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
