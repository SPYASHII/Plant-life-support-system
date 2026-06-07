
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
SIZES = (16, 32, 48, 64, 128, 256)

BG = (17, 25, 22)
ACCENT = (34, 197, 94)
ACCENT_DIM = (21, 128, 61)
RING = (30, 58, 47)

def _draw_leaf(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: tuple[int, ...]) -> None:
    w, h = size, int(size * 1.35)
    left = cx - w // 2
    top = cy - h // 2
    draw.ellipse([left, top, left + w, top + h], fill=color)
    stem_w = max(2, size // 10)
    draw.rectangle(
        [cx - stem_w // 2, cy + h // 4, cx + stem_w // 2, cy + h // 2 + stem_w],
        fill=ACCENT_DIM,
    )
    vein = max(1, size // 16)
    draw.line([cx, top + h // 6, cx, cy + h // 3], fill=(255, 255, 255, 40), width=vein)

def _draw_chip(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int) -> None:
    w, h = int(size * 0.55), int(size * 0.38)
    left, top = cx - w // 2, cy - h // 2
    right, bottom = cx + w // 2, cy + h // 2
    radius = max(2, size // 12)
    draw.rounded_rectangle([left, top, right, bottom], radius=radius, fill=ACCENT_DIM, outline=ACCENT, width=max(1, size // 32))
    pin_len = max(1, size // 10)
    pin_w = max(1, size // 20)
    for i in range(3):
        px = left + (i + 1) * w // 4
        draw.rectangle([px - pin_w, top - pin_len, px + pin_w, top], fill=ACCENT)
        draw.rectangle([px - pin_w, bottom, px + pin_w, bottom + pin_len], fill=ACCENT)
    dot = max(2, size // 14)
    draw.ellipse([cx - dot, cy - dot, cx + dot, cy + dot], fill=ACCENT)

def _base_canvas(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = max(1, size // 10)
    radius = max(2, size // 5)
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=BG + (255,),
        outline=RING + (255,),
        width=max(1, size // 32),
    )
    return img

def render_server(size: int) -> Image.Image:
    img = _base_canvas(size)
    draw = ImageDraw.Draw(img)
    _draw_leaf(draw, size // 2, size // 2 - size // 16, int(size * 0.38), ACCENT)
    return img

def render_emulator(size: int) -> Image.Image:
    img = _base_canvas(size)
    draw = ImageDraw.Draw(img)
    _draw_leaf(draw, size // 2, size // 2 - size // 5, int(size * 0.28), ACCENT)
    _draw_chip(draw, size // 2, size * 3 // 4 - size // 16, size)
    return img

def save_ico(images: dict[int, Image.Image], path: Path) -> None:
    ordered = [images[s].convert("RGBA") for s in SIZES]
    ordered[-1].save(path, format="ICO", sizes=[(s, s) for s in SIZES], append_images=ordered[:-1])
    print(f"Wrote {path}")

def main() -> None:
    server_imgs = {s: render_server(s) for s in SIZES}
    emulator_imgs = {s: render_emulator(s) for s in SIZES}
    save_ico(server_imgs, ROOT / "server.ico")
    save_ico(emulator_imgs, ROOT / "emulator.ico")

if __name__ == "__main__":
    main()
