# Icon canvas geometry

Verified facts and house conventions for the master icon SVG. Apple and Android
sources re-read 2026-12, the rest 2026-07. Tags: [primary] Apple/vendor docs, [community] measured/reverse-
engineered consensus, [house] this repo's own convention.

**Contents:** Canvas & background · Apple corner geometry · Apple's icon grid ·
Grid & glyph proportions · Safe zones · Optical centering · Current Apple
pipeline notes

## Canvas & background [house]

- Master canvas: `viewBox="0 0 1024 1024"` — matches the largest size every
  platform asks for, divides cleanly into 16/32/64… exports.
- Background: a **squircle `<path id="bg">`**, generated — never hand-written —
  by `scripts/squircle.py`. Flat fill, dark grey band `#26262B`–`#2E2E33`, no
  gradient, no stroke. Defaults: radius **25.78%** of the side, corner
  smoothing **0.6**. `--legacy` emits the iOS 7–18 22.37% shape; `--size`
  rescales for non-1024 canvases.
- The rounded-rect background ships on **self-rendered surfaces** (favicons,
  PWA non-maskable, docs). Platform-masked targets (iOS/App Store,
  apple-touch-icon, Play Store, maskable PWA, avatars) receive the
  **full-square variant** (`#bg` swapped for a plain square) because those
  platforms apply their own mask — pre-rounding double-masks and leaves
  transparent corner slivers.

## Apple corner geometry

- Developers submit **full-square** 1024×1024 icons; on iOS, iPadOS and macOS
  the system applies the mask itself, and Apple asks for "unmasked layers"
  (<https://developer.apple.com/design/human-interface-guidelines/app-icons>).
  [primary]
- The corner is a **continuous curve**, not a circular arc: curvature ramps in
  and out instead of jumping at the tangent point. It is also **not a pure
  superellipse** — Figma's own investigation found a "small but systematic
  discrepancy" for every exponent `n`, and the shape was ultimately
  reverse-engineered as tuned Béziers from `UIBezierPath`
  (<https://www.figma.com/blog/desperately-seeking-squircles/>,
  <https://liamrosenfeld.com/posts/apple_icon_quest/>). [community]
- The practical reproduction everyone converged on is **Figma's corner
  smoothing at 0.6** (Figma's own `iOS` preset) applied to a given corner
  radius (<https://help.figma.com/hc/en-us/articles/360050986854>,
  <https://squircle.js.org/blog/squircles-in-apple-design>). That construction
  is what `scripts/squircle.py` implements. [community]
- **The radius changed in the 26 generation.** Legacy iOS 7–18 measured
  ≈ **22.37%** of the side (≈229 on 1024). iOS/iPadOS/macOS 26+ ("Liquid
  Glass") is visibly rounder: measured at **16.5 on a 64 pt icon = 25.78%**
  (≈264 on 1024) in Apple's updated design resources
  (<https://mastodon.social/@yanlu/114657809111058699>). Apple has never
  published either number — both are measurements, and they are the reason the
  radius lives in one generator script instead of scattered literals.
  [community]
- House ruling (revised): **generate the squircle path.** The previous ruling
  used a plain `rx` rect on the grounds that the difference was sub-pixel; at
  the 26-generation radius it is not — the smoothed corner departs visibly from
  the arc across the whole quarter-turn, which is precisely the "subtly wrong"
  look beside real icons. A script makes the path maintainable, so the argument
  for approximating it is gone. [house]

## Apple's icon grid [primary]

- WWDC25 introduced a new icon grid: **1024 px for iPhone, iPad and Mac; 1088 px
  for Apple Watch** — the Watch canvas overshoots the rounded rectangle so both
  share one grid under its circular mask
  (<https://developer.apple.com/videos/play/wwdc2025/220/>, specifications table in
  the HIG page above).
- Following the grid is not mandatory, but aligned icons sit better among system
  icons. Its primary circle is about 80% of the canvas width, close to this
  repo's **r=409** safe circle; Apple's pages do not publish that figure, so
  take the template from Apple Design Resources when it has to be exact.

## Grid & glyph proportions [house]

- Work on a **64-unit grid** (1024/16); snap to 32/16 where finer detail is
  unavoidable. Round everything to ≤ 2 decimals — over-precision is invisible
  complexity and a known LLM failure smell.
- Glyph max dimension: **460–655 units (45–64%)** of the canvas. Under ~35%
  reads empty at 512 px; over ~64% crowds the corners and breaks safe zones.
- Stroke widths: one value, ≥ 48 units (48/1024 ≈ 0.75 px at 16 px — the
  practical floor for favicon survival); a second weight only when the concept
  demands hierarchy.

## Safe zones

- **PWA maskable:** the guaranteed-visible region is a centered circle with
  radius **40% of the icon width** (<https://web.dev/articles/maskable-icon>).
  [primary]
- **Android adaptive is tighter:** a 66dp safe zone on a 108dp layer is 61% of
  the width, so a glyph that fills the r=409 circle is clipped if the master is
  scaled onto the whole 108dp layer. Map the master to the inner 72dp instead
  (18dp inset on each side); r=409 then lands inside the 66dp zone
  (<https://developer.android.com/develop/ui/views/launch/icon_design_adaptive>).
  [primary]
- Keep the whole glyph inside the centered **r=409** circle on the 1024 canvas;
  the background may bleed to the edges (that's its job). `check_svg.py` warns
  when the glyph bbox risks the zone. The circle **overrides the 45–64% size
  band**: a square-ish bbox fits the circle only up to ~578 units
  (409·√2), so glyphs whose filled geometry reaches the bbox corners must stay
  below that even though the band allows 655.

## Optical centering [community]

- Geometric centering of asymmetric-weight glyphs (triangles, arrows) looks
  low/off; nudge toward visual balance ≤ 8 units, or better, rebalance the
  shapes. White-on-dark marks read slightly smaller/cramped versus dark-on-
  light — check the render, not the math (Dansky reversal test).

## Current Apple pipeline notes (2026) [primary]

- iOS 26/macOS 26 introduced **Icon Composer** and layered "Liquid Glass"
  icons with six appearances (default, dark, clear light, clear dark, tinted
  light, tinted dark) driven from one layered file.
- An app still accepts a **flat 1024 PNG** instead: the system then splits
  foreground from background itself and generates the appearances you do not
  supply, with glass effects only on large, simple shapes (HIG, "Icon formats",
  October 2026). That is the durable baseline this repo exports.
- **Icon Composer itself takes layers, not the flat icon**: foreground artwork
  as SVG, no background colour, no corner mask; the background is set inside the
  tool
  (<https://developer.apple.com/documentation/xcode/creating-your-app-icon-using-icon-composer>).
  The master already separates them: `#glyph` is the foreground layer, `#bg`
  only supplies the colour. Before handing `#glyph` over, turn knockouts that
  are painted in the background colour into real holes (one `<path>` with
  `fill-rule="evenodd"`), or they arrive as dark shapes on top of the glass.
