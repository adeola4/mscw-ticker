#!/usr/bin/env python3
"""MSCW Daily Market Announcement — 1080x1080 four-quadrant grid board.
Renders from live data.json + catalog + census DB. Zero hand-editing."""
import json, os, sqlite3, datetime, sys
from PIL import Image, ImageDraw, ImageFont

DATA = os.path.expanduser('~/mscw-ticker-data/data.json')
CAT = os.path.expanduser('~/mscw-ticker-data/catalog.json')
DB = os.path.expanduser('~/mscw-ticker-data/listings.db')
OUT = '/home/ubuntu/mscw-ticker/grid_board.png'
FONT = '/usr/share/fonts/truetype/dejavu'

BG = (11, 14, 20); PANEL = (18, 22, 31); LINE = (31, 38, 51)
TXT = (230, 233, 239); DIM = (139, 148, 167)
GREEN = (61, 220, 132); RED = (255, 92, 92); AMBER = (255, 201, 77); ACCENT = (122, 162, 255)

def f(sz, bold=False, mono=False):
    if mono:
        name = 'DejaVuSansMono-Bold' if bold else 'DejaVuSansMono'
    else:
        name = 'DejaVuSans-Bold' if bold else 'DejaVuSans'
    return ImageFont.truetype(f'{FONT}/{name}.ttf', sz)

def fmtM(v):
    if v is None: return '—'
    v = float(v)
    if v >= 1e7: return f'{v/1e6:.1f}M'
    if v >= 1e6: return f'{v/1e6:.2f}M'
    if v >= 1e4: return f'{v/1e3:.0f}k'
    if v >= 1e3: return f'{v/1e3:.1f}k'
    return f'{v:,.0f}'

def best_price(it):
    for k in ('median', 'lowest_ask', 'median_all'):
        if it.get(k): return fmtM(it[k])
    s = it.get('series')
    if s and s[-1][1]: return fmtM(s[-1][1])
    return '—'

d = json.load(open(DATA))
cat = json.load(open(CAT))
items = d['items'] + d.get('watchlist', [])
by_id = {i['id']: i for i in items}
for k, v in cat.items():  # catalog fallbacks
    by_id.setdefault(int(k), {'id': int(k), 'name': v.get('name', '?'),
                              'category': v.get('category', ''), 'lowest_ask': v.get('lowest_ask'),
                              'median': None, 'sold7d': v.get('sold7d'), 'activity': None,
                              'delta_pct': None, 'samples': 0, 'source': 'catalog'})

def cat_of(i):
    c = (i.get('category') or '').lower()
    n = (i.get('name') or '').lower()
    if 'scroll' in n: return 'scroll'
    if c in ('dagger','claw','bow','crossbow','wand','staff','spear','pole arm','polearm',
             'one-handed sword','two-handed sword','one-handed axe','two-handed axe',
             'one-handed blunt weapon','two-handed blunt','weapon','one-handed bw','two-handed bw',
             'thrown'): return 'weapon'
    return c

scrolls = [i for i in items if cat_of(i) == 'scroll']
weapons = [i for i in items if cat_of(i) == 'weapon']
def act(i): return i.get('activity') or (i.get('sold7d') or 0) * 3 or 0
scrolls.sort(key=lambda i: -act(i)); weapons.sort(key=lambda i: -act(i))

def delta7(i):
    s = i.get('series')
    if not s or len(s) < 2: return None
    vals = [p[1] for p in s if p[1]]
    if len(vals) < 2: return None
    import statistics as st
    med = st.median(vals)
    j = max(0, len(s) - 8)
    p0 = s[j][1]
    # junk-listing guard: if baseline is a >10x outlier vs the series median,
    # walk forward to the nearest sane point (typo/flash asks are not market moves)
    if not p0 or p0 < 0.1 * med or p0 > 10 * med:
        p0 = None
        for k in range(j, len(s) - 1):
            v = s[k][1]
            if v and 0.1 * med <= v <= 10 * med:
                p0 = v; break
        if p0 is None: return None
    p1 = s[-1][1]
    if not p1: return None
    return round((p1 - p0) / p0 * 100, 1)

