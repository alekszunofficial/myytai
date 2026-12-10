#!/usr/bin/env python3
"""Render the Myytai app icon (build-time helper, requires Pillow)."""

import os

from PIL import Image, ImageDraw, ImageFilter

SIZE = 1024
BG_INSET = 48
BG_RADIUS = 210
BAR_WIDTH = 96
BAR_GAP = 56
BAR_COUNT = 5
BASELINE = 770
MAX_BAR_HEIGHT = 520
HEIGHT_PATTERN = (0.55, 0.92, 0.32, 0.92, 0.55)
TAIL_DROP = 130
COLOR_TOP = (53, 208, 255)
COLOR_BOTTOM = (30, 107, 255)

ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_bar(canvas, x, top, bottom, width, radius, span_top, span_bottom):
    height = bottom - top
    gradient = Image.new("RGBA", (width, height))
    gdraw = ImageDraw.Draw(gradient)
    for row in range(height):
        absolute_y = top + row
        t = (absolute_y - span_top) / max(1, span_bottom - span_top)
        t = max(0.0, min(1.0, t))
        gdraw.rectangle([0, row, width - 1, row], fill=lerp(COLOR_TOP, COLOR_BOTTOM, t) + (255,))

    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, width - 1, height - 1], radius=radius, fill=255
    )
    canvas.paste(gradient, (x, top), mask)


def render():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        [BG_INSET, BG_INSET, SIZE - BG_INSET, SIZE - BG_INSET],
        radius=BG_RADIUS,
        fill=(0, 0, 0, 255),
    )

    total_width = BAR_COUNT * BAR_WIDTH + (BAR_COUNT - 1) * BAR_GAP
    start_x = (SIZE - total_width) // 2

    span_top = min(BASELINE - int(MAX_BAR_HEIGHT * f) for f in HEIGHT_PATTERN) - 40
    span_bottom = BASELINE + TAIL_DROP

    bar_mask = Image.new("L", (SIZE, SIZE), 0)
    mask_draw = ImageDraw.Draw(bar_mask)

    for index, factor in enumerate(HEIGHT_PATTERN):
        x = start_x + index * (BAR_WIDTH + BAR_GAP)
        top = BASELINE - int(MAX_BAR_HEIGHT * factor)
        bottom = BASELINE + (TAIL_DROP if index == BAR_COUNT - 1 else 0)
        draw_bar(img, x, top, bottom, BAR_WIDTH, BAR_WIDTH // 2, span_top, span_bottom)
        mask_draw.rounded_rectangle(
            [x, top, x + BAR_WIDTH - 1, bottom - 1], radius=BAR_WIDTH // 2, fill=255
        )

    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    glow_color = Image.new("RGBA", (SIZE, SIZE), COLOR_TOP + (255,))
    glow.paste(glow_color, (0, 0), bar_mask)
    glow = glow.filter(ImageFilter.GaussianBlur(38))
    glow.putalpha(glow.getchannel("A").point(lambda v: int(v * 0.45)))

    composited = Image.alpha_composite(glow, img)
    return composited


def contact_sheet(icon):
    sizes = [16, 24, 32, 48, 64, 128, 256]
    pad = 24
    total = sum(sizes) + pad * (len(sizes) + 1)
    height = 256 + pad * 2
    sheet = Image.new("RGBA", (total, height), (235, 235, 238, 255))
    x = pad
    for size in sizes:
        tile = icon.resize((size, size), Image.LANCZOS)
        y = pad + (256 - size) // 2
        sheet.alpha_composite(tile, (x, y))
        x += size + pad
    return sheet


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assets = os.path.join(root, "assets")
    os.makedirs(assets, exist_ok=True)

    icon = render()
    ico_path = os.path.join(assets, "icon.ico")
    icon.save(ico_path, format="ICO", sizes=ICO_SIZES)
    icon.resize((512, 512), Image.LANCZOS).save(os.path.join(assets, "icon_preview.png"))
    icon.resize((128, 128), Image.LANCZOS).save(os.path.join(assets, "icon_128.png"))

    contact_sheet(icon).save("/tmp/icon_contact.png")
    print(f"Wrote {ico_path}")
    print("Wrote assets/icon_preview.png, assets/icon_128.png and /tmp/icon_contact.png")


if __name__ == "__main__":
    main()
