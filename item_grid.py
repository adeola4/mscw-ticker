#!/usr/bin/env python3
"""MSCW Daily Item Announcement — 2x2 grid, Q1 split in half (5 items).
Each box: header (item name) -> item icon -> most recent price from live data.
Prices come from the kerning daily series (median or lowest-ask, labeled),
with census evidence counts. Zero fabricated numbers."""
import json, os, sqlite3, datetime
from PIL import Image, ImageDraw, ImageFont

DATA = os.path.expanduser('~/mscw-ticker-data/data.json')
CAT = os.path.expanduser('~/mscw-ticker-data/catalog.json')
DB = os.path.expanduser('~/mscw-ticker-data/listings.db')
OUT = '/home/ubuntu/mscw-ticker/item_grid.png'
FONT = '/usr/share/fonts/truetype/dejavu'
ICONDIR = '/home/ubuntu/mscw-ticker/icons'
os.makedirs(ICONDIR, exist_ok=True)
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36'

def get_icon(iid):
    """Free icon from maplestory.io, cached on disk. No auth, no tokens."""
    p = os.path.join(ICONDIR, f'{iid}.png')
    if os.path.exists(p) and os.path.getsize(p) > 200:
        return p
    import urllib.request
    url = f'https://maplestory.io/api/GMS/255/item/{iid}/icon'
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r, open(p, 'wb') as fh:
            fh.write(r.read())
        return p
    except Exception as e:
        print('icon fail', iid, e)
        return None

BG = (11, 14, 20); PANEL = (18, 22, 31); LINE = (31, 38, 51)
TXT = (230, 233, 239); DIM = (139, 148, 167)
GREEN = (61, 220, 132); AMBER = (255, 201, 77); SLOT = (232, 228, 216)

def f(sz, bold=False):
    return ImageFont.truetype(f'{FONT}/{"DejaVuSans-Bold" if bold else "DejaVuSans"}.ttf', sz)

d = json.load(open(DATA))
cat = json.load(open(CAT))
board = {i['id']: i for i in d['items'] + d.get('watchlist', [])}
c = sqlite3.connect(DB)

def item_data(iid):
    b = board.get(iid, {}); ct = cat.get(str(iid), {})
    series = b.get('series') or ct.get('series')
    kind = b.get('series_kind') or ct.get('series_kind') or 'median'
    price = pdate = None
    if series:
        ts, price = series[-1]
        pdate = datetime.datetime.fromtimestamp(ts / 1000, datetime.timezone.utc).strftime('%b %d')
    row = c.execute("SELECT COUNT(*), COALESCE(SUM(sold),0) FROM listings WHERE item_id=?", (iid,)).fetchone()
    chg = chg_days = prev_price = None
    if series and len(series) > 1:
        pts, prev_price = series[-1], series[-2][1]
        if prev_price:
            chg = (pts[1] / prev_price - 1) * 100
            chg_days = round((series[-1][0] - series[-2][0]) / 86400000)
    return {
        'chg': chg, 'chg_days': chg_days, 'prev': prev_price,
        'name': b.get('name') or ct.get('name') or str(iid),
        'price': price, 'kind': kind, 'pdate': pdate,
        'listed_now': b.get('listed_now') if b.get('listed_now') is not None else ct.get('listed_now'),
        'sold7d': b.get('sold7d') if b.get('sold7d') is not None else ct.get('sold7d'),
        'obs': row[0], 'settled': row[1],
    }

ITEMS = [
    (2040805, 'img_eda37e197592.jpeg'),  # Gloves Magic Attack Scroll: Int
    (2040801, 'img_eda37e197592.jpeg'),  # Gloves Attack Scroll: Int
    (2070005, 'img_12652ca0fd64.jpeg'),  # Steely Throwing Knives
    (1112223, 'img_49829b9c7b15.jpeg'),  # Ink-and-Wash Name Tag Ring
    (4010001, 'img_e86990e8975f.jpeg'),  # Iron Ore
]
data = [item_data(i) for i, _ in ITEMS]
for (iid, _), dd in zip(ITEMS, data):
    print(iid, dd['name'], '| price:', dd['price'], dd['kind'], dd['pdate'],
          '| listed:', dd['listed_now'], 'sold7d:', dd['sold7d'], 'obs:', dd['obs'], 'settled:', dd['settled'])

W = H = 1080
img = Image.new('RGB', (W, H), BG)
dr = ImageDraw.Draw(img)
now = datetime.datetime.now(datetime.timezone.utc)

# header band
dr.text((28, 20), 'MSCW DAILY ITEM ANNOUNCEMENT', font=f(30, True), fill=TXT)
dtxt = now.strftime('%A, %b %d %Y · %H:%M UTC').upper()
dr.text((W - 28 - dr.textlength(dtxt, font=f(14)), 34), dtxt, font=f(14), fill=DIM)
dr.line([(0, 78), (W, 78)], fill=LINE, width=2)

