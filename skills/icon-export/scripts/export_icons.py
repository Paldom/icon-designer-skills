#!/usr/bin/env python3
"""export_icons.py — turn an approved master icon SVG into platform assets.

Input: the 1024x1024 master SVG (rounded-rect background, per icon-draw).
Outputs, grouped by --targets (default: all):

  web     favicon.ico (16+32+48), icon.svg, apple-touch-icon.png (180, square),
          icon-192.png, icon-512.png (rounded), icon-mask-512.png (square,
          maskable), snippet.html, manifest.webmanifest
  apple   appstore-1024.png (square, no alpha channel),
          icon.iconset/ (10 PNGs, iconutil naming) [+ icon.icns on macOS];
          rounded tile inset to 824/1024, the size macOS app icons use
  android play-store-512.png (square, opaque, 32-bit)
  github  social-preview-1280x640.png, avatar-512.png (square)

Platform-masked targets (App Store, Play, apple-touch-icon, maskable) are
rendered from a derived FULL-SQUARE variant — the master's rounded background
is replaced by a plain full-bleed square — so the platform's own mask is the
only rounding. Self-rendered surfaces keep the master's squircle.

Pure stdlib. Autodetects a renderer (rsvg-convert → resvg → cairosvg →
inkscape → ImageMagick → macOS built-in sips/qlmanage). Refuses to overwrite
existing files without --force. Validates every PNG's dimensions, that rounded
assets have transparent corners, and the ICO structure.
Exits non-zero on any failure.

Usage:
    python3 export_icons.py MASTER.svg [--out DIR] [--targets web,apple,android,github]
                            [--name icon] [--force]
"""

from __future__ import annotations

import argparse
import copy
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

SVG_NS = "http://www.w3.org/2000/svg"
ALL_TARGETS = ("web", "apple", "android", "github")
ICO_SIZES = (16, 32, 48)
ICONSET = [  # (filename, pixel size) — iconutil naming convention
    ("icon_16x16.png", 16),
    ("icon_16x16@2x.png", 32),
    ("icon_32x32.png", 32),
    ("icon_32x32@2x.png", 64),
    ("icon_128x128.png", 128),
    ("icon_128x128@2x.png", 256),
    ("icon_256x256.png", 256),
    ("icon_256x256@2x.png", 512),
    ("icon_512x512.png", 512),
    ("icon_512x512@2x.png", 1024),
]
INSTALL_HINTS = [
    ("rsvg-convert", "brew install librsvg          # or: apt install librsvg2-bin"),
    ("resvg", "cargo install resvg           # or: brew install resvg"),
    ("cairosvg", "pip install cairosvg          # needs system cairo"),
    ("inkscape", "brew install --cask inkscape  # or: apt install inkscape"),
    ("magick", "brew install imagemagick      # or: apt install imagemagick"),
    ("sips", "built into macOS (fallback; used automatically)"),
]

SNIPPET_HTML = """<!-- head tags for the exported icon set -->
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/{name}.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
"""

MANIFEST = """{
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icon-512.png", "sizes": "512x512", "type": "image/png" },
    { "src": "/icon-mask-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
"""


# Store PNG layouts: App Store rejects an alpha channel, Play asks for 32-bit RGBA.
STORE_CHANNELS = {"appstore-1024.png": 3, "play-store-512.png": 4}
CORNER_ERROR = (
    "the renderer painted the area outside the rounded tile, so the icon would show "
    "solid corners — install librsvg (brew install librsvg) or resvg and re-run"
)


def fail(msg: str, code: int = 1) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return code


def run(cmd: list[str]) -> bool:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"  note: {cmd[0]}: {exc}", file=sys.stderr)
        return False
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()
        print(
            f"  note: {cmd[0]} exited {proc.returncode}: {tail[-1] if tail else ''}",
            file=sys.stderr,
        )
        return False
    return True


def render_macos(svg: Path, w: int, h: int, out: Path) -> bool:
    """Built-in macOS fallback. sips keeps transparency; qlmanage, for systems
    whose sips cannot read SVG, paints it white (the corner check catches that)."""
    with tempfile.TemporaryDirectory() as td:
        try:
            tree = ET.parse(svg)  # noqa: S314 - parses a local file the caller supplies; defusedxml would add a runtime dependency a skill must not have
        except (ET.ParseError, OSError):
            return False
        tree.getroot().set("width", str(w))  # sips renders at the root's own size
        tree.getroot().set("height", str(h))
        sized, made = Path(td) / "sized.svg", Path(td) / "sips.png"
        tree.write(sized, encoding="utf-8", xml_declaration=False)
        cmd = ["sips", "-s", "format", "png", str(sized), "--out", str(made)]
        if run(cmd) and png_size(made) == (w, h):
            shutil.move(str(made), out)
            return True
    return render_qlmanage(svg, w, h, out)


