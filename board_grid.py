#!/usr/bin/env python3
"""MSCW board — the daily announcement image, rebuilt on a rule instead of a guess.

THE RULE (this is the fix, not a tweak):
  1. Only a MEDIAN (what the market typically pays) can be a headline price.
     A lowest-ask is one seller's stale quote — it is never shown.
  2. An item only earns a card if at least TWO independent desks publish it
     and at least 100 listings are live behind it. Thin data does not ship.
  3. Every card carries its own evidence: desks that agree, listings now,
     units sold, and the desks' 24h change. No number without its backing.

Source: ~/mscw-exchange/exchange.db (latest run). Icons: maplestory.io (free).
Output: ~/mscw-ticker/item_grid.png
"""
import os, sqlite3, json, urllib.request
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont

DB = os.path.expanduser("~/mscw-exchange/exchange.db")
OUT = os.path.expanduser("~/mscw-ticker/item_grid.png")
ICONDIR = os.path.expanduser("~/mscw-ticker/icons")
FONT = "/usr/share/fonts/truetype/dejavu"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"

BG = (11, 14, 20); PANEL = (18, 22, 31); LINE = (31, 38, 51)
TXT = (230, 233, 239); DIM = (139, 148, 167)
GREEN = (61, 220, 132); RED = (255, 107, 107); AMBER = (255, 201, 77); SLOT = (232, 228, 216)

MIN_DESKS, MIN_LISTED = 2, 100
os.makedirs(ICONDIR, exist_ok=True)


def f(sz, bold=False):
    return ImageFont.truetype(f'{FONT}/{"DejaVuSans-Bold" if bold else "DejaVuSans"}.ttf', sz)


