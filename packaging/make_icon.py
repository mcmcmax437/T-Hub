"""Builds the app icon from the T-Hub logo (packaging/logo.png) → tgvc/gui/icon.png and packaging/icon.ico.

The logo has a white background around a dark rounded square. The square is found automatically,
cropped, and given a smooth transparent rounded corner mask, so the icon has no white fringe.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "packaging" / "logo.png"
SIZE = 1024
RADIUS = 0.235  # corner radius relative to the side, matches the logo


def dark_bbox(img: Image.Image) -> tuple[int, int, int, int]:
    """Bounding box of the dark square (pixels clearly darker than the white background)."""
    gray = img.convert("L").point(lambda v: 255 if v < 128 else 0)
    box = gray.getbbox()
    if not box:
        raise SystemExit("logo.png: dark square not found")
    return box


def build() -> Image.Image:
    img = Image.open(SRC).convert("RGB")
    left, top, right, bottom = dark_bbox(img)
    side = max(right - left, bottom - top)
    cx, cy = (left + right) / 2, (top + bottom) / 2
    inset = side * 0.006  # cut off the anti-aliased edge blended with white
    box = (round(cx - side / 2 + inset), round(cy - side / 2 + inset),
           round(cx + side / 2 - inset), round(cy + side / 2 - inset))
    square = img.crop(box).resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA")

    # smooth rounded mask: draw 4x larger, then downscale
    big = SIZE * 4
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * RADIUS), fill=255)
    square.putalpha(mask.resize((SIZE, SIZE), Image.LANCZOS))

    # small transparent margin, like other desktop icons
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    inner = int(SIZE * 0.94)
    canvas.paste(square.resize((inner, inner), Image.LANCZOS), ((SIZE - inner) // 2,) * 2)
    return canvas


def main() -> None:
    icon = build()
    icon.resize((512, 512), Image.LANCZOS).save(ROOT / "tgvc" / "gui" / "icon.png")
    icon.save(ROOT / "packaging" / "icon.ico",
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icon.png and icon.ico updated")


if __name__ == "__main__":
    main()