def render_qlmanage(svg: Path, w: int, h: int, out: Path) -> bool:
    """qlmanage only makes square thumbnails and zoom-fills non-square SVGs.
    For w != h, letterbox the SVG into a square (content centered), render the
    square, then center-crop with sips (also built into macOS)."""
    with tempfile.TemporaryDirectory() as td:
        src = svg
        if w != h:
            side = max(w, h)
            try:
                ET.register_namespace("", SVG_NS)
                inner = ET.parse(svg).getroot()  # noqa: S314 - parses a local file the caller supplies; defusedxml would add a runtime dependency a skill must not have
            except (ET.ParseError, OSError):
                return False
            box = ET.Element(
                f"{{{SVG_NS}}}svg",
                {"viewBox": f"0 0 {side} {side}", "width": str(side), "height": str(side)},
            )
            g = ET.SubElement(
                box,
                f"{{{SVG_NS}}}g",
                {"transform": f"translate({(side - w) / 2:g},{(side - h) / 2:g})"},
            )
            for child in inner:
                g.append(copy.deepcopy(child))
            src = Path(td) / "boxed.svg"
            ET.ElementTree(box).write(src, encoding="utf-8", xml_declaration=False)
        if not run(["qlmanage", "-t", "-s", str(max(w, h)), "-o", td, str(src)]):
            return False
        produced = Path(td) / (src.name + ".png")
        if not produced.is_file():
            return False
        if w != h and not run(
            ["sips", "-c", str(h), str(w), str(produced), "--out", str(produced)]
        ):
            return False
        shutil.move(str(produced), out)
    return True


def make_renderer(tool: str):
    if tool == "rsvg-convert":
        return lambda svg, w, h, out: run(
            [
                "rsvg-convert",
                "--width",
                str(w),
                "--height",
                str(h),
                "--keep-aspect-ratio",
                str(svg),
                "-o",
                str(out),
            ]
        )
    if tool == "resvg":
        return lambda svg, w, h, out: run(
            ["resvg", "--width", str(w), "--height", str(h), str(svg), str(out)]
        )
    if tool in ("cairosvg", "cairosvg-module"):
        base = ["cairosvg"] if tool == "cairosvg" else [sys.executable, "-m", "cairosvg"]
        return lambda svg, w, h, out: run(
            [*base, str(svg), "-o", str(out), "--output-width", str(w), "--output-height", str(h)]
        )
    if tool == "inkscape":
        return lambda svg, w, h, out: run(
            [
                "inkscape",
                "--export-type=png",
                f"--export-filename={out}",
                f"--export-width={w}",
                f"--export-height={h}",
                str(svg),
            ]
        )
    if tool == "magick":
        return lambda svg, w, h, out: run(
            ["magick", "-background", "none", str(svg), "-resize", f"{w}x{h}", f"PNG32:{out}"]
        )
    if tool == "sips":
        return render_macos
    raise ValueError(tool)


def stripping(render):
    """Wrap a renderer so no PNG leaves this exporter carrying metadata."""

    def wrapped(svg, w, h, out):
        ok = render(svg, w, h, out)
        if ok:
            strip_png_metadata(Path(out))
        return ok

    return wrapped


def detect():
    for tool in ("rsvg-convert", "resvg", "cairosvg", "inkscape", "magick", "sips"):
        if shutil.which(tool):
            return tool, stripping(make_renderer(tool))
    try:
        import cairosvg  # noqa: F401

        return "cairosvg-module", stripping(make_renderer("cairosvg-module"))
    except ImportError:
        return None


