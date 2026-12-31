#!/usr/bin/env python3
"""Compose the six Xianyu square cards into one review overview (requires Pillow)."""
from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover
    raise SystemExit("生成总览图需要 Pillow；六张单图不依赖 Pillow。") from exc

BASE = Path(__file__).resolve().parent.parent
IMAGES = BASE / "images"
OUTPUT = BASE / "00_效果图总览.png"


def font(name: str, size: int) -> ImageFont.ImageFont:
    path = Path(r"C:\Windows\Fonts") / name
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def main() -> None:
    files = sorted(IMAGES.glob("[0-9][0-9]_*.png"))
    if len(files) != 6:
        raise SystemExit(f"期望 6 张卡片，实际 {len(files)} 张")
    margin, gap_x, gap_y, thumb, top = 36, 20, 20, 360, 124
    width = margin * 2 + thumb * 3 + gap_x * 2
    height = top + thumb * 2 + gap_y + margin
    board = Image.new("RGB", (width, height), "#0B2233")
    draw = ImageDraw.Draw(board)
    draw.text((margin, 38), "需求雷达 · 闲鱼商品图总览", font=font("msyhbd.ttc", 36), fill="#F7F2E7")
    right = "6 张  ·  1080 × 1080  ·  1:1"
    right_font = font("msyh.ttc", 23)
    box = draw.textbbox((0, 0), right, font=right_font)
    draw.text((width - margin - (box[2] - box[0]), 49), right, font=right_font, fill="#8FEBCB")
    draw.line((margin, 98, width - margin, 98), fill="#2B5060", width=1)
    for index, path in enumerate(files):
        with Image.open(path) as source:
            image = source.convert("RGB").resize((thumb, thumb), Image.Resampling.LANCZOS)
        x = margin + (index % 3) * (thumb + gap_x)
        y = top + (index // 3) * (thumb + gap_y)
        board.paste(image, (x, y))
        draw.rectangle((x - 1, y - 1, x + thumb, y + thumb), outline="#31566A", width=1)
    board.save(OUTPUT, optimize=True)
    print(f"overview {OUTPUT.name}: {width}×{height}, {OUTPUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
