"""Generate architecture + results GIFs (vertical iceberg-strata / dashboard style)."""
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size)


def center(draw, xy, text, fnt, fill):
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text((xy[0] - (box[2] - box[0]) / 2, xy[1] - (box[3] - box[1]) / 2),
              text, font=fnt, fill=fill)


def snowflake(draw, cx, cy, r, color, width=3):
    for k in range(6):
        a = math.radians(60 * k + 30)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        draw.line([cx, cy, x, y], fill=color, width=width)
        for s in (-1, 1):
            b = a + s * math.radians(140)
            draw.line([x, y, x + r * 0.38 * math.cos(b), y + r * 0.38 * math.sin(b)],
                      fill=color, width=max(2, width - 1))


def architecture():
    W, H, frames = 1200, 940, 28
    layers = [
        ("RAW  ·  seeds / landing", "customers · products · orders · payments", (214, 238, 250)),
        ("STAGING  ·  views", "stg_customers · stg_products · stg_orders · stg_payments", (168, 216, 240)),
        ("INTERMEDIATE  ·  view", "int_order_payments  (completed orders only)", (116, 186, 228)),
        ("MARTS  ·  tables + incremental", "fct_daily_revenue · customer CLV · product performance", (66, 146, 205)),
    ]
    checks = ["unique / not_null", "relationships", "accepted_values",
              "no negative revenue", "payments = total", "snapshot SCD2"]
    rng = random.Random(7)
    snow = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.5, 3.5),
             rng.uniform(6, 14)) for _ in range(90)]
    imgs = []
    for f in range(frames):
        img = Image.new("RGB", (W, H), (8, 32, 56))
        d = ImageDraw.Draw(img, "RGBA")
        for y in range(H):  # vertical navy gradient
            t = y / H
            d.line([(0, y), (W, y)],
                   fill=(int(8 + 10 * t), int(32 + 26 * t), int(56 + 44 * t)))
        for (x, y, r, sp) in snow:  # falling snow
            yy = (y + f * sp) % H
            d.ellipse([x - r, yy - r, x + r, yy + r], fill=(255, 255, 255, 150))
        snowflake(d, 86, 74, 34, (170, 220, 248), 4)
        snowflake(d, 1114, 74, 26, (120, 190, 235), 3)
        center(d, (W / 2, 56), "Snowflake + dbt Analytics", font(44), (240, 249, 255))
        center(d, (W / 2, 104), "Layered warehouse  ·  tested models  ·  incremental marts",
               font(23, False), (176, 216, 242))
        # source chips
        chips = ["E-commerce seeds", "Snowflake warehouse", "dbt models"]
        for i, chip in enumerate(chips):
            x0 = 150 + i * 310
            d.rounded_rectangle([x0, 138, x0 + 280, 188], 25,
                                fill=(16, 58, 92), outline=(110, 190, 235), width=2)
            center(d, (x0 + 140, 163), chip, font(21), (225, 244, 255))
        # tapered strata (iceberg layers), glow sweeps top -> bottom
        top, lh, gap = 226, 112, 16
        active = (f // 6) % 4
        for i, (title, sub, color) in enumerate(layers):
            inset = i * 28
            x0, x1 = 90 + inset, 860 - inset
            y0 = top + i * (lh + gap)
            y1 = y0 + lh
            glow = 46 if i == active else 0
            fill = tuple(min(255, c + glow) for c in color)
            d.polygon([(x0, y0), (x1, y0), (x1 - 34, y1), (x0 + 34, y1)], fill=fill)
            d.polygon([(x0, y0), (x1, y0), (x1 - 10, y0 + 18), (x0 + 10, y0 + 18)],
                      fill=(255, 255, 255, 90))
            dark = (10, 44, 74) if i < 3 else (240, 249, 255)
            sub_c = (24, 74, 112) if i < 3 else (214, 238, 252)
            center(d, ((x0 + x1) / 2, y0 + 38), title, font(25), dark)
            center(d, ((x0 + x1) / 2, y0 + 78), sub, font(18, False), sub_c)
            if i < 3:  # downward chevron between layers
                cx = (x0 + x1) / 2
                d.polygon([(cx - 16, y1 + 2), (cx + 16, y1 + 2), (cx, y1 + 15)],
                          fill=(190, 228, 250))
        # dbt test shield column
        d.rounded_rectangle([892, 226, 1130, 722], 22,
                            fill=(12, 48, 80), outline=(110, 190, 235), width=2)
        snowflake(d, 1011, 272, 20, (170, 220, 248), 3)
        center(d, (1011, 316), "dbt tests", font(25), (240, 249, 255))
        shown = min(len(checks), 1 + f // 4)
        for i, chk in enumerate(checks):
            y = 362 + i * 58
            on = i < shown
            d.ellipse([916, y - 13, 942, y + 13],
                      fill=(46, 176, 140) if on else (70, 100, 128))
            if on:
                d.line([922, y, 928, y + 6], fill=(255, 255, 255), width=3)
                d.line([928, y + 6, 937, y - 6], fill=(255, 255, 255), width=3)
            d.text((950, y - 11), chk, font=font(15, False),
                   fill=(225, 244, 255) if on else (140, 170, 198))
        # bottom dashboard chips
        outs = ["Daily revenue", "Customer lifetime value", "Product performance"]
        for i, out in enumerate(outs):
            x0 = 120 + i * 330
            d.rounded_rectangle([x0, 788, x0 + 300, 852], 18,
                                fill=(240, 249, 255), outline=(110, 190, 235), width=2)
            center(d, (x0 + 150, 820), out, font(21), (10, 54, 92))
        center(d, (W / 2, 896), "Synthetic data  ·  local validation, no live Snowflake run",
               font(19, False), (150, 196, 230))
        imgs.append(img)
    imgs[0].save(ROOT / "docs" / "architecture.png")
    imgs[0].save(ROOT / "docs" / "architecture.gif", save_all=True,
                 append_images=imgs[1:], duration=110, loop=0)


def results():
    r = json.loads((ROOT / "validation" / "validation-results.json").read_text())
    W, H, frames = 1200, 800, 30
    daily = r["daily_revenue"]
    max_rev = max(x["gross_revenue"] for x in daily)
    imgs = []
    for f in range(frames):
        t = min(1.0, f / 18)  # count-up / bar-grow progress
        ease = 1 - (1 - t) ** 3
        img = Image.new("RGB", (W, H), (238, 246, 252))
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([0, 0, W, 118], fill=(10, 48, 84))
        snowflake(d, 70, 59, 30, (170, 220, 248), 4)
        d.text((122, 30), "Validation Results Dashboard", font=font(38),
               fill=(240, 249, 255))
        d.text((124, 80), "Synthetic seeds  ·  equivalent SQL run locally (SQLite)",
               font=font(20, False), fill=(176, 216, 242))
        kpis = [
            ("Gross revenue", f"{r['gross_revenue'] * ease:,.2f}"),
            ("Completed orders", f"{round(r['completed_orders'] * ease)}"),
            ("Units sold", f"{round(r['units_sold'] * ease)}"),
            ("Checks passed", f"{round(r['checks_passed'] * ease)}/{r['checks_total']}"),
        ]
        for i, (label, value) in enumerate(kpis):
            x0 = 48 + i * 282
            d.rounded_rectangle([x0, 146, x0 + 258, 252], 18, fill=(255, 255, 255),
                                outline=(190, 216, 238), width=2)
            d.rectangle([x0, 146, x0 + 258, 156], fill=(66, 146, 205))
            center(d, (x0 + 129, 188), value, font(40), (10, 54, 92))
            center(d, (x0 + 129, 228), label, font(19, False), (90, 120, 150))
        # bar chart card
        d.rounded_rectangle([48, 282, 760, 664], 18, fill=(255, 255, 255),
                            outline=(190, 216, 238), width=2)
        d.text((80, 306), "Daily revenue", font=font(26), fill=(10, 54, 92))
        base, top_y = 596, 372
        for i, day in enumerate(daily):
            cx = 140 + i * 128
            h = (base - top_y) * (day["gross_revenue"] / max_rev) * ease
            d.rounded_rectangle([cx - 42, base - h, cx + 42, base], 8,
                                fill=(66, 146, 205) if i % 2 == 0 else (46, 176, 170))
            center(d, (cx, base - h - 20), f"{day['gross_revenue'] * ease:.0f}",
                   font(19), (10, 54, 92))
            center(d, (cx, base + 24), day["revenue_date"][5:], font(18, False),
                   (90, 120, 150))
        d.line([84, base, 724, base], fill=(190, 216, 238), width=2)
        # side panels
        panels = [
            ("Top product", r["top_product"]["product_name"],
             f"{r['top_product']['units_sold']} units · {r['top_product']['gross_revenue']:.2f}"),
            ("Top customer CLV", r["top_customer"]["customer_name"],
             f"{r['top_customer']['order_count']} orders · "
             f"{r['top_customer']['lifetime_value']:.2f}"),
            ("Incremental batch", f"+{r['incremental']['new_orders']} orders · "
             f"{r['incremental']['new_revenue_date']}",
             f"revenue {r['incremental']['gross_revenue_before']:.2f} -> "
             f"{r['incremental']['gross_revenue_after']:.2f}"),
        ]
        for i, (label, big, small) in enumerate(panels):
            y0 = 282 + i * 132
            d.rounded_rectangle([788, y0, 1152, y0 + 112], 18, fill=(255, 255, 255),
                                outline=(190, 216, 238), width=2)
            d.text((816, y0 + 16), label.upper(), font=font(17), fill=(66, 146, 205))
            d.text((816, y0 + 42), big, font=font(25), fill=(10, 54, 92))
            d.text((816, y0 + 78), small, font=font(19, False), fill=(90, 120, 150))
        # bottom ticks
        ticks = ["1 duplicate payment deduped", "cancelled/refunded/pending excluded",
                 "snapshot: 1 changed, 8 current"]
        for i, tick in enumerate(ticks):
            x0 = 48 + i * 392
            d.ellipse([x0, 696, x0 + 30, 726], fill=(46, 176, 140))
            d.line([x0 + 7, 711, x0 + 13, 717], fill=(255, 255, 255), width=3)
            d.line([x0 + 13, 717, x0 + 23, 704], fill=(255, 255, 255), width=3)
            d.text((x0 + 40, 701), tick, font=font(15, False), fill=(24, 64, 100))
        imgs.append(img)
    imgs[-1].save(ROOT / "validation" / "results.gif", save_all=True,
                  append_images=imgs[:-1], duration=90, loop=0)
    # Re-save in correct frame order (first frame is the GIF cover).
    imgs[0].save(ROOT / "validation" / "results.gif", save_all=True,
                 append_images=imgs[1:] + [imgs[-1]] * 8, duration=90, loop=0)


if __name__ == "__main__":
    architecture()
    results()
    print("gifs written")