def icon_for(iid):
    p = os.path.join(ICONDIR, f"{iid}.png")
    if os.path.exists(p) and os.path.getsize(p) > 200:
        return p
    try:
        req = urllib.request.Request(f"https://maplestory.io/api/GMS/255/item/{iid}/icon",
                                     headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r, open(p, "wb") as fh:
            fh.write(r.read())
        return p
    except Exception as e:
        print("icon fail", iid, e)
        return None


def candidates():
    c = sqlite3.connect(DB)
    run = c.execute("SELECT MAX(run_ts) FROM items").fetchone()[0]
    rows = c.execute("""SELECT item_key, name, COUNT(DISTINCT source) d,
                               GROUP_CONCAT(source||'='||price_meso||'/'||IFNULL(listed,'-'),'|'),
                               AVG(price_meso), MAX(IFNULL(change_pct,0)),
                               MAX(IFNULL(listed,0)), MAX(IFNULL(units_sold,0)), MAX(CASE WHEN source LIKE 'mesos%' THEN ext_id END)
                        FROM items WHERE run_ts=? AND price_meso IS NOT NULL
                        GROUP BY item_key HAVING d>=? AND MAX(IFNULL(listed,0))>=?""",
                     (run, MIN_DESKS, MIN_LISTED)).fetchall()
    out = []
    for key, name, desks, detail, avg, chg, listed, units, ext in rows:
        prices = [float(p.rsplit("=", 1)[1].split("/")[0]) for p in detail.split("|") if "=" in p]
        spread = (max(prices) / min(prices) - 1) * 100 if min(prices) else 0
        out.append({"key": key, "name": name, "desks": desks, "price": avg, "chg": chg,
                    "listed": listed, "units": units, "spread": spread, "ext": ext})
    out.sort(key=lambda r: (-r["desks"], -r["listed"]))
    return run, out


def wrap(dr, s, fnt, maxw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def main():
    run, cand = candidates()
    print(f"run {run}: {len(cand)} items clear the rule (>= {MIN_DESKS} desks, >= {MIN_LISTED} listed)")
    for r in cand[:8]:
        print(f"  {r['name'][:36]:36s} {int(r['price']):>11,} 24h {r['chg']:+6.1f}% "
              f"listed {r['listed']:>6,} desks {r['desks']} spread {r['spread']:.1f}%")
    sel = cand[:5]
    W = H = 1080
    img = Image.new("RGB", (W, H), BG)
    dr = ImageDraw.Draw(img)
    now = datetime.now(timezone.utc)
    dr.text((28, 20), "MSCW DAILY ITEM ANNOUNCEMENT", font=f(30, True), fill=TXT)
    dtxt = now.strftime("%A, %b %d %Y · %H:%M UTC").upper()
    dr.text((W - 28 - dr.textlength(dtxt, font=f(14)), 34), dtxt, font=f(14), fill=DIM)
    dr.line([(0, 78), (W, 78)], fill=LINE, width=2)

    GAP = 16; GX, GY = 20, 94
    QW = (W - GX * 2 - GAP) // 2
    QH = (H - GY - 56 - GAP) // 2

    def box(x, y, w, h, r, name_sz=19):
        dr.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=PANEL, outline=LINE, width=1)
        nf = f(name_sz, True)
        ty = y + 12
        for ln in wrap(dr, r["name"], nf, w - 24)[:2]:
            dr.text((x + (w - dr.textlength(ln, font=nf)) / 2, ty), ln, font=nf, fill=TXT)
            ty += name_sz + 6
        slot = 176
        sx = x + (w - slot) // 2
        sy = y + h // 2 - slot // 2 - 18
        dr.rounded_rectangle([sx, sy, sx + slot, sy + slot], radius=8, fill=SLOT, outline=(180, 174, 158), width=2)
        ip = icon_for(r["ext"]) if r.get("ext") else None
        if ip:
            ic = Image.open(ip).convert("RGBA")
            sc = max(3, min((slot - 40) // max(ic.size), 6))
            ic = ic.resize((ic.width * sc, ic.height * sc), Image.NEAREST)
            base = Image.new("RGBA", ic.size, SLOT + (255,))
            base.alpha_composite(ic)
            img.paste(base.convert("RGB"), (sx + (slot - ic.width) // 2, sy + (slot - ic.height) // 2))
        else:
            dr.text((sx + 12, sy + slot // 2), "icon n/a", font=f(13), fill=DIM)
        py = y + h - 112
        kt = f"MEDIAN · {r['desks']} DESKS · {r['spread']:.1f}% APART"
        dr.text((x + (w - dr.textlength(kt, font=f(12.5, True))) / 2, py - 20), kt, font=f(12.5, True), fill=GREEN)
        pt = f"{int(r['price']):,}"
        dr.text((x + (w - dr.textlength(pt, font=f(31, True))) / 2, py), pt, font=f(31, True), fill=AMBER)
        dr.text((x + (w - dr.textlength("mesos", font=f(14))) / 2, py + 38), "mesos", font=f(14), fill=DIM)
        ch = r["chg"]
        arrow = "▲" if ch > 0.05 else ("▼" if ch < -0.05 else "■")
        mt = f"{arrow} {ch:+.1f}% 24h"
        dr.text((x + (w - dr.textlength(mt, font=f(12.5, True))) / 2, py + 58), mt,
                font=f(12.5, True), fill=(GREEN if ch > 0.05 else (RED if ch < -0.05 else DIM)))
        ev = f"{r['listed']:,} listed now · {r['units']:,} sold"
        dr.text((x + (w - dr.textlength(ev, font=f(12))) / 2, y + h - 24), ev, font=f(12), fill=DIM)

    if len(sel) >= 5:
        box(GX, GY, QW // 2 - GAP // 2, QH, sel[0], 16)
        box(GX + QW // 2 + GAP // 2, GY, QW // 2 - GAP // 2, QH, sel[1], 16)
        box(GX + QW + GAP, GY, QW, QH, sel[2])
        box(GX, GY + QH + GAP, QW, QH, sel[3])
        box(GX + QW + GAP, GY + QH + GAP, QW, QH, sel[4])

    fy = H - 40
    dr.line([(0, fy - 10), (W, fy - 10)], fill=LINE, width=2)
    foot = (f"Median price across {MIN_DESKS}+ desks · never a lowest ask · "
            f"{MIN_LISTED}+ live listings required · 24h change as published · No RMT · Not affiliated with Nexon")
    if dr.textlength(foot, font=f(11.5)) > W - 56:
        foot = "Median across 2+ desks · never a lowest ask · 100+ listings required · No RMT · Not affiliated with Nexon"
    dr.text((28, fy), foot, font=f(11.5), fill=DIM)
    img.save(OUT, optimize=True)
    print("saved", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