def movers_of_kind(kind):
    out = []
    for i in items:
        if i.get('series_kind') != kind: continue
        dl = delta7(i)
        if dl is not None and abs(dl) >= 0.05:
            out.append((i, dl))
    return out

movers = movers_of_kind('median')          # clean daily-median lines first
if len(movers) < 4:
    movers += movers_of_kind('lowest')    # fall back to lowest-ask lines only if thin
ups = sorted([x for x in movers if x[1] > 0], key=lambda x: -x[1])[:3]
dns = sorted([x for x in movers if x[1] < 0], key=lambda x: x[1])[:3]

c = sqlite3.connect(DB)
traded = []
for iid, n, s in c.execute("SELECT item_id, COUNT(*), SUM(sold) FROM listings "
                           "WHERE item_id IS NOT NULL GROUP BY item_id ORDER BY SUM(sold) DESC, COUNT(*) DESC LIMIT 5"):
    it = dict(by_id.get(iid) or {'name': str(iid)})
    it['_obs'], it['_sold'] = n, s or 0
    traded.append(it)

cen = d['totals'].get('census') or {}
gate = d['totals'].get('gate') or {}
now = datetime.datetime.now(datetime.timezone.utc)

W = H = 1080
img = Image.new('RGB', (W, H), BG)
dr = ImageDraw.Draw(img)

# ---- header ----
dr.text((28, 22), 'MSCW DAILY MARKET ANNOUNCEMENT', font=f(31, True), fill=TXT)
dr.text((28, 68), now.strftime('%A, %b %d %Y · %H:%M UTC').upper(), font=f(15), fill=DIM)
stats = (f"CENSUS {cen.get('census_all','—')} OBS · {cen.get('census_settled','—')} SETTLED · "
         f"BOARD {gate.get('board_count', len(d['items']))}/100 · "
         f"{d['totals']['for_sale']} ASKS / {d['totals']['wanted']} BIDS LIVE")
tw = dr.textlength(stats, font=f(14, True))
dr.text((W - 28 - tw, 70), stats, font=f(14, True), fill=AMBER)
dr.line([(0, 104), (W, 104)], fill=LINE, width=2)

# ---- quadrants ----
GX, GY, GAP = 20, 120, 16
QW = (W - GX * 2 - GAP) // 2
QH = (H - GY - 74 - GAP) // 2

def trunc(s, fnt, maxw):
    if dr.textlength(s, font=fnt) <= maxw: return s
    while s and dr.textlength(s + '…', font=fnt) > maxw: s = s[:-1]
    return s + '…'

