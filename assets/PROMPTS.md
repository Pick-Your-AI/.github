# Image generation record

Generated 2026-10-16 with Codex built-in `image_gen.imagegen`. The tool does not expose a model identifier; model: not reported (do not infer an API model). All illustrations are conceptual, not product evidence. Text and the canonical logo are composed separately.

Hero B was selected over A: clearer silhouettes, calmer negative space, exactly one amber indicator. Light hero is an edit of B. Android variant 2 replaces a gold-contact draft. All other outputs use variant 1. Inspected all outputs for text, trademarks, palette, composition and artifacts; final dimensions and alpha checked after optimization.

### Output mapping and reproduction

| Output | Exact prompt below | Selection |
| --- | --- | --- |
| `hero-dark.png` | heroB | B (A rejected: extra gold accents) |
| `hero-light.png` | heroLight | 1, edit target is heroB |
| `tiers/t0.png`–`tiers/t6.png` | t0–t6 respectively | 1 each |
| `repo-cards/pickyour.ai.png` | cardApplication | 1 |
| `repo-cards/pick-your-ai-research.png` | cardResearch | 1 |
| `repo-cards/pick-your-ai-leaderboard.png` | cardLeaderboard | 1 |
| `repo-cards/github.png` | cardGithub | 1 |
| `repo-cards/pick-your-ai-android.png` | cardAndroid | 2 (1 rejected: gold contacts) |
| `repo-cards/pick-your-ai-apple.png` | cardApple | 1 |

`repo-cards/pickyour.ai.png` is the application card for `pick-your-ai-website`; its filename keeps the `pickyour.ai` domain, not the retired name. The seven icon calls used `transparent_background: true`; other calls used `false`. heroLight used heroB as its referenced image. Generation is nondeterministic and the built-in tool exposes neither a model identifier nor a seed. Do not claim bit-for-bit regeneration from the prompts.

`build_assets.py` records each selected source filename. To reproduce postprocessing from the original generations, run `python assets/build_assets.py SOURCE_DIRECTORY PNGQUANT_PATH` (Python, Pillow 12.2.0 and Segoe UI fonts). For newly generated replacements, update the source IDs first. Originals remain in the generation store; they are not duplicated into this lightweight repository.

