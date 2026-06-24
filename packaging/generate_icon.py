"""Regenerates icon.ico from icon.svg. Run this after editing the SVG.

Requires `pip install cairosvg pillow` -- these are build-time tools only,
not runtime dependencies, so they're intentionally not in requirements.txt.
"""

import io
from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent

png_bytes = cairosvg.svg2png(url=str(ROOT / "icon.svg"), output_width=256, output_height=256)
img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
img.save(ROOT / "icon.ico", format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(f"Wrote {ROOT / 'icon.ico'}")

# Also a flat PNG for embedding in the PDF user guide (generate_guide.py).
png_path = Path(__file__).resolve().parent / "icon_256.png"
img.save(png_path)
print(f"Wrote {png_path}")