PNG_SIG = b"\x89PNG\r\n\x1a\n"
# Ancillary PNG chunks that carry provenance/authoring metadata rather than
# pixels. Renderers inject these silently — macOS qlmanage/sips writes an eXIf
# chunk into every PNG and an Adobe XMP iTXt packet into some. caBX is where a
# C2PA manifest would live if raster tooling ever entered the pipeline.
# Colour-critical chunks (sRGB/gAMA/cHRM/iCCP/tRNS/PLTE/bKGD/sBIT) are kept:
# dropping those changes how the image renders.
PNG_META_CHUNKS = {b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME", b"caBX", b"dSIG"}
STRIPPED = [0, 0]  # files touched, bytes removed — reported at the end


def strip_png_metadata(path: Path) -> int:
    """Remove metadata chunks from a PNG in place; return bytes removed.

    PNG CRCs are per-chunk, so whole chunks can be dropped without recomputing
    anything. Any malformed/truncated file is left untouched.
    """
    try:
        d = path.read_bytes()
    except OSError:
        return 0
    if not d.startswith(PNG_SIG):
        return 0
    out = bytearray(d[:8])
    i, removed = 8, 0
    while i + 12 <= len(d):
        ln = struct.unpack(">I", d[i : i + 4])[0]
        typ = d[i + 4 : i + 8]
        end = i + 12 + ln
        if end > len(d):
            return 0  # truncated — do not rewrite
        if typ in PNG_META_CHUNKS:
            removed += end - i
        else:
            out += d[i:end]
        i = end
        if typ == b"IEND":
            break
    if not removed:
        return 0
    path.write_bytes(bytes(out))
    STRIPPED[0] += 1
    STRIPPED[1] += removed
    return removed


def clean_svg_copy(src: Path, dest: Path) -> None:
    """Ship the master without authoring comments or <metadata> blocks."""
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<metadata\b[^>]*>.*?</metadata>", "", text, flags=re.S)
    text = re.sub(r"[ \t]+$", "", text, flags=re.M)
    text = re.sub(r"\n{2,}", "\n", text)
    dest.write_text(text.strip() + "\n", encoding="utf-8")


def png_size(path: Path) -> tuple[int, int] | None:
    try:
        head = path.read_bytes()[:24]
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


def read_png(path: Path) -> tuple[int, int, int, bytearray] | None:
    """(width, height, channels, pixels) of an 8-bit, non-interlaced RGB/RGBA PNG."""
    size = png_size(path)
    d = path.read_bytes() if size else b""
    if size is None or d[24] != 8 or d[25] not in (2, 6) or d[28] != 0:
        return None
    (w, h), n = size, 4 if d[25] == 6 else 3
    i, idat = 8, b""
    while i + 12 <= len(d):
        ln = struct.unpack(">I", d[i : i + 4])[0]
        if d[i + 4 : i + 8] == b"IDAT":
            idat += d[i + 8 : i + 8 + ln]
        i += 12 + ln
    try:
        raw = zlib.decompress(idat)
    except zlib.error:
        return None
    stride = w * n
    if len(raw) < h * (stride + 1):
        return None
    px, prev = bytearray(), bytearray(stride)
    for y in range(h):
        pos = y * (stride + 1)
        f, line = raw[pos], bytearray(raw[pos + 1 : pos + 1 + stride])
        for x in range(stride if f else 0):
            left = line[x - n] if x >= n else 0
            up = prev[x]
            if f == 1:
                add = left
            elif f == 2:
                add = up
            elif f == 3:
                add = (left + up) // 2
            else:
                diag = prev[x - n] if x >= n else 0
                pa, pb, pc = abs(up - diag), abs(left - diag), abs(left + up - 2 * diag)
                add = left if pa <= pb and pa <= pc else up if pb <= pc else diag
            line[x] = (line[x] + add) & 0xFF
        px += line
        prev = line
    return w, h, n, px


def make_opaque(path: Path, bg_fill: str, channels: int) -> bool:
    """Rewrite a store PNG with no transparency, as RGB (3) or 32-bit RGBA (4)."""
    got = read_png(path)
    if got is None:
        return False
    w, h, n, px = got
    if n == 4:
        fill = bg_fill.lstrip("#")
        fill = "".join(c * 2 for c in fill) if len(fill) == 3 else fill
        back = bytes.fromhex(fill)
        for i in range(3, len(px), 4):
            a = px[i]
            if a < 255:
                for c in range(3):
                    px[i - 3 + c] = (px[i - 3 + c] * a + back[c] * (255 - a) + 127) // 255
    planes = [px[c::n] for c in range(3)]
    if channels == 4:
        planes.append(bytearray(b"\xff" * (w * h)))
    flat = bytearray(w * h * channels)
    for c, plane in enumerate(planes):
        flat[c::channels] = plane
    stride = w * channels
    raw = b"".join(b"\0" + flat[y * stride : (y + 1) * stride] for y in range(h))

    def chunk(typ: bytes, data: bytes) -> bytes:
        body = typ + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    head = struct.pack(">IIBBBBB", w, h, 8, 6 if channels == 4 else 2, 0, 0, 0)
    path.write_bytes(
        PNG_SIG
        + chunk(b"IHDR", head)
        + chunk(b"sRGB", b"\0")  # SVG hex colours are sRGB; Play and Apple both ask for it
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )
    return True


def has_painted_corner(path: Path) -> bool:
    """True when the top-left pixel is not fully transparent.

    A rounded tile must leave it empty. Every PNG filter stores that pixel raw,
    so it can be read without unfiltering. Bit layouts other than 8-bit RGB(A)
    are not judged.
    """
    d = path.read_bytes()
    if d[24] != 8 or d[25] not in (2, 6):
        return False
    if d[25] == 2:
        return True
    i = 8
    while i + 12 <= len(d) and d[i + 4 : i + 8] != b"IDAT":
        i += 12 + struct.unpack(">I", d[i : i + 4])[0]
    return zlib.decompressobj().decompress(d[i + 8 :], 5)[4:5] != b"\0"


def write_ico(pngs: list[tuple[int, bytes]], out: Path) -> None:
    """ICO container with PNG-compressed entries (supported since Vista)."""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    entries, blobs = b"", b""
    offset = 6 + 16 * len(pngs)
    for size, data in pngs:
        entries += struct.pack(
            "<BBBBHHII",
            0 if size >= 256 else size,
            0 if size >= 256 else size,
            0,
            0,
            1,
            32,
            len(data),
            offset,
        )
        blobs += data
        offset += len(data)
    out.write_bytes(header + entries + blobs)


def check_ico(path: Path, expected: int) -> bool:
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if len(data) < 6 or struct.unpack("<HHH", data[:6]) != (0, 1, expected):
        return False
    for i in range(expected):
        length, off = struct.unpack("<II", data[6 + 16 * i + 8 : 6 + 16 * i + 16])
        if data[off : off + 8] != b"\x89PNG\r\n\x1a\n" or off + length > len(data):
            return False
    return True


UNSAFE_PATTERNS = (
    "<!doctype",
    "<!entity",
    "<script",
    "javascript:",
    "<foreignobject",
    "<image",
    "url(",
    "data:",
    "http://",
    "https://",
)


def load_master(path: Path):
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"cannot read master SVG: {exc}"
    # Security preflight: only house-subset masters are rendered. Renderers are
    # an attack surface; refuse active/external content outright.
    lowered = re.sub(r'xmlns(?::[a-z]+)?="[^"]*"', "", text.lower())
    for pat in UNSAFE_PATTERNS:
        if pat in lowered:
            return None, (
                f"master contains banned content ({pat!r}) — this exporter "
                "only accepts icon-draw house-subset SVGs; run check_svg.py"
            )
    ET.register_namespace("", SVG_NS)
    try:
        tree = ET.ElementTree(ET.fromstring(text))  # noqa: S314 - parses a local file the caller supplies; defusedxml would add a runtime dependency a skill must not have
    except ET.ParseError as exc:
        return None, f"cannot parse master SVG: {exc}"
    root = tree.getroot()
    if (root.get("viewBox") or "").split() != ["0", "0", "1024", "1024"]:
        return (
            None,
            f'master viewBox must be "0 0 1024 1024" (found {root.get("viewBox")!r}) — run icon-draw/check_svg.py first',
        )
    return tree, None


def find_background(root: ET.Element) -> ET.Element | None:
    """The generated squircle <path id="bg">, or a legacy full-canvas <rect>."""
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if (tag == "path" and el.get("id") == "bg") or (
            tag == "rect" and el.get("width") == "1024"
        ):
            return el
    return None


def background_fill(root: ET.Element) -> str:
    bg = find_background(root)
    return (bg.get("fill") if bg is not None else None) or "#2A2A2E"


def is_rounded(root: ET.Element) -> bool:
    bg = find_background(root)
    if bg is None:
        return False
    if bg.tag.endswith("path"):
        return re.search(r"[acqs]", bg.get("d") or "", re.I) is not None
    return (bg.get("rx") or "0") not in ("0", "0.0")


def square_variant(tree: ET.ElementTree, dest: Path) -> str | None:
    """Copy of the master with the rounded background replaced by a full square.

    Platform-masked targets (App Store, apple-touch-icon, Play, maskable PWA)
    apply their own corner mask; feeding them pre-rounded art double-masks it.
    """
    t = copy.deepcopy(tree)
    root = t.getroot()
    bg = find_background(root)
    if bg is None:
        return (
            'master has no background <path id="bg"> or full-canvas <rect> '
            "— not an icon-draw master"
        )
    fill = background_fill(root)
    bg.tag = f"{{{SVG_NS}}}rect"
    bg.attrib.clear()
    for k, v in (("id", "bg"), ("width", "1024"), ("height", "1024"), ("fill", fill)):
        bg.set(k, v)
    root.set("width", "1024")
    root.set("height", "1024")
    t.write(dest, encoding="utf-8", xml_declaration=False)
    return None


def placed_variant(
    tree: ET.ElementTree, dest: Path, w: int, h: int, transform: str, field: str | None
) -> None:
    """The master drawn inside a w x h canvas, over a flat field or nothing."""
    size = {"viewBox": f"0 0 {w} {h}", "width": str(w), "height": str(h)}
    canvas = ET.Element(f"{{{SVG_NS}}}svg", size)
    if field:
        box = {"width": str(w), "height": str(h), "fill": field}
        ET.SubElement(canvas, f"{{{SVG_NS}}}rect", box)
    g = ET.SubElement(canvas, f"{{{SVG_NS}}}g", {"transform": transform})
    g.extend(copy.deepcopy(child) for child in tree.getroot())
    ET.ElementTree(canvas).write(dest, encoding="utf-8", xml_declaration=False)


def selfcheck() -> int:
    """PNG chunk surgery must drop metadata and keep everything that renders; the
    derived SVGs must take their colour from the background, not from the glyph."""

    def chunk(typ: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + typ
            + payload
            + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)
        )

    png = (
        PNG_SIG
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
        + chunk(b"sRGB", b"\x00")
        + chunk(b"gAMA", struct.pack(">I", 45455))
        + chunk(b"eXIf", b"MM\x00*deadbeef")
        + chunk(b"tEXt", b"Software\x00qlmanage")
        + chunk(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00<x:xmpmeta/>")
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff\xff"))
        + chunk(b"IEND", b"")
    )
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "t.png"
        f.write_bytes(png)
        before = STRIPPED[1]
        removed = strip_png_metadata(f)
        got = f.read_bytes()
        assert removed > 0 and STRIPPED[1] == before + removed
        for gone in (b"eXIf", b"tEXt", b"iTXt", b"adobe.xmp", b"qlmanage"):
            assert gone not in got, gone
        for kept in (PNG_SIG, b"IHDR", b"sRGB", b"gAMA", b"IDAT", b"IEND"):
            assert kept in got, kept
        assert png_size(f) == (1, 1)  # pixels untouched
        assert strip_png_metadata(f) == 0  # idempotent
        f.write_bytes(png[:20])  # truncated
        assert strip_png_metadata(f) == 0 and f.read_bytes() == png[:20]

        svg = Path(td) / "m.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg">\n  <!-- note -->\n'
            '  <metadata><rdf/></metadata>\n  <rect width="1"/>\n</svg>\n'
        )
        dest = Path(td) / "out.svg"
        clean_svg_copy(svg, dest)
        t = dest.read_text()
        assert "<!--" not in t and "metadata" not in t and "<rect" in t, t

        # the glyph is a <rect> at the top level: it must not be taken for the background
        master = ET.ElementTree(
            ET.fromstring(  # noqa: S314 - parses the literal below, not outside input
                f'<svg xmlns="{SVG_NS}" viewBox="0 0 1024 1024"><path id="bg" d="M9 0a9 9 0 0 1 9 9" '
                'fill="#26262B"/><rect x="9" width="5" height="5" fill="#E8E8EA"/></svg>'
            )
        )
        assert background_fill(master.getroot()) == "#26262B" and is_rounded(master.getroot())
        assert square_variant(master, dest) is None
        square = ET.parse(dest).getroot()  # noqa: S314 - reads back the file written above
        assert square[0].get("width") == "1024" and square[0].get("fill") == "#26262B"
        assert not is_rounded(square) and square[1].get("fill") == "#E8E8EA"

        # store PNGs: transparency is composited on the background, layout is exact
        px = b"".join(bytes(v) for v in ((9, 9, 9, 0), (232, 232, 234, 255)))
        rgba = (
            PNG_SIG
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0))
            + chunk(
                b"IDAT",
                zlib.compress(
                    b"\1" + px[:4] + bytes((px[i] - px[i - 4]) & 255 for i in range(4, 8))
                ),
            )
            + chunk(b"IEND", b"")
        )
        for channels, ctype in ((3, 2), (4, 6)):
            f.write_bytes(rgba)
            assert not has_painted_corner(f)
            assert make_opaque(f, "#26262B", channels) and f.read_bytes()[25] == ctype
            got = read_png(f)
            assert got is not None and got[:3] == (2, 1, channels), got
            assert bytes(got[3][:3]) == bytes((38, 38, 43)), got
            assert bytes(got[3][channels : channels + 3]) == bytes((232, 232, 234)), got
            assert has_painted_corner(f)
    print("selfcheck OK")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "master", type=Path, nargs="?", help="approved master SVG (icon-design/icon.svg)"
    )
    ap.add_argument("--out", type=Path, default=Path("icon-design/export"))
    ap.add_argument(
        "--targets", default="all", help="comma list of web,apple,android,github (default: all)"
    )
    ap.add_argument("--name", default="icon", help="basename for icon.svg/iconset/icns")
    ap.add_argument(
        "--selfcheck", action="store_true", help="run the built-in metadata-strip checks and exit"
    )
    ap.add_argument("--force", action="store_true", help="allow overwriting existing files")
    args = ap.parse_args()

    if args.selfcheck:
        return selfcheck()
    if args.master is None:
        return fail("MASTER.svg is required (or pass --selfcheck)", 2)
    if not args.master.is_file():
        return fail(f"no such file: {args.master} — approve a master via icon-critique first")
    targets = (
        ALL_TARGETS
        if args.targets == "all"
        else tuple(t.strip() for t in args.targets.split(",") if t.strip())
    )
    bad = [t for t in targets if t not in ALL_TARGETS]
    if bad or not targets:
        return fail(f"unknown target(s) {bad or repr(args.targets)}; valid: {ALL_TARGETS}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.name):
        return fail(f"--name must be a plain file name (letters, digits, . _ -), got {args.name!r}")
    if args.out.exists() and not args.out.is_dir():
        return fail(f"--out {args.out} exists and is not a directory")

    tree, err = load_master(args.master)
    if err:
        return fail(err)

    found = detect()
    if found is None:
        print("ERROR: no SVG renderer found. Install one of:", file=sys.stderr)
        for tool, hint in INSTALL_HINTS:
            print(f"  {tool:13s} {hint}", file=sys.stderr)
        return 2
    tool, render = found

    out = args.out
    # Build the render plan: (relpath, source_kind, w, h)
    plan: list[tuple[str, str, int, int]] = []
    if "web" in targets:
        plan += [
            ("apple-touch-icon.png", "square", 180, 180),
            ("icon-192.png", "rounded", 192, 192),
            ("icon-512.png", "rounded", 512, 512),
            ("icon-mask-512.png", "square", 512, 512),
        ]
    if "apple" in targets:
        plan += [("appstore-1024.png", "square", 1024, 1024)]
        plan += [(f"{args.name}.iconset/{fn}", "mac", s, s) for fn, s in ICONSET]
    if "android" in targets:
        plan += [("play-store-512.png", "square", 512, 512)]
    if "github" in targets:
        # avatar from the square variant: GitHub masks avatars itself
        plan += [
            ("social-preview-1280x640.png", "social", 1280, 640),
            ("avatar-512.png", "square", 512, 512),
        ]

    text_outputs = []
    if "web" in targets:
        text_outputs = [
            ("favicon.ico", None),
            (f"{args.name}.svg", None),
            ("snippet.html", SNIPPET_HTML.format(name=args.name)),
            ("manifest.webmanifest", MANIFEST),
        ]
    makes_icns = "apple" in targets and sys.platform == "darwin" and shutil.which("iconutil")

    # Overwrite guard: check every planned path up front.
    planned = [out / rel for rel, *_ in plan] + [out / rel for rel, _ in text_outputs]
    if makes_icns:
        planned.append(out / f"{args.name}.icns")
    existing = [p for p in planned if p.exists()]
    if existing and not args.force:
        print(
            "ERROR: refusing to overwrite existing files (pass --force to allow):", file=sys.stderr
        )
        for p in existing:
            print(f"  {p}", file=sys.stderr)
        return 3

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        sources = {"rounded": args.master}
        sq = Path(td) / "square.svg"
        err = square_variant(tree, sq)
        if err:
            return fail(err)
        sources["square"] = sq
        if "github" in targets:
            # 1280x640 banner: dark field, the 512 px icon centred
            so = Path(td) / "social.svg"
            field = background_fill(tree.getroot())
            placed_variant(tree, so, 1280, 640, "translate(384,64) scale(0.5)", field)
            sources["social"] = so
        if "apple" in targets:
            # macOS 11-15 draw an .icns as it is, and app icons there fill 824 of
            # 1024 px; a full-bleed tile looks ~24% too big. macOS 26 re-fits both.
            mac = Path(td) / "mac.svg"
            placed_variant(tree, mac, 1024, 1024, "translate(100,100) scale(0.8046875)", None)
            sources["mac"] = mac
        rounded = is_rounded(tree.getroot())

        failures = 0
        for rel, kind, w, h in plan:
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not render(sources[kind], w, h, dest):
                print(f"ERROR: render failed: {rel}", file=sys.stderr)
                failures += 1
                continue
            dims = png_size(dest)
            if dims != (w, h):
                print(f"ERROR: {rel} is {dims}, expected {(w, h)}", file=sys.stderr)
                failures += 1
                continue
            if (kind == "mac" or (kind == "rounded" and rounded)) and has_painted_corner(dest):
                print(f"ERROR: {rel}: {CORNER_ERROR}", file=sys.stderr)
                failures += 1
                continue
            if rel in STORE_CHANNELS and not make_opaque(
                dest, background_fill(tree.getroot()), STORE_CHANNELS[rel]
            ):
                print(f"ERROR: {rel}: cannot normalise this PNG layout", file=sys.stderr)
                failures += 1
                continue
            print(f"WROTE {dest} ({w}x{h})")

        if "web" in targets and not failures:
            ico_parts = []
            for s in ICO_SIZES:
                p = Path(td) / f"fav-{s}.png"
                if not render(sources["rounded"], s, s, p) or png_size(p) != (s, s):
                    print(f"ERROR: favicon source render failed at {s}px", file=sys.stderr)
                    failures += 1
                    break
                if rounded and has_painted_corner(p):
                    print(f"ERROR: favicon.ico at {s}px: {CORNER_ERROR}", file=sys.stderr)
                    failures += 1
                    break
                ico_parts.append((s, p.read_bytes()))
            if len(ico_parts) == len(ICO_SIZES):
                ico = out / "favicon.ico"
                write_ico(ico_parts, ico)
                if not check_ico(ico, len(ICO_SIZES)):
                    print("ERROR: favicon.ico failed structural validation", file=sys.stderr)
                    failures += 1
                else:
                    print(f"WROTE {ico} (sizes {'/'.join(map(str, ICO_SIZES))})")
            clean_svg_copy(args.master, out / f"{args.name}.svg")
            print(f"WROTE {out / (args.name + '.svg')} (master copy, comments stripped)")
            for rel, content in text_outputs[2:]:
                (out / rel).write_text(content, encoding="utf-8")
                print(f"WROTE {out / rel}")

    if "apple" in targets and not failures:
        iconset = out / f"{args.name}.iconset"
        if makes_icns:
            icns = out / f"{args.name}.icns"
            if run(["iconutil", "-c", "icns", str(iconset), "-o", str(icns)]) and icns.is_file():
                print(f"WROTE {icns}")
            else:
                print(
                    "WARN: iconutil failed — .iconset left for manual conversion", file=sys.stderr
                )
        else:
            print(
                f"note: not macOS or no iconutil — convert {iconset} with "
                f"`iconutil -c icns {iconset.name}` on a Mac",
                file=sys.stderr,
            )

    if failures:
        print(f"FAIL: {failures} asset(s) failed (renderer: {tool})")
        return 1
    if STRIPPED[0]:
        print(
            f"STRIPPED metadata from {STRIPPED[0]} PNG(s) ({STRIPPED[1]} bytes: "
            f"{'/'.join(c.decode() for c in sorted(PNG_META_CHUNKS))} chunks)"
        )
    print(f"OK: export complete in {out} (renderer: {tool})")
    if tool == "sips":
        print(
            "note: rendered via the built-in macOS fallback — install librsvg "
            "(brew install librsvg) and re-run for production-grade rasters",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
