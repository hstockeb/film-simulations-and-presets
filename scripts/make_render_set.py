#!/usr/bin/env python3
"""Build a render set: one copy of a RAW per preset, each with an XMP sidecar.

    python3 scripts/make_render_set.py ~/photos/DSC04687.ARW ~/Pictures/render-set

Produces, for every preset under presets/:

    <outdir>/Kodak - Portra_400.ARW     a copy of the RAW
    <outdir>/Kodak - Portra_400.xmp     that preset's settings as a sidecar

Import the folder into Lightroom Classic — it reads the sidecars on import (or
Metadata > Read Metadata from Files) — then export with "original filename" and
the JPEGs come out named exactly as samples/<family>/ expects.

This is the LRTimelapse trick: no scripting of Lightroom, no plugin, and the
presets need not be installed. Adobe's engine still does all the rendering.

A preset .xmp and a sidecar .xmp are not the same file. A preset carries
catalogue fields — its own UUID, Name/ShortName/Group, the Supports* flags —
that describe it as an entry in the Presets panel; a sidecar describes one
photo. This strips those and keeps the develop settings, the tone curve, and
the nested <crs:Look> block, which is what pins the base profile (Adobe Color /
Adobe Monochrome). Losing that block would silently change every render.

Exposure: 76 of the 79 presets carry no crs:Exposure2012 at all — they rely on
Lightroom to supply it, via Auto Tone for most. A sidecar is read literally, so
without --exposure the renders land at 0.00, well under the existing
samples/ renders. The default bakes a constant so the set stays comparable;
pass --exposure none to leave it out.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

CRS = "http://ns.adobe.com/camera-raw-settings/1.0/"

# Preset-catalogue fields. They describe an entry in the Presets panel, not a
# photo, so they have no place in a sidecar.
DROP_ATTRS = (
    "PresetType", "Cluster", "UUID",
    "SupportsAmount", "SupportsAmount2", "SupportsColor", "SupportsMonochrome",
    "SupportsHighDynamicRange", "SupportsNormalDynamicRange",
    "SupportsSceneReferred", "SupportsOutputReferred",
    "RequiresRGBTables", "ShowInPresets", "ShowInQuickActions",
    "CameraModelRestriction", "Copyright", "ContactInfo",
)
DROP_BLOCKS = ("Name", "ShortName", "Group")

# Hand-built complete edits rather than looks layered on a normalised frame,
# so they keep their own exposure — see the normalise argument below.
PERSONAL = "Personal"

# A preset stores its profile as a *stub*: <crs:Look crs:Stubbed="true">, a
# reference the preset engine resolves when you apply it. Reading a sidecar
# does not go through that engine, so a stub does not resolve — for a colour
# preset that is invisible, because the fallback is Adobe Color, which is what
# it wanted anyway. For a monochrome preset it means no conversion at all: the
# photo renders in colour with its Gray Mixer inert.
#
# The block below is the resolved form, captured from Lightroom Classic 18.5.1
# by setting a photo to Adobe Monochrome and doing Metadata > Save Metadata to
# File. What makes it work is crs:LookTable inside <crs:Parameters>; the
# profile is layered over a base of Adobe Standard, not over Adobe Monochrome.
#
# One field was dropped from the captured block: crs:Clarity2012="+8", which is
# exactly the Clarity of the preset that happened to be on that photo, so it
# leaked in rather than belonging to the profile. Leaving it would have added
# +8 Clarity to all 14 monochrome renders.
# The digest identifies Adobe Standard *for one camera model* — this one was
# captured on the A7R III. Re-capture it the same way if you build a render set
# from a different body, or the profile may not resolve.
MONO_BASE_PROFILE = "Adobe Standard"
MONO_PROFILE_DIGEST = "1190F46307A5C20FD8A2E991D5D31B17"
LOOK_MONOCHROME = """\
   <crs:Look>
    <rdf:Description
     crs:Name="Adobe Monochrome"
     crs:Amount="1"
     crs:UUID="0CFE8F8AB5F63B2A73CE0B0077D20817"
     crs:SupportsAmount="false"
     crs:SupportsMonochrome="false"
     crs:SupportsOutputReferred="false">
    <crs:Group>
     <rdf:Alt>
      <rdf:li xml:lang="x-default">Profiles</rdf:li>
     </rdf:Alt>
    </crs:Group>
    <crs:Parameters>
     <rdf:Description
      crs:Version="18.5.1"
      crs:ProcessVersion="15.4"
      crs:ConvertToGrayscale="True"
      crs:CameraProfile="Adobe Standard"
      crs:LookTable="73ED6C18DDE909DD7EA2D771F5AC282D">
     <crs:ToneCurvePV2012>
      <rdf:Seq>
       <rdf:li>0, 0</rdf:li>
       <rdf:li>64, 56</rdf:li>
       <rdf:li>128, 128</rdf:li>
       <rdf:li>192, 197</rdf:li>
       <rdf:li>255, 255</rdf:li>
      </rdf:Seq>
     </crs:ToneCurvePV2012>
     </rdf:Description>
    </crs:Parameters>
    </rdf:Description>
   </crs:Look>"""

# The same for colour. Lightroom Classic quietly falls back to Adobe Color when
# the stub does not resolve, which hid the problem; Lightroom (the cloud app)
# reports "This profile is missing" instead. Adobe Color is not a camera profile
# of its own: it is Adobe Standard plus a look table, exactly as Adobe ships it
# in Settings/Adobe/Profiles/Adobe Raw/Adobe Color.xmp inside both apps —
# UUID, LookTable id and tone curve below are copied from that file.
COLOR_LOOK_NAME = "Adobe Color"
LOOK_COLOR = """\
   <crs:Look>
    <rdf:Description
     crs:Name="Adobe Color"
     crs:Amount="1"
     crs:UUID="B952C231111CD8E0ECCF14B86BAA7077"
     crs:SupportsAmount="false"
     crs:SupportsMonochrome="false"
     crs:SupportsOutputReferred="false">
    <crs:Group>
     <rdf:Alt>
      <rdf:li xml:lang="x-default">Profiles</rdf:li>
     </rdf:Alt>
    </crs:Group>
    <crs:Parameters>
     <rdf:Description
      crs:Version="18.5.1"
      crs:ProcessVersion="15.4"
      crs:ConvertToGrayscale="False"
      crs:CameraProfile="Adobe Standard"
      crs:LookTable="E1095149FDB39D7A057BAB208837E2E1">
     <crs:ToneCurvePV2012>
      <rdf:Seq>
       <rdf:li>0, 0</rdf:li>
       <rdf:li>22, 16</rdf:li>
       <rdf:li>40, 35</rdf:li>
       <rdf:li>127, 127</rdf:li>
       <rdf:li>224, 230</rdf:li>
       <rdf:li>240, 246</rdf:li>
       <rdf:li>255, 255</rdf:li>
      </rdf:Seq>
     </crs:ToneCurvePV2012>
     </rdf:Description>
    </crs:Parameters>
    </rdf:Description>
   </crs:Look>"""

RED, GREEN, DIM, OFF = "\033[31m", "\033[32m", "\033[2m", "\033[0m"


def find_presets(root: str = "presets") -> list[str]:
    """Every preset .xmp under root, sorted."""
    out = []
    for dirpath, _, names in os.walk(root):
        out += [os.path.join(dirpath, n) for n in names if n.endswith(".xmp")]
    return sorted(out)


def to_sidecar(text: str, raw_name: str, exposure: float | None,
               normalise: bool = True) -> str:
    """Rewrite a preset .xmp as a sidecar .xmp for a photo named raw_name.

    normalise=False keeps the preset's own exposure verbatim, for presets
    that are complete edits rather than looks layered on a normal frame.
    """
    # Everything from <crs:Look> on is kept verbatim: it holds the base profile
    # and its own nested Name/Group, which must survive. Vicuna_2026 has no
    # Look block (it uses a camera-matching profile), so it is edited whole.
    cut = text.find("<crs:Look>")
    head, tail = (text[:cut], text[cut:]) if cut != -1 else (text, "")

    # The last attribute in the list carries the closing ">" of the tag. The
    # lookahead keeps this from eating it — that attribute is HasSettings in 78
    # presets and AsShotTint in Vicuna_2026, none of which we drop, but a
    # silent corruption here would be invisible until Lightroom ignored a file.
    for attr in DROP_ATTRS:
        head = re.sub(rf'\n[ \t]*crs:{attr}="[^"]*"(?!>)', "", head)

    for tag in DROP_BLOCKS:
        head = re.sub(rf"\n[ \t]*<crs:{tag}>.*?</crs:{tag}>", "", head,
                      flags=re.DOTALL)

    add = [f'\n   crs:RawFileName="{raw_name}"']

    # Name the profile outright. A preset leaves crs:CameraProfile out on
    # purpose — check.py forbids it, since a camera-matching profile is what
    # makes a preset camera-specific — and carries the profile in <crs:Look>
    # instead. But that block is crs:Stubbed="true": a reference Lightroom
    # resolves when applying a preset, which is not what happens when it reads
    # a sidecar. Without this the photo falls back to the default profile, and
    # a monochrome preset renders in colour with its Gray Mixer inert.
    # "Adobe Color" / "Adobe Monochrome" are generic, so this stays
    # camera-agnostic; a preset that names its own profile keeps it.
    mono = 'crs:ConvertToGrayscale="True"' in head
    if not re.search(r'crs:CameraProfile="', head):
        if mono:
            # Swap the stub for the resolved Adobe Monochrome Look, and name
            # the base profile it layers over.
            tail = re.sub(r"[ \t]*<crs:Look>.*?</crs:Look>", LOOK_MONOCHROME,
                          tail, flags=re.DOTALL)
            add.append(f'\n   crs:CameraProfile="{MONO_BASE_PROFILE}"')
            add.append(f'\n   crs:CameraProfileDigest="{MONO_PROFILE_DIGEST}"')
        else:
            look_name = re.search(r'<crs:Look>.*?crs:Name="([^"]*)"', text,
                                  re.DOTALL)
            if look_name and look_name.group(1) == COLOR_LOOK_NAME:
                # Same move as monochrome: the resolved Look over its real base.
                tail = re.sub(r"[ \t]*<crs:Look>.*?</crs:Look>", LOOK_COLOR,
                              tail, flags=re.DOTALL)
                add.append(f'\n   crs:CameraProfile="{MONO_BASE_PROFILE}"')
                add.append(f'\n   crs:CameraProfileDigest="{MONO_PROFILE_DIGEST}"')
            elif look_name:
                add.append(f'\n   crs:CameraProfile="{look_name.group(1)}"')
    # The constant normalises *this frame* — it is what Auto Tone was giving
    # it, and a sidecar never runs Auto Tone. A preset's own Exposure2012 is a
    # *look* offset, written against an already-normal frame, so the two add
    # rather than compete. Treating the preset's value as a replacement left
    # Snow / Winter — Moody rendering 1.15 stops under the rest of the set.
    #
    # Personal/ is the exception, and normalise is False for it: those two are
    # complete hand edits rather than looks meant to sit on a normalised frame,
    # and their own curves already carry about a stop of lift. Adding the
    # constant on top blows them out.
    if exposure is not None:
        own = re.search(r'crs:Exposure2012="([^"]*)"', head)
        own_val = float(own.group(1)) if own else 0.0
        if own:
            head = re.sub(r'\n[ \t]*crs:Exposure2012="[^"]*"(?!>)', "", head)
        add.append('\n   crs:Exposure2012="%+.2f"'
                   % (own_val + exposure if normalise else own_val))
    anchor = f'xmlns:crs="{CRS}"'
    if anchor not in head:
        raise ValueError("no crs namespace declaration")
    head = head.replace(anchor, anchor + "".join(add), 1)

    out = head + tail

    # Parse what we produced rather than trusting the regexes.
    root = ET.fromstring(out)
    desc = root.find("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}RDF/"
                     "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}Description")
    if desc is None:
        raise ValueError("no top-level rdf:Description survived")
    for tag in DROP_BLOCKS:
        if desc.find(f"{{{CRS}}}{tag}") is not None:
            raise ValueError(f"top-level crs:{tag} survived")
    if "<crs:Look>" in text and desc.find(f"{{{CRS}}}Look") is None:
        raise ValueError("crs:Look block was lost")
    if desc.get(f"{{{CRS}}}RawFileName") != raw_name:
        raise ValueError("RawFileName not set")
    # The whole point of the monochrome path: without a resolved look table the
    # photo renders in colour, and nothing else in the file would reveal it.
    if mono and "crs:LookTable" not in out:
        raise ValueError("monochrome preset has no resolved look table")
    if f'crs:CameraProfile="{COLOR_LOOK_NAME}"' in out:
        raise ValueError("names Adobe Color as a camera profile — it is a look")
    return out


def main() -> int:
    """Build the render set described in the module docstring."""
    ap = argparse.ArgumentParser(
        description="One RAW copy + XMP sidecar per preset, for batch export.")
    ap.add_argument("raw", help="the source RAW file")
    ap.add_argument("outdir", help="where to build the set (keep it off the repo)")
    ap.add_argument("--exposure", default="1.70",
                    help='baked crs:Exposure2012, or "none" to omit '
                         "(default: 1.70: the sample frame was shot at -0.7 EV, "
                         "and +1.00 left renders ~0.7 EV under the flat export)")
    ap.add_argument("--only", default="",
                    help="only presets whose path contains this substring")
    ap.add_argument("--skip", default=None,
                    help="skip presets whose path contains this substring "
                         "(e.g. --skip Landscape, to render those on a frame "
                         "that actually has a landscape in it)")
    ap.add_argument("--link", action="store_true",
                    help="hard-link instead of copying (same filesystem only)")
    args = ap.parse_args()

    # Resolve the user's paths against the directory they ran from, before the
    # chdir below moves us to the repo root.
    args.raw = os.path.abspath(args.raw)
    args.outdir = os.path.abspath(args.outdir)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

    if not os.path.isfile(args.raw):
        sys.exit(f"no such RAW: {args.raw}")
    exposure = None if args.exposure.lower() == "none" else float(args.exposure)

    presets = [p for p in find_presets()
               if args.only in p and (args.skip is None or args.skip not in p)]
    if not presets:
        sys.exit(f"no presets matched --only {args.only!r} "
                 f"/ --skip {args.skip!r}")

    ext = os.path.splitext(args.raw)[1]
    size = os.path.getsize(args.raw)
    if not args.link:
        # The output directory may not exist yet; ask its nearest existing
        # ancestor about free space.
        probe = args.outdir
        while not os.path.isdir(probe) and os.path.dirname(probe) != probe:
            probe = os.path.dirname(probe)
        free = shutil.disk_usage(probe).free
        need = size * len(presets)
        print(f"{DIM}{len(presets)} presets x {size / 1e6:.1f} MB = "
              f"{need / 1e9:.1f} GB ({free / 1e9:.1f} GB free){OFF}")
        if need > free:
            sys.exit("not enough free space — use --link, or a different disk")

    os.makedirs(args.outdir, exist_ok=True)
    made = 0
    for path in presets:
        base = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        try:
            sidecar = to_sidecar(text, base + ext, exposure,
                                 normalise=not path.startswith(
                                     os.path.join("presets", PERSONAL)))
        except (ValueError, ET.ParseError) as e:
            print(f"  {RED}FAIL{OFF}  {base} — {e}")
            continue

        dest = os.path.join(args.outdir, base + ext)
        if not os.path.exists(dest):
            if args.link:
                os.link(args.raw, dest)
            else:
                shutil.copyfile(args.raw, dest)
        with open(os.path.join(args.outdir, base + ".xmp"), "w",
                  encoding="utf-8") as fh:
            fh.write(sidecar)
        made += 1

    print(f"{GREEN}OK{OFF}  {made}/{len(presets)} written to {args.outdir}")
    if exposure is not None:
        print(f"{DIM}Exposure baked at {exposure:+.2f} — "
              f"pass --exposure none to omit{OFF}")
    return 0 if made == len(presets) else 1


if __name__ == "__main__":
    sys.exit(main())
