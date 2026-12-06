# How the looks are made

Each look is a set of Lightroom sliders that we tune by hand. We do not copy
LUTs (look-up tables) or camera profiles. We measure each look on a RAW photo
and compare the result with published film data. This page gives the method,
the measurements and the limits.

## 1. Two kinds of looks

| Kind | Rule | Families |
|---|---|---|
| Film & camera simulation | The look models a named film stock or a camera maker's own look, for example Kodak Portra 400 or Fujifilm Classic Chrome. | Fuji, Kodak, Ilford, Leica |
| Preset | The look is our own style. It does not model a film or a camera. | Landscape, Modern Trends, Personal |

A rubric with 5 criteria and 100 points sorts each look. A look with 70
points or more is a simulation. In v1.4 this rubric moved Classic Chrome
Street and Classic Chrome Soft to Modern Trends, because Fuji does not make
those looks.

## 2. A base that works on any camera

Every preset starts from the same neutral base. Thus a look gives the same
result on RAW files from all cameras.

| Setting | Value | Reason |
|---|---|---|
| Profile | Adobe Color, or Adobe Monochrome for black and white | Adobe makes these profiles for every camera. A camera-matching profile works on one brand only. |
| White balance | As Shot | The photo keeps its own light. The look adds its tint with Color Grading. |
| Sharpening, noise reduction, lens corrections | Not set | These settings depend on the sensor and the lens. |
| All other look settings | Written out, also when the value is 0 | A look never keeps a value from the photo or from a look that you applied before it. |
| Auto Tone | Off for simulations | A film has a fixed tone response, and Auto Tone replaces it. |

The validator `scripts/check.py` checks these rules on each preset before
each release.

## 3. How film colour becomes sliders

A film changes 3 properties of a photo: tone, colour and texture. Each
property has its own Lightroom tools.

| Film property | What it is | Lightroom tool |
|---|---|---|
| Tone curve | The density response of the film: a soft toe in the shadows, a mid-tone slope (contrast), a shoulder in the highlights | Tone Curve points, Contrast, Blacks, Whites |
| Hue response | The direction in which each colour moves, for example a warm or a cyan sky | HSL Hue, Calibration primary hues |
| Saturation response | How strong each colour is | HSL Saturation, Calibration primary saturation, Vibrance |
| Tone colour | The tint of the shadows, the mid-tones and the highlights, for example warm highlights in Portra | Color Grading (shadows, midtones, highlights) |
| Grain | The silver or dye clouds. Faster film has larger grain. | Grain amount and size, set from the film speed |
| Black-and-white mix | The spectral response of the film, and the colour filter in front of the lens | B&W Mix per colour. An orange filter makes a blue sky dark. |

**HSL sign in Lightroom:** a negative Hue value moves a colour toward its
neighbour on the red side. For example, Green −20 moves greens toward yellow
and olive. A positive value moves the colour toward the blue side.

## 4. How we measure a look

We render each look in Lightroom on the same reference RAW: a lake photo
with a blue sky, snow, foliage, wood and a red-and-white boat. We set the
exposure so that the neutral render has a normal brightness. Then a script
compares each render with the neutral render.

| Measurement | How | What it shows |
|---|---|---|
| Colour per hue | Convert both images to CIELAB. Split the pixels into 6 hue sectors. Calculate the chroma ratio and the median hue shift for each sector. | More or less colour, and the direction of the colour shift |
| Neutral tint | The mean a\* and b\* of near-grey pixels (C\* < 6) in the shadows, mid-tones and highlights | A warm, cool, green or magenta tint |
| Tone | L\* at fixed percentiles (2, 10, 25, 50, 75, 90, 98) | Black level, contrast and highlight roll-off |
| Total difference | Median ΔE2000 (CIEDE2000), also with matched brightness | The size of the change, as the eye sees it |

## 5. How we check a simulation against film data

We apply published film references to the same neutral render, and we
measure them with the same script.

| Reference | Source | Use |
|---|---|---|
| spektrafilm | A physical model of film made from the maker's data sheets | Colour response of 9 stocks, for example Portra, Ektar and Velvia |
| Film-Luts collection | Film emulation tables, most of them by Pat David, and tables for the Fujifilm camera simulations | Colour response of more stocks and of the Fujifilm camera simulations |
| M-Film for Canon | A film simulation project that uses the two sources above | A second view of the same data |

**Flag rule:** we change a look only when all references for that film agree,
and our look is outside all of them by one of these limits:

- more than 0.2 in chroma ratio,
- more than 10° in hue,
- more than 2 in b\* (warmth).

A single reference never changes a look. These references have a ShareAlike
licence, so we use them only to measure. We do not ship them or a copy of
them.

## 6. How we design an original preset

The presets use colour theory, not film data. For example, the earthy looks
(Mocha, Espresso, Olive & Clay) use these rules:

| Principle | Slider result |
|---|---|
| Brown is a dark orange with low chroma. | Make yellows and greens darker. Move them toward orange. |
| Earthy palettes are near on the colour wheel, with a muted contrast colour. | Lower the saturation of blues and aquas. Keep the oranges. |
| Skin is on the orange line (hue 40–60°). | Keep Orange saturation at 0 or more. |
| The 2025 and 2026 trend colours are a warm brown and a soft off-white. | Give the shadows a chocolate tint and the highlights a cream tint. |

## 7. How we keep the looks different

Two looks that look the same are not useful. We calculate the median ΔE2000
between each pair of renders. If the ΔE is below 2, most people cannot see
the difference side by side. For each such pair we merge the two looks, make
them different, or keep both with a reason. In v1.4 the number of pairs below
ΔE 2 went from 20 to 10.

## 8. Review loop

Each change goes through the same loop:

1. Write the change and its reason.
2. Render the changed looks in Lightroom.
3. Measure the renders against the targets.
4. Score the result with a rubric of 100 points.
5. Repeat until the score is 95 or more.

## 9. Limits

- The reference photo has no skin. Test a look on a portrait before you
  depend on it for people.
- A slider preset cannot copy a film exactly. A real film changes colour with
  exposure, and Lightroom sliders cannot model all of that.
- The film references are models too. They can disagree with each other,
  and the flag rule exists because of that.
- The renders use 1 photo. A look can act differently on a photo with other
  colours or other light.