def quadrant(qx, qy, title, tcol, rows):
    dr.rounded_rectangle([qx, qy, qx + QW, qy + QH], radius=10, fill=PANEL, outline=LINE, width=1)
    dr.text((qx + 18, qy + 14), title, font=f(19, True), fill=tcol)
    dr.line([(qx + 14, qy + 48), (qx + QW - 14, qy + 48)], fill=LINE, width=1)
    n = len(rows) or 1
    rh = min(64, (QH - 66) // n)
    y = qy + 56
    name_f, num_f, sub_f = f(17), f(18, True, True), f(12.5)
    for r in rows:
        kind = r.get('kind', 'item')
        if kind == 'blank':
            dr.text((qx + 18, y + 8), r.get('text', ''), font=f(14), fill=DIM)
            y += rh; continue
        it = r['it']
        nm = trunc(it.get('name') or '?', name_f, QW - 250)
        dr.text((qx + 18, y + 6), nm, font=name_f, fill=TXT)
        price = r.get('price', best_price(it))
        pw = dr.textlength(price, font=num_f)
        dr.text((qx + QW - 20 - pw, y + 5), price, font=num_f, fill=r.get('pcol', TXT))
        sub = r.get('sub')
        if sub:
            dr.text((qx + 18, y + 31), sub[0], font=sub_f, fill=sub[1])
        dl = r.get('delta')
        if dl is not None:
            if dl == 0:
                dtxt, dcol = '0.0%', DIM
            else:
                dtxt = ('▲+' if dl > 0 else '▼') + f'{dl:.1f}%'
                dcol = GREEN if dl > 0 else RED
            dw = dr.textlength(dtxt, font=f(14, True))
            dr.text((qx + QW - 20 - dw, y + 31), dtxt, font=f(14, True), fill=dcol)
        y += rh
        dr.line([(qx + 14, y - 4), (qx + QW - 14, y - 4)], fill=(24, 29, 40), width=1)

def n_label(it):
    n24 = it.get('samples') or 0; nall = it.get('samples_all') or 0
    return f'n={n24}/24h · {nall} all' if nall else (f'n={n24}/24h' if n24 else 'ask only')

# Q1 SCROLLS
rows = []
for it in scrolls[:5]:
    rows.append({'it': it, 'sub': (f"{it.get('sold7d') or 0} SOLD 7D · {n_label(it)}", DIM),
                 'delta': it.get('delta_pct') if it.get('delta_src') == 'daily_series' else None})
if not rows: rows = [{'kind': 'blank', 'text': 'no scroll listings observed today'}]
quadrant(GX, GY, 'SCROLLS — most active', AMBER, rows)

# Q2 WEAPONS
rows = []
for it in weapons[:5]:
    rows.append({'it': it, 'sub': (f"{(it.get('category') or '').upper()} · {it.get('sold7d') or 0} SOLD 7D · {n_label(it)}", DIM),
                 'delta': it.get('delta_pct') if it.get('delta_src') == 'daily_series' else None})
if not rows: rows = [{'kind': 'blank', 'text': 'no weapon listings observed today'}]
quadrant(GX + QW + GAP, GY, 'WEAPONS — most active', ACCENT, rows)

# Q3 MOVERS
rows = []
for it, dl in ups + dns:
    rows.append({'it': it, 'price': best_price(it),
                 'sub': ('7D SERIES MOVE · ' + n_label(it), DIM), 'delta': dl})
if not rows: rows = [{'kind': 'blank', 'text': 'no multi-day series moves available yet'}]
quadrant(GX, GY + QH + GAP, 'MOVERS — 7-day change', GREEN, rows)

# Q4 MOST TRADED (settled)
rows = []
for it in traded:
    rows.append({'it': it, 'price': best_price(it),
                 'sub': (f"{it['_sold']} SETTLED SALES · {it['_obs']} OBS", GREEN),
                 'pcol': TXT})
if not rows: rows = [{'kind': 'blank', 'text': 'no settled sales recorded yet'}]
quadrant(GX + QW + GAP, GY + QH + GAP, 'MOST TRADED — settled sales', GREEN, rows)

# ---- footer ----
fy = H - 52
dr.line([(0, fy - 10), (W, fy - 10)], fill=LINE, width=2)
foot1 = f"GATE: \u22655 settled (all-time) OR \u22655 listings/7d \u00b7 prices are ask stats unless marked SETTLED \u00b7 source: kerning.gg (crawl-permitted)"
foot2 = 'Stats computed independently \u00b7 Not affiliated with Nexon \u00b7 No RMT \u00b7 mscw-ticker.vercel.app'
dr.text((28, fy), trunc(foot1, f(12.5), W - 56), font=f(12.5), fill=DIM)
dr.text((28, fy + 22), trunc(foot2, f(12.5), W - 56), font=f(12.5), fill=(100, 108, 125))

img.save(OUT, optimize=True)
print('saved', OUT, os.path.getsize(OUT), 'bytes')
print('scrolls:', [i.get('name') for i in scrolls[:5]])
print('weapons:', [i.get('name') for i in weapons[:5]])
print('movers up/dn:', [(i.get('name'), dl) for i, dl in ups + dns])
print('traded:', [(i.get('name'), i.get('_sold')) for i in traded])