Postprocessing (October; the files were recoloured on 2026-12-16, see [Recolour to the brand kit](#recolour-to-the-brand-kit-2026-12-16-54)): Lanczos resize to 1600×500 heroes, 128×128 transparent icons, 1280×640 cards. Cards receive real Segoe UI text through Pillow. PNGs use pngquant 2.17.0 with `--quality=65-85 --speed=1 --strip`; icons retain RGBA with Pillow optimization. The portable Windows binary was obtained from [pngquant's official site](https://pngquant.org/) because no pngquant, oxipng or cwebp was preinstalled. No optimizer binary is committed.

`banner-dark.svg` and `banner-light.svg` are hand-composed wrappers, not additional image generations: each embeds a WebP encoding (Pillow quality 90, method 6) of the matching optimized hero, then (since 2026-12-16) place the kit's horizontal lockup unchanged and the tagline as DM Sans outlines; see [Recolour to the brand kit](#recolour-to-the-brand-kit-2026-12-16-54). `review/*.webp` are browser screenshots, not generated illustrations.

## Logo files

The mark is never generated, redrawn or recoloured. These files are copied unchanged from [pick-your-ai-brand-kit v1.0.0](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/v1.0.0/logo) ([decision 0002](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/v1.0.0/decisions/0002-logo-and-name.md)); the SHA-256 of each must equal its entry in that release's `logo/checksums.txt`.

| File | Kit source | SHA-256 | Use |
| --- | --- | --- | --- |
| `favicon.svg` | `logo/favicon.svg` | `1882096c9e4af13a8baf0f989d1b03abb5ed946efd306433b65bf865f2edf27b` | Browser favicon |
| `mark.svg` | `logo/mark.svg` | `d2f66f063ad7d25230c38e3b6b978518d3a681dea3d3f97415675794c3041ac5` | Kept for reuse; the banners now inline the kit's horizontal lockup instead |

Until 2026-12-16, `build_assets.py` inlined the body of `mark.svg` into `banner-dark.svg` and `banner-light.svg` at `translate(64 104) scale(2.25)`. `recolour_assets.py` now inlines the kit's `logo/lockup-horizontal-on-dark.svg` and `logo/lockup-horizontal-on-light.svg` (v1.0.1 checksums `61ec7cf5…` and `c179832c…`) unchanged at `translate(64 150) scale(2.25)`, a 72 px mark, well above the lockup's 24 px minimum, and the cards place `logo/png/lockup-horizontal-on-dark-64.png` (`72c03615…`) unchanged. It never draws the tile, "P" or dot itself. The previous banners carried a hand-copied equivalent of that geometry, which this change replaces with the kit file. Neither logo file is an image generation, so no prompt, seed or model applies.

`avatar-500.png` is not a logo file: since 2026-12-16 it is the kit's `logo/png/mark-1024.png` on a full-bleed brand-teal `#0f766e` square, resized to 500 × 500, with no added or altered geometry. A maintainer uploads it as the organization avatar. `divider.svg` is hand-built (a teal rule with one amber node) and the kit now carries the same file as [`graphics/divider.svg`](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/v1.0.0/graphics/divider.svg).

## Recolour to the brand kit (2026-12-16, [#54](https://github.com/Pick-Your-AI/.github/issues/54))

The heroes, banners, repository cards, tier icons and avatar were brought onto [pick-your-ai-brand-kit v1.0.1](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/tree/v1.0.1) by [`recolour_assets.py`](recolour_assets.py). **No image model was used and no new illustration was generated**: the October generations above are the only generations, and the prompts below still describe them. The script works on the published files from commit [`bc3246b`](https://github.com/Pick-Your-AI/.github/tree/bc3246be2e97c76e2355ce691f1e6e79b5eacb27/assets), so the run is reproducible:

```text
git archive bc3246be2e97c76e2355ce691f1e6e79b5eacb27 assets | tar -x -C SOURCE
python assets/recolour_assets.py SOURCE/assets KIT
```

`KIT` is a checkout of the brand kit at `v1.0.1`; the script checks the kit's `logo/checksums.txt` and the `tokens.css` version header before it writes anything. It needs Pillow 12 or later (with FreeType WOFF2 support), NumPy and fontTools. It ran with Pillow 13.0.0, NumPy 2.5.3 and fontTools 4.x on Linux. It does not use pngquant: PNGs are saved with a 256-colour palette that always contains the token colours, so token pixels stay exact.

| Output | What changed |
| --- | --- |
| `hero-dark.png`, `hero-light.png` | Every pixel placed on the teal scale (`#115e59`, `#0f766e`, `#14b8a6`, `#5eead4`, `#f0fdfa`) by OKLab lightness. Surfaces snap to their nearest stop, so faces are flat token colours; only the narrow step between two neighbouring stops is a blend of those two tokens, which keeps edges anti-aliased. The dark background stays a smooth `#080e16` → `#042f2e` gradient and the light background and its soft shadows stay between `#5eead4` and `#f0fdfa`, as imagery.md allows. The amber indicator is set to exactly `#fbbf24`. |
| `banner-dark.svg`, `banner-light.svg` | The recoloured hero (WebP, quality 90, method 6), then the kit's `logo/lockup-horizontal-on-dark.svg` or `-on-light.svg` inlined unchanged at a 72 px mark (`scale(2.25)`), replacing the separate mark and the system-font "Pick Your AI". The tagline is DM Sans Regular 26 px, converted to outlines with fontTools so it renders identically without loading a font (`#5eead4` on dark, `#0f766e` on light). This closes the lockup gap that [decision 0002](https://github.com/Pick-Your-AI/pick-your-ai-brand-kit/blob/v1.0.1/decisions/0002-logo-and-name.md) recorded for `.github`. |
| Six `repo-cards/*.png` and `thumbs/*.webp` | The old Segoe UI text, the rule and its amber node were removed, and the background under them was filled from the surrounding pixels. The empty left side is dimmed (to 72 %, easing back to 100 % by x = 640) so the text and the lockup's tile stand out. Then the same teal-scale mapping as the heroes, with tones up to `#0f766e` kept smooth so the background glow has no hard edges. The kit's `logo/png/lockup-horizontal-on-dark-64.png` is placed unchanged at (56, 56); the repository name is Space Grotesk Bold 52 px in `#f0fdfa`, the role DM Sans Medium 27 px in `#5eead4`, the status DM Sans Regular 21 px in `#f0fdfa`, all from the kit's `fonts/`. Each card now has exactly one amber element in the illustration (the logo's own dot is part of the logo). Thumbnails: 640 × 320 Lanczos, WebP quality 82, method 6. |
| `tiers/t0.png`–`t6.png` | Teal scale only (`#115e59` to `#f0fdfa`), no amber; alpha unchanged. |
| `avatar-500.png` | The kit's `logo/png/mark-1024.png`, unchanged, composited on a full-bleed `#0f766e` square (so GitHub's crop stays teal) and resized to 500 × 500 with Lanczos. |

Palette drift, measured the same way as before (share of opaque pixels more than ΔRGB 12 from every colour in the kit's `tokens/tokens.json`):

| Asset | Before | After | What is left |
| --- | --- | --- | --- |
| `hero-dark.png` | 39 % | 4 % | The allowed navy → deep-teal background gradient and anti-aliased edges |
| `hero-light.png` | 22 % | 6 % | The light background's soft shadows and blueprint grid (blends of `#5eead4` and `#f0fdfa`) |
| Repository cards | 45–58 % | 14–33 % | The smooth dark background and glow, which are blends of neighbouring dark tokens. Android and Apple are highest (32 % and 33 %) because their dark device screens are large smooth areas. |
| Tier icons | 76–93 % | 16–32 % | Semi-transparent anti-aliased edges and the narrow blends between faces |
| `avatar-500.png` | 0 % | 1 % | Anti-aliased edges of the "P" and the dot |

Before publishing, every image was checked by eye in both themes, `brand-check` v1.0.1 ran with no findings in enforce mode, and the amber count was measured: one amber area in each hero and card illustration, none in the tier icons.

The recolour flattens the shading, so surfaces read as flat matte panels and some soft highlights became banded steps. A fresh generation with the image tool recorded above, prompted with the kit's palette, would keep more of the original shading; these prompts can be reused for that.

### Still different from the kit's imagery rules

| Asset | Difference | Why it matters |
| --- | --- | --- |
| `docs/images/banner.png` | The README showcase banner, made by the `github-showcase` toolchain (see `docs/images/.showcase.json`), not by `image_gen` and not recorded above. 89 % of pixels are exact palette values; the rest is anti-aliasing. It does contain amber: a filled `#fbbf24` "Organization profile" chip, set as dark text on amber. Not part of #54's `assets/` list, so left unchanged. | Provenance: imagery requires a recorded entry for every generated image, and this file has none in this record. Accent: the chip is a large amber element, not the single small accent, and amber is also text-on-fill rather than a decorative dot. |
| `icon.png` | Repository icon from the showcase toolchain, recorded below. Transparent ground (not white, despite the prompt); the teal outline is `#0c7572`-family, so 25 % of opaque pixels are more than ΔRGB 12 from any palette colour. The single spark is `#fab728`-family, not `#fbbf24`. Left unchanged here because re-rendering it belongs to the showcase toolchain. | Within 0001 on the "one amber" rule, but the spark is a near-match of the token amber rather than the token itself. |
| Favicon set | The repository ships `favicon.svg` only. The kit's Favicon row also lists `favicon.ico` and `logo/png/mark-32.png`, `mark-180.png` (Apple touch), `mark-192.png` and `mark-512.png` for a web manifest. | Imagery: the favicon set includes the ICO and PNG variants. A GitHub organization profile has no use for them; a web app that vendors these files would. |

Violet is absent from every asset, as 0001 item 5 requires.

## heroA

```text
Use case: stylized-concept. Create a text-free wide editorial hero illustration for Pick Your AI, variant A. Output landscape 1600x500 if possible, 3.2:1 composition. Precise engineered friendly isometric modular AI stack parts: one model microchip, one GPU expansion card, one database cylinder, one plug-in tool block, one guardrail shield. All five recognizable abstract unbranded parts slot into a layered low-profile tray on the RIGHT two thirds. Left third calm empty space for later typeset wordmark. Subtle blueprint grid. Teal surfaces strictly #0f766e #115e59 #14b8a6 #5eead4, pale highlights #f0fdfa, one small amber #fbbf24 highlight echoing a signature dot. Deep background gradient #042f2e to #0b1f1e. Soft upper-left light, clean bevels, restrained orthographic geometry, crisp high quality illustration. No text, lettering, numbers, logos, trademarks, UI, screenshots, robots, brains, faces, purple, or neural-net webs.
```

## heroB

```text
Use case: stylized-concept. Wide 1600x500 text-free hero variant B. Precise engineered friendly isometric modular AI stack: five abstract unbranded parts (model microchip, GPU expansion card, database cylinder, plug-in/tool block, guardrail shield) slot into one layered tray. All objects on RIGHT two thirds, quiet empty LEFT third for later wordmark. Clean simplified matte machined geometry, orthographic camera, soft upper-left light. Subtle low-contrast blueprint grid. Teal surfaces #0f766e #115e59 #14b8a6 #5eead4 with #f0fdfa highlights. Exactly ONE small amber #fbbf24 circular indicator; all contacts and edges teal, no other gold accents. Deep background #042f2e to #0b1f1e. Crisp elegant restrained illustration with generous breathing room. No text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, faces, purple, neon glow or neural webs.
```

## heroLight

```text
Edit the referenced hero illustration to create its LIGHT THEME companion. Keep identical five objects, tray, camera, layout, single amber indicator, left-third negative space, no text and no logos. Replace dark background with exact pale mint #f0fdfa and very subtle #5eead4 blueprint lines. Give tray and parts lighter teal matte surfaces #0f766e #14b8a6 #5eead4 with deep #115e59 edges. Soft upper-left studio lighting and gentle shadows. Keep the illustration clear and friendly, no neon, no new objects, no UI. Wide aspect 1600x500.
```

## t0

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: compact configuration control block with three physical sliders at different positions and one rotary dial. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## t1

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: one model microchip, square raised blank central die on a compact substrate with chunky teal contacts along four edges. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## t2

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: one compact GPU expansion card with a single large cooling fan and plain teal connector, no branding. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## t3

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: one database cylinder beside one blank document sheet with a folded corner. This tier is optional: use an outlined teal construction with hollow/open faces and a clearly visible dashed teal perimeter around its isometric base. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## t4

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: two connected plug-in blocks with a short physical cable and simple plug pins. This tier is optional: use an outlined teal construction with hollow/open faces and a clearly visible dashed teal perimeter around its isometric base. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## t5

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: one large simple gear resting on a three-layer dataset tile stack, all tiles blank. This tier is optional: use an outlined teal construction with hollow/open faces and a clearly visible dashed teal perimeter around its isometric base. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## t6

```text
Use case: stylized-concept. Single isolated isometric icon for a technical AI stack tier, centered, square 128x128 target with generous transparent margin, actual transparent background. Subject: one upright solid guardrail shield with a single simple raised pale mint pulse line across its face. Clean matte machined teal geometry #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa. Orthographic 30-degree view, soft upper-left light, crisp large simple silhouette readable at 48px. No floor, no background, no text, letters, numbers, logos, trademarks, UI screenshots, glow, purple or amber. Friendly engineered style matching modular hardware illustration.
```

## cardApplication

```text
Use case: stylized-concept. Text-free repository social card background, wide 1280x640. Precise engineered friendly isometric illustration of a modular AI stack tray with model chip, GPU, database and tool block, all on the right half, leaving left half and top-left calm empty for real text composed later. Matte teal #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa, one tiny amber #fbbf24 indicator. Background deep #042f2e to #0b1f1e with subtle blueprint grid. Soft upper-left light, clean bevels, no text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, purple or neon.
```

## cardResearch

```text
Use case: stylized-concept. Text-free repository social card background, wide 1280x640. Precise engineered friendly isometric illustration of a research evidence tray with a database cylinder, three blank document plates and a magnifying lens, all on the right half, leaving left half and top-left calm empty for real text composed later. Matte teal #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa, one tiny amber #fbbf24 indicator. Background deep #042f2e to #0b1f1e with subtle blueprint grid. Soft upper-left light, clean bevels, no text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, purple or neon.
```

## cardLeaderboard

```text
Use case: stylized-concept. Text-free repository social card background, wide 1280x640. Precise engineered friendly isometric illustration of three equal-height contribution tiles linked to blank evidence documents, an abstract recognition medallion with blank center, no rankings, bars, scores or charts, all on the right half, leaving left half and top-left calm empty for real text composed later. Matte teal #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa, one tiny amber #fbbf24 indicator. Background deep #042f2e to #0b1f1e with subtle blueprint grid. Soft upper-left light, clean bevels, no text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, purple or neon.
```

## cardGithub

```text
Use case: stylized-concept. Text-free repository social card background, wide 1280x640. Precise engineered friendly isometric illustration of a community documentation tray with three interlocking blank rounded tiles and an upright open book with totally blank pages, abstract shared foundations, all on the right half, leaving left half and top-left calm empty for real text composed later. Matte teal #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa, one tiny amber #fbbf24 indicator. Background deep #042f2e to #0b1f1e with subtle blueprint grid. Soft upper-left light, clean bevels, no text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, purple or neon.
```

## cardAndroid

```text
Use case: stylized-concept. Text-free repository social card background, wide 1280x640. Precise engineered friendly isometric illustration of a generic unbranded small handheld slab with a completely blank dark glass face beside two modular model chips in a layered planning tray. No device logo or distinctive manufacturer details, no robot mascots, all on the right half, leaving left half and top-left calm empty for real text composed later. Matte teal #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa, one tiny amber #fbbf24 indicator. Background deep #042f2e to #0b1f1e with subtle blueprint grid. Soft upper-left light, clean bevels, no text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, purple or neon. Strict revision: all chip contacts, edges, and device buttons must be teal or pale mint, NEVER gold. Exactly one small circular amber dot on the tray. Use simplified illustrative block geometry, no photorealistic consumer device.
```

## cardApple

```text
Use case: stylized-concept. Text-free repository social card background, wide 1280x640. Precise engineered friendly isometric illustration of two generic unbranded rounded handheld slabs of different sizes, completely blank dark glass faces, beside a single model chip in a layered planning tray. No device logo or distinctive manufacturer details, no fruit emblems, no robot mascots, all on the right half, leaving left half and top-left calm empty for real text composed later. Matte teal #0f766e #115e59 #14b8a6 #5eead4, highlights #f0fdfa, one tiny amber #fbbf24 indicator. Background deep #042f2e to #0b1f1e with subtle blueprint grid. Soft upper-left light, clean bevels, no text, letters, numbers, logos, trademarks, UI, screenshots, robots, brains, purple or neon. Strict revision: all chip contacts, edges, and device buttons must be teal or pale mint, NEVER gold. Exactly one small circular amber dot on the tray. Use simplified illustrative block geometry, no photorealistic consumer device.
```

## assets/icon.png

- Date: 2026-10-30
- Tool and model: Codex built-in `image_gen` via codex-cli 0.164.0 / model: not reported (do not infer an API model)
- Seed: not supported
- Reference images: none
- Prompt: (verbatim, fenced)

```text
Use your image generation capability to create ONE image. Do not modify any other files.

NEON NIGHT REPO ICON · Pick-Your-AI/.github

Create one square 1024 × 1024 px image of a single repository glyph.
Use a simple geometric silhouette with a luminous outline and one accent spark.
Keep the background empty and the glyph inside the central 688 × 688 px square.
Size class WIDE: the glyph spans close to the full 688 px width and is about 430 to 560 px tall.

GLYPH: Organization profile card with stacked build slots. A rounded-rectangle profile card in outline. On the left of the card a plain circular avatar ring; on the right three short horizontal rounded bars stacked vertically with even gaps, like component slots in a build list. The bars and ring are empty outlines with no marks inside.
SPARK PLACEMENT: A small four-point spark at the top-right corner of the card, overlapping the outline slightly.
PALETTE: outline #0F766E, glow #14B8A6; one spark in #FBBF24.
The spark is the only filled shape and the only element in #FBBF24; keep the
glyph outline in #0F766E so the spark remains distinct at small sizes.

No text, letters, numbers, words, logos, brand marks, human figures or third-party IP.

Produce exactly one image.
The lock pass renders assets/icon.png as a flat glyph in the family's light-surface
inks, without a tile or glow. Do not render the repository name in the image.
NEGATIVE LIST: no tile, card background, frame or border around the glyph; no gradient background; no text of any kind (including inside the card, bars or avatar ring); no letters, numbers or symbols; no logos; no people or faces; no extra objects; no shadows beyond a soft glow; background must be a flat empty white (#FFFFFF) with nothing touching the edges.
ASPECT RATIO: square 1:1, 1024x1024.
STYLE: flat vector look. Perfectly flat solid fills and crisp anti-aliased edges only; no texture, grain, noise, paper effect, gradients, glow haze, shadows or JPEG artifacts anywhere, including the white background (one single flat #FFFFFF). Few colors: only #0F766E, #14B8A6 (used sparingly) and #FBBF24, on white.
```

- Candidates: 2 attempts; selected: attempt 2 (attempt 1 normalized to 540 KB, over the 300 KB budget, with `--ground auto` keeping the white ground opaque; attempt 2 used a flat-fill prompt and `--ground transparent`)
- Post-processing: github-showcase-skill `content icon normalize --ground transparent` (keyed from #FEFEFE, trimmed, fitted to the 688 px live area); output sha256 a99019b527de2b753f220fa6e65ee4413d09acd278a2fe29fb833e07dc0a8083; size 143 KB
