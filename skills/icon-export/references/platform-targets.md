# Platform icon target matrix

Verified export targets with sources (re-read 2026-12). Tags: [primary]
vendor/spec docs, [community] measured consensus.

**Contents:** Favicons & PWA · Apple · Android/Play · GitHub · ICO format ·
Rounded vs square rule

## Favicons & PWA (the modern minimal set) [primary/community]

Per Evil Martians' maintained "How to Favicon" guidance
(<https://evilmartians.com/chronicles/how-to-favicon-in-2021-six-files-that-fit-most-needs>,
2026 edition: "three files that fit most needs" + PWA extras):

| File | Size | Notes |
| --- | --- | --- |
| `favicon.ico` | 32 (we embed 16+32+48) | legacy default; browsers pick |
| `icon.svg` | vector | `<link rel="icon" type="image/svg+xml">` |
| `apple-touch-icon.png` | 180×180 | iOS home-screen; opaque, full-square (iOS rounds it) |
| `icon-192.png` / `icon-512.png` | 192, 512 | web manifest icons |
| `icon-mask-512.png` | 512, `purpose: maskable` | safe zone below |

Maskable safe zone: the guaranteed-visible region is a centered circle with
radius = **40% of the icon's minimum dimension** (diameter 80%); outer 10%
ring is routinely cropped (web.dev, <https://web.dev/articles/maskable-icon>;
W3C manifest spec). [primary]

Head tags (what `snippet.html` contains):

```html
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
```

## Apple [primary]

- **App Store / Xcode**: one full-square **1024×1024** image; the system
  applies the mask on iOS, iPadOS and macOS. Submit square, never pre-rounded
  (<https://developer.apple.com/design/human-interface-guidelines/app-icons>).
- App Store artwork must carry no alpha channel; `appstore-1024.png` is written
  as plain RGB.
- **Dark and tinted variants (asset catalog)** are optional, the system generates
  missing ones. Supplied by hand, the dark one has a transparent background and
  the tinted one is grayscale
  (<https://developer.apple.com/documentation/xcode/configuring-your-app-icon>).
- **macOS .icns** via `iconutil -c icns <name>.iconset`; the `.iconset` folder
  must contain exactly the iconutil-named files
  `icon_16x16.png, icon_16x16@2x.png, icon_32x32.png, icon_32x32@2x.png,
  icon_128x128.png, icon_128x128@2x.png, icon_256x256.png, icon_256x256@2x.png,
  icon_512x512.png, icon_512x512@2x.png` (@2x = double pixels).
  The rounded tile is inset to **824/1024** with a transparent margin. macOS
  11–15 draw an `.icns` unchanged, and app icons there fill about 80% of the
  canvas, so a full-bleed tile looks oversized in the Dock. macOS 26 re-fits an
  `.icns` to its own shape: full-bleed, inset and square sources all came out at
  the same size when tested on 26.5. [community, measured]
- iOS/macOS 26 "Liquid Glass": layered icons + 6 appearances are authored in
  **Icon Composer** from separate layers, SVG preferred: no background colour, no
  corner mask, at most four groups; the background is set in the tool
  (<https://developer.apple.com/documentation/xcode/creating-your-app-icon-using-icon-composer>).
  From this repo's master, `#glyph` alone is the foreground layer. Knockouts
  painted in the background colour must become real holes first
  (`fill-rule="evenodd"`). Version-sensitive — re-check at each OS cycle.

## Android / Play Store [primary]

- **Play Store listing icon: 512×512, 32-bit PNG, sRGB, at most 1024 KB, full
  square.** Google Play rounds it (30% of the size) and adds the shadow. Leave
  no transparency: Play shows its own background colour through it
  (<https://developer.android.com/distribute/google-play/resources/icon-design-specifications>).
- **Adaptive launcher icons** are 108×108dp layers (foreground, background, and
  a monochrome one for themed icons) with a 66×66dp safe zone; the logo is
  48–66dp and the outer 18dp on each side belong to the mask
  (<https://developer.android.com/develop/ui/views/launch/icon_design_adaptive>).
  An app-project artifact (Android Studio/resource pipeline), out of scope here.
  When someone builds one from the master: take the glyph without the tile and
  scale it to 48dp on its longest side. Go larger only while all of it stays
  inside a 66dp circle, because launchers can cut the layer to a circle. Give the
  monochrome layer real holes, because the launcher tints everything opaque.

## GitHub [primary]

- Repo **social preview: 1280×640** recommended (minimum 640×320), PNG, JPG or
  GIF under 1 MB
  (<https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/customizing-your-repositorys-social-media-preview>).
  Uploaded in repo Settings → Social preview (no API for it).
- Org/user avatars: square upload, any reasonable size ≥ 500 px works; we ship
  512 from the **full-square variant** because GitHub applies its own
  (rounded/circular) mask to avatars.

## ICO format [primary]

ICO is a tiny container: `ICONDIR` (6 bytes) + 16-byte `ICONDIRENTRY` per
image + image blobs. Entries may be **PNG-compressed** (supported since
Windows Vista) — that's what the exporter writes, at 16/32/48 px, the sizes
Windows actually picks for tabs/taskbar/desktop
(<https://en.wikipedia.org/wiki/ICO_(file_format)>).

## The rounded-vs-square rule (why two variants exist)

| Surface | Variant | Why |
| --- | --- | --- |
| favicon.ico, icon.svg, 192/512, README/docs, icns (inset) | **rounded master** | nothing else will round it |
| apple-touch-icon, App Store 1024, Play 512, maskable, GitHub avatar | **square** | platform applies its own mask; pre-rounding double-masks and leaves transparent corner slivers |
