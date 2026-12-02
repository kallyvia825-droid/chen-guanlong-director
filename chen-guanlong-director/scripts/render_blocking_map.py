"""Render a top-down blocking map from a JSON layout."""

import argparse
import json
import math
import os
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PAPER = "#f6f7f2"
GROUND = "#edf1eb"
INK = "#182925"
MUTED = "#4a5d55"
COLORS = {
    "a": "#a83e37",
    "b": "#16665c",
    "c": "#64468d",
    "camera": "#235e9f",
    "background": "#984700",
    "tape": "#82681b",
    "neutral": MUTED,
}


def find_font(path, text):
    if path:
        return path
    windows = Path(os.environ.get("WINDIR", "C:/Windows"))
    candidates = (
        windows / "Fonts/msyh.ttc",
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    if re.search(r"[\u3400-\u9fff]", text):
        raise ValueError("Pass --font with a font containing Chinese glyphs.")
    return "DejaVuSans.ttf"


def dashed_line(draw, start, end, color, width, dash=13, gap=8):
    distance = math.hypot(end[0] - start[0], end[1] - start[1])
    for offset in range(0, math.ceil(distance), dash + gap):
        interval = (offset, min(distance, offset + dash))
        points = [
            tuple(a + (b - a) * step / distance for a, b in zip(start, end))
            for step in interval
        ]
        draw.line(points, fill=color, width=width)


def arrow(draw, start, end, color, size):
    heading = math.atan2(end[1] - start[1], end[0] - start[0])
    corners = [
        (end[0] - size * math.cos(heading + angle),
         end[1] - size * math.sin(heading + angle))
        for angle in (-0.48, 0.48)
    ]
    draw.polygon([tuple(end), *corners], fill=color)


def render(layout, font_path):
    image = Image.new("RGB", (1120, 760), PAPER)
    draw = ImageDraw.Draw(image)
    fonts = {size: ImageFont.truetype(font_path, size) for size in (18, 20, 23, 37)}

    def pin(point, color, radius, filled=True):
        x, y = point
        draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                     fill=color if filled else PAPER,
                     outline=PAPER if filled else color, width=3)

    def label(point, value, color=INK, size=20):
        draw.text(tuple(point), value, font=fonts[size], fill=color)

    label((36, 17), layout["title"], size=37)
    label((38, 70), layout["subtitle"], MUTED, 18)
    draw.rectangle((34, 109, 1086, 633), fill=GROUND, outline="#d2ddd4")

    for area in layout.get("areas", []):
        draw.rectangle(tuple(area["box"]), fill="#dce5de", outline="#b9c9bd", width=2)
    for item in layout.get("lines", []):
        color = COLORS[item["role"]]
        points = item["points"]
        width = item.get("width", 3)
        if item.get("dashed"):
            for start, end in zip(points, points[1:]):
                dashed_line(draw, start, end, color, width)
        else:
            draw.line([tuple(p) for p in points], fill=color, width=width)
        if item.get("arrow"):
            arrow(draw, points[-2], points[-1], color, 13)
        if item.get("endpoints"):
            for point in (points[0], points[-1]):
                pin(point, color, 6)

    for item in layout.get("routes", []):
        color = COLORS[item["role"]]
        points = [tuple(point) for point in item["points"]]
        if len(points) < 2:
            raise ValueError("Each route needs a start and an end.")
        draw.line(points, fill=PAPER, width=11, joint="curve")
        draw.line(points, fill=color, width=5, joint="curve")
        arrow(draw, points[-2], points[-1], color, 17)
        pin(points[0], color, 8, filled=False)
        if item.get("stop"):
            pin(points[-1], color, 9)

    for item in layout.get("pins", []):
        pin(item["point"], COLORS[item["role"]], item.get("radius", 10))
    for item in layout.get("labels", []):
        label(item["point"], item["text"], COLORS[item.get("role", "neutral")],
              item.get("size", 20))

    label((38, 653), "空心圆 起点   ·   箭头 行进方向   ·   实心点 站位或停点", MUTED, 18)
    label((38, 692), layout["note"], INK, 20)
    return image


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("layout", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--font", help="Path to a TrueType or OpenType font")
    args = cli.parse_args()
    text = args.layout.read_text(encoding="utf-8-sig")
    image = render(json.loads(text), find_font(args.font, text))
    with args.output.open("xb") as target:
        image.save(target, "PNG", optimize=True)


if __name__ == "__main__":
    main()
