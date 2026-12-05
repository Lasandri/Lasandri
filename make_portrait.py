import argparse
import html
import re
from pathlib import Path

from PIL import Image, ImageOps

# dark -> light ramp: dense characters = more ink
RAMP = " .:-=+*#%@"

BOX_W = 372     # usable width inside VISUAL.MAP panel
BOX_H = 236     # usable height for the portrait
TOP_Y = 132     # top of the portrait area
CENTER_X = 252

# Matches the old placeholder block: from the ramp comment up to the divider line above the caption
PORTRAIT_BLOCK = re.compile(r'<!-- Dot-matrix ramp -->.*?(?=<line x1="56" y1="382")', re.S)
ASCII_GRADIENT = re.compile(r'<linearGradient id="ascii"[^>]*>')
ASCII_GRADIENT_NEW = (
    '<linearGradient id="ascii" gradientUnits="userSpaceOnUse" '
    'x1="100" y1="130" x2="400" y2="370">'
)


def to_lines(img, cols, invert, cut):
    gray = ImageOps.grayscale(img)
    w, h = gray.size
    rows = max(1, round(cols * (h / w) * 0.5))  # monospace characters are about twice as tall as wide
    small = gray.resize((cols, rows), Image.LANCZOS)
    small = ImageOps.autocontrast(small, cutoff=1)
    px = small.load()
    n = len(RAMP) - 1

    lines = []
    for y in range(rows):
        row = []
        for x in range(cols):
            b = px[x, y] / 255
            if b > cut:
                row.append(" ")  # blank out the white wall
                continue
            density = (1 - b) if invert else b
            row.append(RAMP[round(density * n)])
        lines.append("".join(row))
    return lines


def to_fragment(lines, theme):
    cols = max(len(l) for l in lines)
    rows = len(lines)
    fs = min(BOX_W / (cols * 0.6), BOX_H / (rows * 1.05))
    step = fs * 1.05

    out = [
        f"<!-- PORTRAIT ({theme}) {cols}x{rows} -->",
        f'<g font-size="{fs:.2f}" fill="url(#ascii)" text-anchor="middle">',
    ]
    for i, line in enumerate(lines):
        y = TOP_Y + step * (i + 1)
        delay = i * 0.03
        out.append(
            f'  <text x="{CENTER_X}" y="{y:.1f}" xml:space="preserve" opacity="0">'
            f'{html.escape(line)}'
            f'<animate attributeName="opacity" values="0;1" dur="0.35s" '
            f'begin="{delay:.2f}s" fill="freeze"/></text>'
        )
    out.append("</g>")
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser(description="Turn a photo into an SVG character portrait")
    p.add_argument("image", help="path to your photo")
    p.add_argument("--cols", type=int, default=64, help="character columns (default 64)")
    p.add_argument("--crop", default="0.26,0.24,0.72,1.0",
                   help="left,top,right,bottom as fractions (default suits your photo)")
    p.add_argument("--cut", type=float, default=0.9,
                   help="brightness above which pixels become blank, 0-1 (default 0.9 removes the white wall)")
    p.add_argument("--dark", default="dark.svg")
    p.add_argument("--light", default="light.svg")
    a = p.parse_args()

    img = Image.open(a.image).convert("RGB")
    W, H = img.size
    l, t, r, b = (float(v) for v in a.crop.split(","))
    img = img.crop((int(l * W), int(t * H), int(r * W), int(b * H)))

    for path, theme, invert in ((a.dark, "dark", False), (a.light, "light", True)):
        lines = to_lines(img, a.cols, invert, a.cut)
        fragment = to_fragment(lines, theme)

        svg = Path(path).read_text(encoding="utf-8")
        svg, n_block = PORTRAIT_BLOCK.subn(lambda m: fragment + "\n    ", svg, count=1)
        if n_block == 0:
            raise SystemExit(f"Portrait placeholder not found in {path}. Use the dark.svg/light.svg from the last reply.")
        svg, _ = ASCII_GRADIENT.subn(ASCII_GRADIENT_NEW, svg, count=1)
        Path(path).write_text(svg, encoding="utf-8")
        print(f"Updated {path} ({a.cols} columns, {theme} theme)")


if __name__ == "__main__":
    main()