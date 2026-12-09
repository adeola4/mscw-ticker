#!/usr/bin/env python3
"""MSCW Daily Tape board renderer — data.json -> 1080x1920 PNG.
This is the tape template: run it, post the image. ~2 seconds.
"""
import json, os, datetime
from PIL import Image, ImageDraw, ImageFont

DATA = os.path.expanduser("~/mscw-ticker-data/data.json")
OUT = os.environ.get("TAPE_OUT", "/home/ubuntu/mscw-ticker/tape_board.png")
W, H = 1080, 1920

def font(sz, bold=False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    return ImageFont.truetype(p, sz)

def fmt(v):
    if v is None: return "—"
    if v >= 1e6: return f"{v/1e6:.2f}M"
    if v >= 1e3: return f"{v/1e3:.1f}k"
    return str(int(v))

def main():
    d = json.load(open(DATA))
    items = d["items"]
    ts = datetime.datetime.fromisoformat(d["updated_at"])
    img = Image.new("RGB", (W, H), "#0b0e14")
    dr = ImageDraw.Draw(img)

    # header
    dr.rectangle([0, 0, W, 190], fill="#12161f")
    dr.text((48, 42), "MSCW DAILY TAPE", font=font(64, True), fill="#ffc94d")
    dr.text((48, 122), f"EP #{os.environ.get('TAPE_EP','1')}  ·  {ts.strftime('%b %d, %Y %H:%M UTC')}  ·  Windia feed", font=font(28), fill="#8b94a7")
    dr.ellipse([W-96, 56, W-64, 88], fill="#3ddc84")
    dr.text((W-260, 96), "LIVE", font=font(28, True), fill="#3ddc84")

    # totals strip
    t = d["totals"]
    strip = f"SALE POSTS {t['for_sale']}   WANTED {t['wanted']}   ITEMS TRACKED {t.get('catalog_items') or t['unique_items_tracked']}"
    dr.text((48, 222), strip, font=font(26), fill="#8b94a7")

    y = 290
    # TOP 10 BY ACTIVITY
    dr.text((48, y), "TOP 10 — 24H TRADE ACTIVITY", font=font(38, True), fill="#e6e9ef")
    y += 70
    dr.line([48, y, W-48, y], fill="#1f2633", width=2); y += 18
    dr.text((48, y), "#", font=font(24), fill="#8b94a7")
    dr.text((110, y), "ITEM", font=font(24), fill="#8b94a7")
    dr.text((560, y), "MEDIAN", font=font(24), fill="#8b94a7", anchor="ra")
    dr.text((760, y), "SOLD 7D", font=font(24), fill="#8b94a7", anchor="ra")
    dr.text((1032, y), "LISTED", font=font(24), fill="#8b94a7", anchor="ra")
    y += 52
    for it in items[:10]:
        nm = it["name"][:17] + ("…" if len(it["name"]) > 17 else "")
        dr.text((48, y), str(it["rank"]), font=font(30), fill="#8b94a7")
        dr.text((110, y), nm, font=font(30, True), fill="#e6e9ef")
        dr.text((560, y), fmt(it.get("median") or it.get("lowest_ask")), font=font(30), fill="#7aa2ff", anchor="ra")
        s7 = it.get("sold7d")
        dr.text((760, y), str(s7) if s7 else "—", font=font(30), fill="#3ddc84" if s7 else "#8b94a7", anchor="ra")
        ln = it.get("listed_now")
        dr.text((1032, y), str(ln) if ln else "—", font=font(30), fill="#e6e9ef" if ln else "#8b94a7", anchor="ra")
        y += 56
        dr.line([48, y-14, W-48, y-14], fill="#161c28", width=1)

    y += 30
    # MOVERS: biggest delta_pct
    movers = sorted([i for i in items if i.get("delta_pct") is not None], key=lambda x: -abs(x["delta_pct"]))[:6]
    dr.text((48, y), "MOVERS — MEDIAN ASK Δ", font=font(38, True), fill="#e6e9ef")
    y += 70
    dr.line([48, y, W-48, y], fill="#1f2633", width=2); y += 20
    if movers:
        for it in movers:
            dp = it["delta_pct"]
            col = "#3ddc84" if dp > 0 else "#ff5c5c"
            arrow = "▲" if dp > 0 else "▼"
            nm = it["name"][:20] + ("…" if len(it["name"]) > 20 else "")
            dr.text((48, y), nm, font=font(28, True), fill="#e6e9ef")
            dr.text((1032, y), f"{arrow} {abs(dp):.1f}%", font=font(28, True), fill=col, anchor="ra")
            y += 52
    else:
        dr.text((48, y), "First episode — deltas build from tonight's snapshots.", font=font(26), fill="#8b94a7")
        y += 52

    y = max(y + 40, 1500)
    # footer
    dr.line([48, y, W-48, y], fill="#1f2633", width=2)
    dr.text((48, y+24), "mscw-ticker.vercel.app", font=font(30, True), fill="#7aa2ff")
    dr.text((48, y+70), "Full top-100 board · 30d trends · settled sales", font=font(24), fill="#7aa2ff")
    dr.text((48, y+116), "Source: kerning.gg public feed. Asks, not prints.", font=font(22), fill="#8b94a7")
    dr.text((48, y+156), "Not affiliated with Nexon. No RMT. Info only.", font=font(22), fill="#8b94a7")
    img.save(OUT)
    print("WROTE", OUT, os.path.getsize(OUT), "bytes")

if __name__ == "__main__":
    main()