GAP = 16
GX, GY = 20, 94
QW = (W - GX * 2 - GAP) // 2
QH = (H - GY - 56 - GAP) // 2

def wrap(s, fnt, maxw):
    words = s.split(); lines = []; cur = ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if dr.textlength(t, font=fnt) <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def fmt_price(v):
    if v is None: return 'NO DATA'
    return f'{int(v):,}'

def draw_box(x, y, w, h, dd, iid, name_sz=19):
    dr.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=PANEL, outline=LINE, width=1)
    # header: item name
    nf = f(name_sz, True)
    lines = wrap(dd['name'], nf, w - 24)
    ty = y + 12
    for ln in lines[:2]:
        dr.text((x + (w - dr.textlength(ln, font=nf)) / 2, ty), ln, font=nf, fill=TXT)
        ty += name_sz + 6
    # icon slot
    slot = 176
    sx = x + (w - slot) // 2
    sy = y + h // 2 - slot // 2 - 6
    dr.rounded_rectangle([sx, sy, sx + slot, sy + slot], radius=8, fill=SLOT, outline=(180, 174, 158), width=2)
    ip = get_icon(iid)
    if ip:
        ic = Image.open(ip).convert('RGBA')
        sc = max(3, min((slot - 40) // max(ic.size), 6))
        ic = ic.resize((ic.width * sc, ic.height * sc), Image.NEAREST)
        base = Image.new('RGBA', ic.size, SLOT + (255,))
        base.alpha_composite(ic)
        img.paste(base.convert('RGB'), (sx + (slot - ic.width) // 2, sy + (slot - ic.height) // 2))
    else:
        dr.text((sx + 12, sy + slot // 2), 'icon n/a', font=f(13), fill=DIM)
    # price
    pf = f(31, True)
    ptxt = fmt_price(dd['price'])
    pw = dr.textlength(ptxt, font=pf)
    py = y + h - 112
    dr.text((x + (w - pw) / 2, py), ptxt, font=pf, fill=AMBER)
    mw = dr.textlength('mesos', font=f(14))
    dr.text((x + (w - mw) / 2, py + 38), 'mesos', font=f(14), fill=DIM)
    # kind + date label
    if dd['price'] is None:
        kt = 'no series yet'
    else:
        kt = dd['kind'].upper() + (' · ' + dd['pdate'] if dd['pdate'] else '')
    kf = f(12.5, True)
    col = GREEN if dd['kind'] == 'median' else (122, 162, 255)
    if dd['chg'] is not None and dd['chg'] < -0.05: col = (255, 107, 107)
    dr.text((x + (w - dr.textlength(kt, font=kf)) / 2, py - 20), kt, font=kf, fill=col)
    if dd['chg'] is not None:
        arrow = '▲' if dd['chg'] > 0.05 else ('▼' if dd['chg'] < -0.05 else '■')
        mt = f"{arrow} {dd['chg']:+.1f}% in {dd['chg_days']}d"
        mf = f(12.5, True)
        mcol = GREEN if dd['chg'] > 0.05 else ((255, 107, 107) if dd['chg'] < -0.05 else DIM)
        dr.text((x + (w - dr.textlength(mt, font=mf)) / 2, py + 58), mt, font=mf, fill=mcol)
    # evidence line
    ev = f"{dd['obs']} obs · {dd['settled']} settled · {dd['listed_now'] or 0} listed now"
    dr.text((x + (w - dr.textlength(ev, font=f(12))) / 2, y + h - 24), ev, font=f(12), fill=DIM)

# Q1: top-left split in half between the two scrolls
draw_box(GX, GY, QW // 2 - GAP // 2, QH, data[0], ITEMS[0][0], name_sz=16)
draw_box(GX + QW // 2 + GAP // 2, GY, QW // 2 - GAP // 2, QH, data[1], ITEMS[1][0], name_sz=16)
# Q2..Q4
draw_box(GX + QW + GAP, GY, QW, QH, data[2], ITEMS[2][0])
draw_box(GX, GY + QH + GAP, QW, QH, data[3], ITEMS[3][0])
draw_box(GX + QW + GAP, GY + QH + GAP, QW, QH, data[4], ITEMS[4][0])

# footer
fy = H - 40
dr.line([(0, fy - 10), (W, fy - 10)], fill=LINE, width=2)
lastpt = max((dd['pdate'] for dd in data if dd['pdate']), default='—', key=lambda s: datetime.datetime.strptime(s, '%b %d'))
foot = f'kerning.gg daily series · newest point {lastpt} · obs/settled from our listing census · Not affiliated with Nexon · No RMT'
if dr.textlength(foot, font=f(11.5)) > W - 56:
    foot = 'Prices: latest kerning.gg daily series point · obs/settled from our listing census · Not affiliated with Nexon · No RMT'
dr.text((28, fy), foot, font=f(11.5), fill=DIM)

img.save(OUT, optimize=True)
print('saved', OUT, os.path.getsize(OUT), 'bytes')
