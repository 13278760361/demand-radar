#!/usr/bin/env python3
"""Compose the six rendered cards into a single review overview (requires Pillow)."""
from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover - helper only
    raise SystemExit("生成总览图需要 Pillow；六张单图不依赖 Pillow。") from exc

BASE = Path(__file__).resolve().parent.parent
IMAGES = BASE / "images"
OUTPUT = BASE / "00_效果图总览.png"


def font(name: str, size: int) -> ImageFont.ImageFont:
    path = Path(r"C:\Windows\Fonts") / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def main() -> None:
    files = sorted(IMAGES.glob("[0-9][0-9]_*.png"))
    if len(files) != 6:
        raise SystemExit(f"期望 6 张卡片，实际 {len(files)} 张")
    margin, gap_x, gap_y, thumb_w, thumb_h, top = 36, 20, 20, 360, 480, 128
    width = margin * 2 + thumb_w * 3 + gap_x * 2
    height = top + thumb_h * 2 + gap_y + margin
    board = Image.new("RGB", (width, height), "#0B2233")
    draw = ImageDraw.Draw(board)
    draw.text((margin, 40), "需求雷达 · 小红书配图总览", font=font("msyhbd.ttc", 36), fill="#F7F2E7")
    right = "6 张  ·  1080 × 1440  ·  3:4"
    right_font = font("msyh.ttc", 23)
    box = draw.textbbox((0, 0), right, font=right_font)
    draw.text((width - margin - (box[2] - box[0]), 51), right, font=right_font, fill="#8FEBCB")
    draw.line((margin, 101, width - margin, 101), fill="#2B5060", width=1)
    for index, path in enumerate(files):
        with Image.open(path) as source:
            image = source.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        x = margin + (index % 3) * (thumb_w + gap_x)
        y = top + (index // 3) * (thumb_h + gap_y)
        board.paste(image, (x, y))
        draw.rounded_rectangle((x - 1, y - 1, x + thumb_w, y + thumb_h), radius=10, outline="#234457", width=1)
    board.save(OUTPUT, optimize=True)
    print(f"overview {OUTPUT.name}: {width}×{height}, {OUTPUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
