"""Generate simplified 1995 RUB banknotes and 1992-93 coins for casual mobile game use."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "Sprites" / "MoneyIcons" / "Russian1995"

BILL_W, BILL_H = 480, 240
COIN_SIZES = {1: 128, 5: 140, 10: 152, 20: 164, 50: 176, 100: 188}

OUTLINE = (35, 35, 45, 255)
SHADOW = (0, 0, 0, 60)


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def rounded_rect(draw: ImageDraw.ImageDraw, box, radius, fill, outline=None, width=4):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_bill_base(draw, palette):
    rounded_rect(draw, (8, 8, BILL_W - 8, BILL_H - 8), 18, palette["bg"], OUTLINE, 5)
    rounded_rect(draw, (18, 18, BILL_W - 18, BILL_H - 18), 14, palette["panel"], palette["accent"], 3)
    for i in range(0, BILL_W, 28):
        draw.line((i, 24, i + 14, BILL_H - 24), fill=palette["pattern"], width=2)
    draw.ellipse((BILL_W - 92, 28, BILL_W - 36, 84), fill=palette["seal"], outline=OUTLINE, width=3)
    draw.ellipse((BILL_W - 82, 38, BILL_W - 46, 74), outline=OUTLINE, width=2)


def draw_denomination(draw, text, palette):
    font_big = load_font(54)
    font_small = load_font(22)
    draw.text((28, 24), text, font=font_big, fill=palette["number"])
    draw.text((28, 86), "РУБЛЕЙ", font=font_small, fill=palette["number"])
    draw.text((BILL_W - 130, BILL_H - 42), "БИЛЕТ БАНКА РОССИИ", font=load_font(14, False), fill=palette["number"])
    draw.text((BILL_W - 130, BILL_H - 24), "1995", font=load_font(16, False), fill=palette["number"])


def draw_ship(draw, x, y, scale, color):
    w, h = 70 * scale, 38 * scale
    draw.polygon(
        [(x, y + h * 0.55), (x + w * 0.15, y + h), (x + w * 0.85, y + h), (x + w, y + h * 0.55), (x + w * 0.78, y + h * 0.35), (x + w * 0.22, y + h * 0.35)],
        fill=color,
        outline=OUTLINE,
        width=3,
    )
    draw.line((x + w * 0.5, y, x + w * 0.5, y + h * 0.4), fill=OUTLINE, width=3)
    draw.polygon([(x + w * 0.5, y + h * 0.15), (x + w * 0.72, y + h * 0.42), (x + w * 0.28, y + h * 0.42)], fill=(245, 245, 250, 255), outline=OUTLINE, width=2)


def draw_column_with_ship(draw, cx, cy, palette):
    draw.rectangle((cx - 10, cy - 40, cx + 10, cy + 50), fill=palette["monument"], outline=OUTLINE, width=3)
    draw.polygon([(cx - 18, cy - 40), (cx + 18, cy - 40), (cx + 12, cy - 58), (cx - 12, cy - 58)], fill=palette["accent"], outline=OUTLINE, width=2)
    draw_ship(draw, cx - 55, cy - 18, 0.9, palette["accent"])


def draw_twin_rocks(draw, cx, cy, palette):
    for dx, height in [(-34, 42), (18, 34)]:
        draw.polygon([(cx + dx, cy + 20), (cx + dx + 18, cy - height), (cx + dx + 36, cy + 20)], fill=palette["monument"], outline=OUTLINE, width=3)
    draw.rectangle((cx - 50, cy + 18, cx + 70, cy + 28), fill=palette["accent"], outline=OUTLINE, width=2)


def draw_millennium_monument(draw, cx, cy, palette):
    draw.ellipse((cx - 34, cy - 8, cx + 34, cy + 36), fill=palette["monument"], outline=OUTLINE, width=3)
    draw.polygon([(cx, cy - 48), (cx - 8, cy - 18), (cx + 8, cy - 18)], fill=palette["accent"], outline=OUTLINE, width=2)
    draw.rectangle((cx - 44, cy - 62, cx + 44, cy - 48), fill=(230, 230, 235, 255), outline=OUTLINE, width=2)
    for i in range(-30, 31, 15):
        draw.line((cx + i, cy - 62, cx + i, cy - 48), fill=OUTLINE, width=1)


def draw_kremlin_wall(draw, cx, cy, palette):
    for i in range(5):
        x = cx - 70 + i * 35
        draw.rectangle((x, cy - 10, x + 24, cy + 34), fill=palette["monument"], outline=OUTLINE, width=2)
        draw.rectangle((x + 4, cy - 18, x + 20, cy - 8), fill=palette["accent"], outline=OUTLINE, width=2)


def draw_bridge(draw, cx, cy, palette):
    draw.arc((cx - 80, cy - 10, cx + 80, cy + 50), 200, 340, fill=OUTLINE, width=5)
    draw.line((cx - 80, cy + 18, cx + 80, cy + 18), fill=palette["monument"], width=8)
    for x in range(cx - 70, cx + 71, 35):
        draw.line((x, cy + 18, x, cy + 42), fill=palette["accent"], width=4)
    draw.rectangle((cx + 46, cy - 8, cx + 62, cy + 18), fill=(245, 245, 245, 255), outline=OUTLINE, width=2)


def draw_dam(draw, cx, cy, palette):
    for i in range(4):
        y = cy + i * 10
        draw.rectangle((cx - 75, y, cx + 75, y + 8), fill=palette["monument"], outline=OUTLINE, width=2)
    draw.rectangle((cx - 18, cy - 28, cx + 18, cy + 8), fill=palette["accent"], outline=OUTLINE, width=2)


def draw_rostral_column(draw, cx, cy, palette):
    draw.rectangle((cx - 8, cy - 36, cx + 8, cy + 42), fill=palette["monument"], outline=OUTLINE, width=3)
    draw.polygon([(cx - 16, cy - 36), (cx + 16, cy - 36), (cx, cy - 52)], fill=palette["accent"], outline=OUTLINE, width=2)
    draw.polygon([(cx - 22, cy - 20), (cx - 8, cy - 8), (cx - 8, cy + 2)], fill=palette["accent"], outline=OUTLINE, width=2)
    draw.polygon([(cx + 22, cy - 20), (cx + 8, cy - 8), (cx + 8, cy + 2)], fill=palette["accent"], outline=OUTLINE, width=2)
    draw.rectangle((cx + 34, cy - 8, cx + 58, cy + 8), fill=(230, 230, 235, 255), outline=OUTLINE, width=2)


def draw_stock_exchange(draw, cx, cy, palette):
    draw.rectangle((cx - 70, cy - 8, cx + 70, cy + 34), fill=palette["monument"], outline=OUTLINE, width=3)
    draw.polygon([(cx - 78, cy - 8), (cx + 78, cy - 8), (cx + 70, cy - 28), (cx - 70, cy - 28)], fill=palette["accent"], outline=OUTLINE, width=2)
    for x in range(cx - 55, cx + 56, 22):
        draw.rectangle((x, cy + 2, x + 10, cy + 24), fill=(245, 245, 245, 255), outline=OUTLINE, width=1)


def draw_quadriga(draw, cx, cy, palette):
    for i, dx in enumerate([-36, -12, 12, 36]):
        draw.ellipse((cx + dx - 10, cy + 8, cx + dx + 10, cy + 24), fill=palette["monument"], outline=OUTLINE, width=2)
        draw.line((cx + dx, cy + 8, cx + dx, cy - 18), fill=OUTLINE, width=3)
    draw.rectangle((cx - 42, cy - 28, cx + 42, cy - 12), fill=palette["accent"], outline=OUTLINE, width=2)


def draw_bolshoi_facade(draw, cx, cy, palette):
    draw.rectangle((cx - 72, cy - 6, cx + 72, cy + 36), fill=palette["monument"], outline=OUTLINE, width=3)
    draw.polygon([(cx - 80, cy - 6), (cx + 80, cy - 6), (cx + 72, cy - 28), (cx - 72, cy - 28)], fill=palette["accent"], outline=OUTLINE, width=2)
    for x in range(cx - 58, cx + 59, 18):
        draw.rectangle((x, cy + 4, x + 8, cy + 24), fill=(250, 250, 250, 255), outline=OUTLINE, width=1)


def draw_peter_and_ship(draw, cx, cy, palette):
    draw.rectangle((cx - 58, cy - 10, cx - 34, cy + 34), fill=palette["monument"], outline=OUTLINE, width=2)
    draw.ellipse((cx - 52, cy - 24, cx - 40, cy - 12), fill=(240, 210, 180, 255), outline=OUTLINE, width=2)
    draw_ship(draw, cx - 10, cy - 8, 1.1, palette["accent"])


def draw_monastery(draw, cx, cy, palette):
    for dx, r in [(-34, 12), (-10, 16), (18, 14), (42, 11)]:
        draw.polygon([(cx + dx, cy + 18), (cx + dx - r, cy + 2), (cx + dx + r, cy + 2)], fill=palette["accent"], outline=OUTLINE, width=2)
        draw.rectangle((cx + dx - r + 2, cy + 2, cx + dx + r - 2, cy + 18), fill=palette["monument"], outline=OUTLINE, width=2)
    draw.rectangle((cx - 52, cy + 18, cx + 58, cy + 34), fill=palette["monument"], outline=OUTLINE, width=2)


BILLS = [
    {
        "name": "bill_1000",
        "denom": "1000",
        "palette": {"bg": (58, 132, 156, 255), "panel": (88, 168, 188, 255), "accent": (28, 88, 118, 255), "pattern": (120, 190, 205, 90), "seal": (210, 230, 235, 255), "number": (18, 48, 62, 255), "monument": (230, 240, 245, 255)},
        "front": draw_column_with_ship,
        "back": draw_twin_rocks,
    },
    {
        "name": "bill_5000",
        "denom": "5000",
        "palette": {"bg": (36, 118, 72, 255), "panel": (62, 148, 96, 255), "accent": (20, 78, 48, 255), "pattern": (110, 180, 130, 90), "seal": (220, 240, 225, 255), "number": (16, 52, 34, 255), "monument": (235, 245, 235, 255)},
        "front": draw_millennium_monument,
        "back": draw_kremlin_wall,
    },
    {
        "name": "bill_10000",
        "denom": "10000",
        "palette": {"bg": (168, 188, 58, 255), "panel": (198, 214, 92, 255), "accent": (118, 138, 28, 255), "pattern": (220, 230, 120, 90), "seal": (245, 248, 220, 255), "number": (72, 82, 18, 255), "monument": (250, 250, 235, 255)},
        "front": draw_bridge,
        "back": draw_dam,
    },
    {
        "name": "bill_50000",
        "denom": "50000",
        "palette": {"bg": (72, 118, 188, 255), "panel": (102, 148, 214, 255), "accent": (38, 78, 148, 255), "pattern": (150, 185, 230, 90), "seal": (225, 235, 248, 255), "number": (24, 48, 92, 255), "monument": (240, 245, 252, 255)},
        "front": draw_rostral_column,
        "back": draw_stock_exchange,
    },
    {
        "name": "bill_100000",
        "denom": "100000",
        "palette": {"bg": (198, 98, 118, 255), "panel": (228, 138, 148, 255), "accent": (148, 58, 72, 255), "pattern": (240, 180, 185, 90), "seal": (255, 235, 235, 255), "number": (92, 28, 38, 255), "monument": (255, 245, 245, 255)},
        "front": draw_quadriga,
        "back": draw_bolshoi_facade,
    },
    {
        "name": "bill_500000",
        "denom": "500000",
        "palette": {"bg": (118, 72, 168, 255), "panel": (148, 102, 198, 255), "accent": (78, 42, 128, 255), "pattern": (190, 160, 220, 90), "seal": (240, 230, 248, 255), "number": (52, 28, 88, 255), "monument": (248, 242, 255, 255)},
        "front": draw_peter_and_ship,
        "back": draw_monastery,
    },
]


def render_bill_side(bill, side: str):
    img = Image.new("RGBA", (BILL_W, BILL_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    palette = bill["palette"]
    draw_bill_base(draw, palette)
    draw_denomination(draw, bill["denom"], palette)
    icon = bill["front"] if side == "front" else bill["back"]
    icon(draw, 250, 130, palette)
    if side == "back":
        draw.text((250, 188), "ОБРАТНАЯ СТОРОНА", font=load_font(13, False), fill=palette["number"], anchor="mm")
    return img


def draw_wreath(draw, cx, cy, r, color):
    for angle in range(0, 360, 18):
        rad = math.radians(angle)
        x = cx + math.cos(rad) * r
        y = cy + math.sin(rad) * r * 0.72
        draw.ellipse((x - 5, y - 8, x + 5, y + 2), fill=color, outline=OUTLINE, width=1)


def draw_eagle(draw, cx, cy, size, color):
    draw.ellipse((cx - size, cy - size * 0.45, cx + size, cy + size * 0.55), fill=color, outline=OUTLINE, width=2)
    draw.polygon([(cx - size * 0.8, cy), (cx - size * 1.2, cy + size * 0.2), (cx - size * 0.5, cy + size * 0.1)], fill=color, outline=OUTLINE, width=1)
    draw.polygon([(cx + size * 0.8, cy), (cx + size * 1.2, cy + size * 0.2), (cx + size * 0.5, cy + size * 0.1)], fill=color, outline=OUTLINE, width=1)


def render_coin(value: int):
    size = COIN_SIZES[value]
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx = cy = size // 2
    outer = size // 2 - 6

    if value == 1:
        inner_fill = (176, 112, 58, 255)
        ring_fill = inner_fill
    elif value == 5:
        inner_fill = (214, 168, 54, 255)
        ring_fill = inner_fill
    elif value in (10, 20):
        inner_fill = (188, 194, 202, 255)
        ring_fill = inner_fill
    elif value == 50:
        inner_fill = (214, 168, 54, 255)
        ring_fill = (188, 194, 202, 255)
    else:
        inner_fill = (188, 194, 202, 255)
        ring_fill = (214, 168, 54, 255)

    draw.ellipse((cx - outer, cy - outer, cx + outer, cy + outer), fill=ring_fill, outline=OUTLINE, width=4)
    inner_r = outer - (14 if value in (50, 100) else 0)
    draw.ellipse((cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r), fill=inner_fill, outline=OUTLINE, width=3)
    draw.ellipse((cx - inner_r + 8, cy - inner_r + 6, cx - inner_r + 22, cy - inner_r + 18), fill=(255, 255, 255, 70))

    draw_wreath(draw, cx, cy, inner_r - 18, (96, 118, 62, 255) if value <= 5 else (110, 118, 128, 255))
    draw_eagle(draw, cx, cy - inner_r // 3, inner_r // 3, (250, 250, 250, 255) if value <= 5 else (235, 238, 242, 255))

    font_num = load_font(max(28, inner_r // 2))
    font_sub = load_font(max(12, inner_r // 6), False)
    text = str(value)
    bbox = draw.textbbox((0, 0), text, font=font_num)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((cx - tw / 2, cy + inner_r * 0.05), text, font=font_num, fill=OUTLINE)
    draw.text((cx, cy + inner_r * 0.42), "РУБЛЕЙ", font=font_sub, fill=OUTLINE, anchor="mm")
    draw.text((cx, cy + inner_r * 0.68), "1992", font=font_sub, fill=OUTLINE, anchor="mm")
    return img


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for bill in BILLS:
        for side in ("front", "back"):
            img = render_bill_side(bill, side)
            img.save(OUT / f"{bill['name']}_{side}.png")
    for value in COIN_SIZES:
        render_coin(value).save(OUT / f"coin_{value}.png")

    sheet_w, sheet_h = BILL_W * 2, BILL_H * 6
    sheet = Image.new("RGBA", (sheet_w, sheet_h), (0, 0, 0, 0))
    for i, bill in enumerate(BILLS):
        sheet.paste(render_bill_side(bill, "front"), (0, i * BILL_H))
        sheet.paste(render_bill_side(bill, "back"), (BILL_W, i * BILL_H))
    sheet.save(OUT / "banknotes_sheet.png")

    coin_sheet = Image.new("RGBA", (640, 220), (0, 0, 0, 0))
    x = 10
    for value in COIN_SIZES:
        coin = render_coin(value)
        coin_sheet.paste(coin, (x, 110 - coin.height // 2), coin)
        x += coin.width + 12
    coin_sheet.save(OUT / "coins_sheet.png")
    print(f"Saved assets to {OUT}")


if __name__ == "__main__":
    main()
