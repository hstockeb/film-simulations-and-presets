#!/usr/bin/env python3
"""Validate every preset under presets/.

    python3 scripts/check.py            # errors fail, warnings are reported
    python3 scripts/check.py --strict   # warnings fail too

Checks, per file (presets/Personal/ is exempt where marked *):
  - well-formed XML, parseable as an XMP preset
  - ProcessVersion 15.4
  - a preset Group matching its top-level folder
  - lives at presets/<group folder>/<Color|Monochrome>/ (Personal/ is flat),
    with the subfolder agreeing with ConvertToGrayscale *
  - a Name "<code> - <ShortName>" with the code from presets/numbers.json
    (family letter + 2 digits, never reused), and a ShortName *
  - a UUID of 32 upper-case hex digits, unique across the set (never changed
    once shipped: Lightroom matches presets by it on re-import)
  - WhiteBalance "As Shot" with no WB offset (Vicuna_2026, Pehoe_2025 exempt: Custom WB)
  - Auto Tone written explicitly *; simulations and "(no auto)" presets set it
    to False, and the "(no auto)" tag agrees between file name and ShortName
  - SupportsColor / SupportsMonochrome agree with ConvertToGrayscale *
  - base profile: the <crs:Look> block names Adobe Color (colour) or Adobe
    Monochrome (mono) and carries Adobe's UUID for it *
  - camera-agnostic: no camera-matching profile, no as-shot values, no
    sensor-specific Detail settings, no lens corrections, no HDR mode *
  - explicit values: every look setting is written, so applying a preset never
    keeps a value left over from the photo or from a previous preset *
  - Copyright and ContactInfo set, and the same on every preset *

Personal/ holds two presets hand-built from single trips on the A7R III; they
are documented as such and are exempt from the rules marked above.

Everything is checked against a parsed tree rather than by grepping raw text:
each preset embeds a nested <crs:Look> block that repeats several of these
element and attribute names, and text matching cannot tell the two apart.

Exit status: 0 all valid, 1 a preset failed, 2 the check could not run.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "crs": "http://ns.adobe.com/camera-raw-settings/1.0/",
}
CRS = "{{{}}}".format(NS["crs"])

# Folder -> the Group baked into each preset. The folder is only for browsing;
# the Group is what files the preset inside Lightroom.
# Group and number per family live in presets/numbers.json (Lightroom shows
# "@hstockeb - <n> - <family>" groups and "<code> - <ShortName>" names).
NUMBERS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "..", "presets", "numbers.json"), encoding="utf-8"))
GROUPS = {folder: fam["group"] for folder, fam in NUMBERS["families"].items()}

# The film & camera simulations. Film has a fixed tonal response, so these carry
# their own Basic values and must switch Auto Tone off — Auto would replace them.
SIMULATIONS = {"Fuji", "Ilford", "Kodak", "Leica"}

# The two subfolders every group folder is split into, outside Personal/.
TONE_DIRS = {"Color": False, "Monochrome": True}  # -> ConvertToGrayscale

PERSONAL = "Personal"
CUSTOM_WB_OK = {"Vicuna_2026.xmp", "Pehoe_2025.xmp"}  # Custom WB by design

# Adobe's own profile UUIDs, from Settings/Adobe/Profiles/Adobe Raw/*.xmp inside
# Lightroom. A stubbed <crs:Look> is resolved by this UUID, so a wrong one can
# leave the preset pointing at a profile Lightroom cannot find.
ADOBE_PROFILES = {
    "Adobe Color": "B952C231111CD8E0ECCF14B86BAA7077",
    "Adobe Monochrome": "0CFE8F8AB5F63B2A73CE0B0077D20817",
}

# Fields that tie a preset to one body or lens.
CAMERA_FIELDS = ("CameraProfile", "CameraProfileDigest", "AsShotTemperature", "AsShotTint")
SENSOR_FIELDS = (
    "Sharpness", "SharpenRadius", "SharpenDetail", "SharpenEdgeMasking",
    "LuminanceSmoothing", "LuminanceNoiseReductionDetail", "LuminanceNoiseReductionContrast",
    "ColorNoiseReduction", "ColorNoiseReductionDetail", "ColorNoiseReductionSmoothness",
)
LENS_FIELDS = (
    "LensProfileEnable", "LensProfileSetup", "LensProfileName", "AutoLateralCA",
    "DefringePurpleAmount", "DefringePurpleHueLo", "DefringePurpleHueHi",
    "DefringeGreenAmount", "DefringeGreenHueLo", "DefringeGreenHueHi",
    "OverrideLookVignette", "VignetteAmount", "LensManualDistortionAmount",
)

# Explicit values. Lightroom applies only what a preset writes and keeps every
# other setting as it was, so an omitted field silently carries over from the
# photo or from the last preset tried. Every look setting must be written.
# Exposure is the one deliberate omission: it belongs to the photo, like WB.
COLOURS = ("Red", "Orange", "Yellow", "Green", "Aqua", "Blue", "Purple", "Magenta")
EXPLICIT = {
    "basic": ("AutoTone", "WhiteBalance", "Contrast2012", "Highlights2012",
              "Shadows2012", "Whites2012", "Blacks2012", "Texture", "Clarity2012",
              "Dehaze", "Vibrance", "Saturation", "ConvertToGrayscale",
              "HDREditMode", "CurveRefineSaturation"),
    "tone curve": ("ToneCurveName2012", "ParametricShadows", "ParametricDarks",
                   "ParametricLights", "ParametricHighlights", "ParametricShadowSplit",
                   "ParametricMidtoneSplit", "ParametricHighlightSplit"),
    "colour grading": ("SplitToningShadowHue", "SplitToningShadowSaturation",
                       "SplitToningHighlightHue", "SplitToningHighlightSaturation",
                       "SplitToningBalance", "ColorGradeMidtoneHue", "ColorGradeMidtoneSat",
                       "ColorGradeShadowLum", "ColorGradeMidtoneLum",
                       "ColorGradeHighlightLum", "ColorGradeBlending", "ColorGradeGlobalHue",
                       "ColorGradeGlobalSat", "ColorGradeGlobalLum"),
    "calibration": ("ShadowTint", "RedHue", "RedSaturation", "GreenHue",
                    "GreenSaturation", "BlueHue", "BlueSaturation"),
    "grain": ("GrainAmount", "GrainSize", "GrainFrequency"),
    "vignette": ("PostCropVignetteAmount", "PostCropVignetteMidpoint",
                 "PostCropVignetteFeather", "PostCropVignetteRoundness",
                 "PostCropVignetteStyle", "PostCropVignetteHighlightContrast"),
}
EXPLICIT_COLOUR = {"HSL": tuple(f"{k}Adjustment{c}" for k in
                                ("Hue", "Saturation", "Luminance") for c in COLOURS)}
EXPLICIT_MONO = {"B&W mix": tuple(f"GrayMixer{c}" for c in COLOURS)}
CURVES = ("ToneCurvePV2012", "ToneCurvePV2012Red", "ToneCurvePV2012Green",
          "ToneCurvePV2012Blue")
PHOTO_FIELDS = ("Exposure2012",)  # should be left to the photo


RED, YELLOW, GREEN, OFF = "\033[31m", "\033[33m", "\033[32m", "\033[0m"


class Report:
    """Collects failures and warnings, printing each as it is found."""

    def __init__(self) -> None:
        self.failures: list[tuple[str, str]] = []
        self.warnings: list[tuple[str, str]] = []

    def fail(self, name: str, msg: str) -> None:
        self.failures.append((name, msg))
        print(f"  {RED}FAIL{OFF}  {name} — {msg}")

    def warn(self, name: str, msg: str) -> None:
        self.warnings.append((name, msg))
        print(f"  {YELLOW}WARN{OFF}  {name} — {msg}")


def alt_text(node: ET.Element, tag: str) -> str | None:
    """Text of a crs:<tag>/rdf:Alt/rdf:li that is a *direct* child of node."""
    li = node.find(f"crs:{tag}/rdf:Alt/rdf:li", NS)
    return li.text if li is not None else None


def find_presets(root: str = "presets") -> list[str]:
    out: list[str] = []
    for dirpath, _, names in os.walk(root):
        out += [os.path.join(dirpath, n) for n in names if n.endswith(".xmp")]
    return sorted(out)


def has_no_auto_tag(text: str) -> bool:
    low = text.lower()
    return "no auto" in low or "no_auto" in low


def check_uuid(r: Report, base: str, uuid: str) -> bool:
    """Format of one UUID. True if it is worth tracking."""
    if not re.fullmatch(r"[0-9A-Fa-f]{32}", uuid):
        r.fail(base, f"UUID {uuid!r} is not 32 hex digits (got {len(uuid)})")
        return False
    if uuid != uuid.upper():
        r.fail(base, f"UUID {uuid!r} is not upper-case, as Lightroom writes it")
    # No randomness test: a shipped UUID is how Lightroom recognises a preset on
    # re-import, so it must never change. New presets: uuid.uuid4().hex.upper().
    return True


def check_look(r: Report, base: str, desc: ET.Element, mono: bool) -> None:
    """The nested <crs:Look> pins the base profile: Adobe Color or Monochrome."""
    looks = desc.findall("crs:Look/rdf:Description", NS)
    if len(looks) != 1:
        r.fail(base, f"expected one <crs:Look> profile block, found {len(looks)}")
        return
    look = looks[0]
    want = "Adobe Monochrome" if mono else "Adobe Color"
    name = look.get(CRS + "Name")
    if name != want:
        r.fail(base, f"profile is {name!r} but ConvertToGrayscale={mono} implies {want!r}")
        return
    uuid = look.get(CRS + "UUID")
    if uuid != ADOBE_PROFILES[want]:
        r.fail(base, f"profile {want!r} carries UUID {uuid}, Adobe's is "
               f"{ADOBE_PROFILES[want]} — may not resolve")


def check_explicit(r: Report, base: str, desc: ET.Element, attr: dict[str, str],
                   mono: bool) -> None:
    """Every look setting is written, so nothing carries over."""
    groups = dict(EXPLICIT)
    groups.update(EXPLICIT_MONO if mono else EXPLICIT_COLOUR)
    for label, fields in groups.items():
        missing = [f for f in fields if f not in attr]
        if missing:
            r.fail(base, f"omits {label} field(s) {', '.join(missing)} — "
                         "they would carry over from the photo")
    missing = [c for c in CURVES if desc.find(f"crs:{c}/rdf:Seq", NS) is None]
    if missing:
        r.fail(base, f"omits tone curve(s) {', '.join(missing)} — "
                     "write 0,0 / 255,255 for an identity")
    for f in PHOTO_FIELDS:
        if f in attr:
            r.warn(base, f"writes {f}={attr[f]} — resets the photo's own value; presets "
                         "normally leave it out")


def check_one(r: Report, path: str, seen: dict[str, dict[str, list[str]]],
              meta: dict[str, dict[str, list[str]]]) -> None:
    base = os.path.basename(path)
    stem = os.path.splitext(base)[0]
    rel = os.path.relpath(path, "presets")
    parts = rel.split(os.sep)
    top_folder = parts[0]
    is_personal = top_folder == PERSONAL

    if top_folder not in GROUPS:
        r.fail(base, f"in unknown top-level folder {top_folder!r} — "
                     f"expected one of {', '.join(sorted(GROUPS))}")
    if not is_personal and len(parts) != 3:
        r.fail(base, f"should live at presets/{top_folder}/<Color|Monochrome>/, not {rel!r}")

    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        r.fail(base, f"not well-formed XML: {e}")
        return

    # The *direct* child of rdf:RDF — not the nested one inside crs:Look.
    desc = root.find("rdf:RDF/rdf:Description", NS)
    if desc is None:
        r.fail(base, "no top-level <rdf:Description>")
        return
    attr = {k[len(CRS):]: v for k, v in desc.attrib.items() if k.startswith(CRS)}

    if attr.get("ProcessVersion") != "15.4":
        r.fail(base, f"ProcessVersion is {attr.get('ProcessVersion')!r}, expected 15.4")

    group = alt_text(desc, "Group")
    expected = GROUPS.get(top_folder)
    if not group:
        r.fail(base, "no preset <crs:Group>")
    elif expected and group != expected:
        r.fail(base, f"Group {group!r} does not match folder {top_folder!r} "
                     f"(expected {expected!r})")

    name = alt_text(desc, "Name")
    if not name:
        r.fail(base, "no <crs:Name>")
    else:
        seen["Name"].setdefault(name, []).append(base)
        code = NUMBERS["presets"].get(stem)
        fam_code = NUMBERS["families"].get(top_folder, {}).get("code", "")
        if code is None:
            r.fail(base, "no number in presets/numbers.json (add the next free one)")
        elif not re.fullmatch(rf"{fam_code}\d{{2}}", code):
            r.fail(base, f"number {code!r} does not belong to family {top_folder!r}")
        else:
            short_now = alt_text(desc, "ShortName") or stem
            if name != f"{code} - {short_now}":
                r.fail(base, f"Name {name!r} should be {code + ' - ' + short_now!r}")

    short = alt_text(desc, "ShortName")
    if not short and not is_personal:
        r.fail(base, "no <crs:ShortName> (shown in Lightroom CC / mobile)")
    elif short:
        seen["ShortName"].setdefault(short, []).append(base)

    uuid = attr.get("UUID", "")
    if check_uuid(r, base, uuid):
        seen["UUID"].setdefault(uuid.upper(), []).append(base)

    wb = attr.get("WhiteBalance")
    if base not in CUSTOM_WB_OK and wb != "As Shot":
        r.fail(base, f'WhiteBalance is {wb!r}, expected "As Shot"')

    # An "As Shot" preset must not carry a white balance offset at all.
    # Temperature/Tint are absolute Kelvin and would overwrite the frame's
    # own WB; IncrementalTemperature/IncrementalTint are the *non-raw* path
    # and are silently ignored on a RAW file, so a shift written that way
    # looks correct in the file and does nothing where it matters.
    if wb == "As Shot":
        offsets = [f for f in ("Temperature", "Tint",
                               "IncrementalTemperature", "IncrementalTint")
                   if f in attr]
        if offsets:
            r.fail(base, f'WhiteBalance is "As Shot" but carries {", ".join(offsets)} — '
                         "use colour grading / calibration for a colour shift, not WB")

    # A "no auto" preset must set AutoTone="False" outright. Omitting the
    # attribute does not clear Auto Tone — it leaves whatever state the
    # photo already had, which is exactly what these looks must avoid.
    tagged_no_auto = has_no_auto_tag(base)
    auto = attr.get("AutoTone")
    shown = "absent" if auto is None else repr(auto)
    if tagged_no_auto and auto != "False":
        r.fail(base, f'named "no auto" but AutoTone is {shown}, expected "False"')
    if top_folder in SIMULATIONS and auto != "False":
        r.fail(base, f'is a simulation but AutoTone is {shown}, expected "False"')
    if top_folder in SIMULATIONS and tagged_no_auto:
        r.fail(base, 'simulations are all Auto Tone off — drop "no auto" from the name')

    if is_personal:
        return

    if short and has_no_auto_tag(short) != tagged_no_auto:
        r.fail(base, f'file name and ShortName {short!r} disagree on the "(no auto)" tag')

    for field in ("Copyright", "ContactInfo"):
        value = attr.get(field, "")
        if not value:
            r.fail(base, f"{field} is empty — every preset carries the credit")
        else:
            meta[field].setdefault(value, []).append(base)

    gray = attr.get("ConvertToGrayscale")
    mono = gray == "True"

    # The Color/ vs Monochrome/ split is the whole point of the subfolder: a
    # mono preset filed under Color/ is invisible when you browse for one, so
    # treat a mismatch as an error, not a detail.
    tone_dir = parts[1] if len(parts) == 3 else None
    if tone_dir is not None:
        if tone_dir not in TONE_DIRS:
            r.fail(base, f"subfolder {tone_dir!r} is not Color/ or Monochrome/")
        elif TONE_DIRS[tone_dir] != mono:
            r.fail(base, f"is in {tone_dir}/ but ConvertToGrayscale={gray}")

    want = {"SupportsColor": "False" if mono else "True",
            "SupportsMonochrome": "True" if mono else "False"}
    for k, v in want.items():
        if attr.get(k) != v:
            r.fail(base, f"{k} is {attr.get(k)!r} but ConvertToGrayscale={gray} implies {v!r}")

    check_look(r, base, desc, mono)

    for label, fields in (("camera-specific", CAMERA_FIELDS),
                          ("sensor-specific", SENSOR_FIELDS),
                          ("lens-specific", LENS_FIELDS)):
        present = [f for f in fields if f in attr]
        if present:
            r.fail(base, f"not camera-agnostic: {label} field(s) {', '.join(present)}")

    if attr.get("CameraModelRestriction"):
        r.fail(base, f"CameraModelRestriction is {attr['CameraModelRestriction']!r}, "
                     "expected empty")

    if attr.get("HDREditMode", "0") != "0":
        r.fail(base, f"HDREditMode is {attr['HDREditMode']!r} — applying this flips "
                     "the photo into HDR mode")

    check_explicit(r, base, desc, attr, mono)


def check_set(r: Report, seen: dict[str, dict[str, list[str]]],
              meta: dict[str, dict[str, list[str]]]) -> None:
    """Rules that span presets: uniqueness, one credit."""
    for label, table in seen.items():
        for value, files in sorted(table.items()):
            if len(files) > 1:
                r.fail("(set)", f"duplicate {label} {value!r} in: {', '.join(files)}")

    for field, values in meta.items():
        if len(values) > 1:
            counts = "; ".join(f"{v!r} in {len(f)}" for v, f in values.items())
            r.fail("(set)", f"{field} differs between presets: {counts}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate every Lightroom preset under presets/.",
        epilog="Exit status: 0 all valid, 1 a preset failed, 2 could not run.")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as failures")
    args = parser.parse_args(argv)

    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    presets = find_presets()
    if not presets:
        print("no presets found under presets/", file=sys.stderr)
        return 2

    r = Report()
    seen: dict[str, dict[str, list[str]]] = {"UUID": {}, "Name": {}, "ShortName": {}}
    meta: dict[str, dict[str, list[str]]] = {"Copyright": {}, "ContactInfo": {}}
    for path in presets:
        check_one(r, path, seen, meta)
    check_set(r, seen, meta)

    if r.failures or (args.strict and r.warnings):
        print(f"{RED}validation failed — {len(r.failures)} problem(s), "
              f"{len(r.warnings)} warning(s){OFF}")
        return 1
    note = f", {len(r.warnings)} warning(s)" if r.warnings else ""
    print(f"{GREEN}OK{OFF}  {len(presets)} presets valid{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
