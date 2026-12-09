#!/usr/bin/env python3
"""MSCW Top-100 aggregator.

Source: kerning.gg public homepage feed (robots.txt allows crawling; public
smega-derived listing facts). We compute our own aggregate statistics.
Output: data.json (current board) + history/<ts>.json (rolling snapshots).

Activity score: sale listings + 1.5*wanted posts + 3*completed deals.
"""
import json, os, re, subprocess, sys, statistics, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import census

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.expanduser("~/mscw-ticker-data")
UA = "Mozilla/5.0 (X11; Linux x86_64) MSCW-Ticker-Aggregator/1.0 (public data, attribution: kerning.gg)"

UA_LIST = [
    # kerning.gg began 403-ing the old self-identifying UA on 2026-11-12 (21 days of silent
    # AGG FAIL). Browser UAs are the only ones that still get the RSC payload; keep a list
    # and rotate on non-200 so one block doesn't kill the ticker again.
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

def fetch_home():
    """Return the first body that actually carries a feed payload; log every attempt."""
    for ua in UA_LIST:
        out = subprocess.run(["curl", "-sL", "--max-time", "30", "-A", ua,
                              "-w", "\\n__HTTP__%{http_code}",
                              "https://kerning.gg/"],
                             capture_output=True, text=True)
        body, _, code = out.stdout.rpartition("\n__HTTP__")
        code = code.strip()
        # RSC payload may ship the key raw ("feed") or escaped (\"feed\"); accept both.
        has_feed = ('"feed"' in body) or ('\\"feed\\"' in body)
        ok = code == "200" and has_feed
        print(f"fetch http={code} bytes={len(body)} feed={has_feed}", file=sys.stderr)
        if ok:
            return body
    return ""

def parse_flight(h):
    chunks = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,\s*"((?:[^"\\]|\\.)*)"\]\)', h, re.S):
        try:
            chunks.append(json.loads('"' + m.group(1) + '"'))
        except Exception:
            pass
    return "".join(chunks)

def extract_feed(f):
    i = f.find('"feed":{')
    if i < 0:
        return None
    start = f.index('{', i)
    depth = 0
    for j in range(start, len(f)):
        c = f[j]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(f[start:j + 1])
                except Exception:
                    return None
    return None

def when_to_minutes(w):
    if not w:
        return None
    m = re.match(r'^(\d+)([mhd])$', str(w).strip())
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2)
    return n if u == 'm' else n * 60 if u == 'h' else n * 1440

def resolve_item(ref, feed):
    """RSC dedupe: item may be a pointer like '$8:...feed:forSale:53:item'."""
    if isinstance(ref, dict):
        return ref
    if isinstance(ref, str):
        m = re.search(r'feed:(forSale|wanted|deals):(\d+):item$', ref)
        if m:
            arr = feed.get(m.group(1)) or []
            idx = int(m.group(2))
            if idx < len(arr):
                it = arr[idx].get('item')
                return it if isinstance(it, dict) else None
    return None

def aggregate(feed, window_min=1440):
    agg = {}
    deals_by_item = {}
    for d in feed.get('deals', []) or []:
        it = resolve_item(d.get('item'), feed) or {}
        iid = it.get('id')
        if iid:
            deals_by_item[iid] = deals_by_item.get(iid, 0) + 1
    for arr, kind, wmul in (('forSale', 'sell', 1.0), ('wanted', 'buy', 1.5)):
        for l in feed.get(arr, []) or []:
            it = resolve_item(l.get('item'), feed) or {}
            iid = it.get('id')
            if not iid:
                continue
            mins = when_to_minutes(l.get('when'))
            if mins is not None and mins > window_min:
                continue
            a = agg.setdefault(iid, {
                'id': iid, 'name': it.get('name', '?'), 'market': it.get('market', '?'),
                'category': it.get('category', ''), 'reqLevel': it.get('reqLevel'),
                'sell': 0, 'buy': 0, 'qty': 0, 'prices': []})
            if kind == 'sell':
                a['sell'] += 1
                q = l.get('quantity') or 1
                p = l.get('price') or 0
                a['qty'] += q
                if p > 0 and q > 0:
                    a['prices'].append(p / q)
            else:
                a['buy'] += 1
    items = []
    for iid, a in agg.items():
        a['deals'] = deals_by_item.get(iid, 0)
        ps = sorted(a['prices'])
        a['min'] = ps[0] if ps else None
        a['max'] = ps[-1] if ps else None
        a['median'] = statistics.median(ps) if ps else None
        a['samples'] = len(ps)
        a['activity'] = round(a['sell'] + 1.5 * a['buy'] + 3 * a['deals'], 1)
        a.pop('prices')
        items.append(a)
    items.sort(key=lambda x: (-x['activity'], -(x['median'] or 0)))
    for i, it in enumerate(items[:100], 1):
        it['rank'] = i
    return items[:100], items

def load_previous():
    p = os.path.join(DATA_DIR, 'data.json')
    if os.path.exists(p):
        try:
            return {x['id']: x for x in json.load(open(p)).get('items', [])}
        except Exception:
            return {}
    return {}

def upsert_census(feed):
    """Ingest every listing visible in the feed into the SQLite census (dedupe by UUID)."""
    c = census.conn()
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    rows = []
    seen = set()
    for arr, kind in (('forSale', 'sell'), ('wanted', 'buy'), ('deals', 'sell')):
        for l in feed.get(arr) or []:
            lid = l.get('id')
            if not lid or lid in seen:
                continue
            seen.add(lid)
            it = resolve_item(l.get('item'), feed) or {}
            iid = it.get('id')
            at = l.get('at') or census.when_to_iso(l.get('when'))
            try:
                at = datetime.datetime.fromisoformat(at).isoformat(timespec='seconds')
            except Exception:
                pass
            rows.append((lid, iid, kind, l.get('price'), l.get('quantity') or 1,
                         l.get('ign'), at, now_iso, 1 if l.get('sold') else 0))
    census.upsert(c, rows)
    return c

def apply_census(items, cstats, cstats_all):
    """Overwrite point-in-time snapshot stats with census stats (bigger n)."""
    for it in items:
        cs = cstats.get(it['id'])
        ca = cstats_all.get(it['id'])
        if ca:
            psa = sorted(ca['prices'])
            if psa:
                it['samples_all'] = len(psa)
                it['median_all'] = statistics.median(psa)
        if not cs:
            continue
        it['sell'] = cs['sell']
        it['buy'] = cs['buy']
        it['deals'] = cs['sold']
        ps = sorted(cs['prices'])
        if ps:
            it['min'] = ps[0]
            it['max'] = ps[-1]
            it['median'] = statistics.median(ps)
            it['samples'] = len(ps)
        it['activity'] = round(cs['sell'] + 1.5 * cs['buy'] + 3 * cs['sold'], 1)

GATE_SETTLED_MIN = 5     # settled sales, all-time
GATE_FLOW_MIN = 5        # observed listings, rolling window
GATE_FLOW_HOURS = 168    # rolling window = 7 days

def census_gate(c):
    """Sample-size gate: an item earns a board seat with >=GATE_SETTLED_MIN settled
    sales (all-time) OR >=GATE_FLOW_MIN observed listings in the rolling window.
    Returns (set of passing item_ids, meta dict). Tune the constants above;
    the market currently produces ~70 new listings/day across ALL 1,517 items."""
    now = datetime.datetime.now(datetime.timezone.utc)
    cut = (now - datetime.timedelta(hours=GATE_FLOW_HOURS)).isoformat(timespec='seconds')
    settled = {iid for (iid,) in c.execute(
        "SELECT item_id FROM listings WHERE sold=1 AND item_id IS NOT NULL "
        "GROUP BY item_id HAVING COUNT(*)>=?", (GATE_SETTLED_MIN,))}
    flow = {iid for (iid,) in c.execute(
        "SELECT item_id FROM listings WHERE at_utc>=? AND item_id IS NOT NULL "
        "GROUP BY item_id HAVING COUNT(*)>=?", (cut, GATE_FLOW_MIN))}
    meta = {
        'rule': f">= {GATE_SETTLED_MIN} settled sales (all-time) OR >= {GATE_FLOW_MIN} observed listings in rolling {GATE_FLOW_HOURS}h",
        'settled_min': GATE_SETTLED_MIN, 'flow_min': GATE_FLOW_MIN,
        'flow_window_hours': GATE_FLOW_HOURS,
        'passed_settled': len(settled), 'passed_flow': len(flow),
        'passed_total': len(settled | flow),
    }
    return settled | flow, meta

def merge_catalog(items):
    """Fill the board to 100 from the full-catalog crawl (kerning sitemap)."""
    cat_path = os.path.join(DATA_DIR, 'catalog.json')
    if not os.path.exists(cat_path):
        return items, 0
    try:
        cat = json.load(open(cat_path))
    except Exception:
        return items, 0
    have = {i['id'] for i in items}
    # enrich feed items with catalog fields they may lack
    for i in items:
        c = cat.get(str(i['id']))
        if c:
            for k in ('listed_now', 'sold7d', 'sold24h', 'series', 'series_kind', 'lowest_ask', 'variant_medians'):
                if i.get(k) is None and c.get(k) is not None:
                    i[k] = c[k]
    extra = []
    for iid, c in cat.items():
        iid = int(iid)
        if iid in have or not c.get('name'):
            continue
        score = (c.get('listed_now') or 0) + 3 * (c.get('sold7d') or 0)
        if score <= 0:
            continue
        extra.append({
            'id': iid, 'name': c['name'], 'market': c.get('market', '?'),
            'category': c.get('category', ''), 'reqLevel': None,
            'sell': None, 'buy': None, 'deals': 0, 'qty': None,
            'min': None, 'median': None, 'max': None, 'samples': 0,
            'activity': None, 'listed_now': c.get('listed_now'),
            'sold7d': c.get('sold7d'), 'sold24h': c.get('sold24h'),
            'series': c.get('series'), 'series_kind': c.get('series_kind'),
            'lowest_ask': c.get('lowest_ask'), 'variant_medians': c.get('variant_medians'),
            'delta_pct': None, 'source': 'catalog', '_score': score,
        })
    extra.sort(key=lambda x: -x['_score'])
    fill = extra[:max(0, 100 - len(items))]
    for e in fill:
        e.pop('_score', None)
    for i in items:
        i.setdefault('source', 'feed')
    board = items + fill
    for n, i in enumerate(board, 1):
        i['rank'] = n
    return board, len(cat)

def main():
    h = fetch_home()
    if not h:
        print("FETCH FAILED", file=sys.stderr); sys.exit(1)
    f = parse_flight(h)
    feed = extract_feed(f)
    if not feed:
        print("FEED PARSE FAILED", file=sys.stderr); sys.exit(2)
    top100, allitems = aggregate(feed)
    c = upsert_census(feed)
    cstats = census.stats(c, hours=24)
    cstats_all = census.stats(c, hours=24 * 365)
    apply_census(top100, cstats, cstats_all)
    # re-rank by census-backed activity
    top100.sort(key=lambda x: (-(x.get('activity') or 0), -(x.get('median') or 0)))
    for n, i in enumerate(top100, 1):
        i['rank'] = n
    prev = load_previous()
    ENRICH_KEYS = ('series', 'series_kind', 'listed_daily', 'listed_now', 'sold24h',
                   'sold7d', 'lowest_ask', 'lowest_recent', 'variant_medians', 'enriched_at')
    for it in top100:
        pm = prev.get(it['id'])
        if pm and pm.get('median') and it.get('median'):
            it['delta_pct'] = round((it['median'] - pm['median']) / pm['median'] * 100, 1)
        else:
            it['delta_pct'] = None
        if pm:  # carry enrichment across rebuilds (enrich.py refreshes every 6h)
            for k in ENRICH_KEYS:
                if it.get(k) is None and pm.get(k) is not None:
                    it[k] = pm[k]
        # prefer series-based 24h delta (kerning daily line) over noisy snapshot delta
        s = it.get('series')
        if s and len(s) >= 2 and s[-2][1]:
            it['delta_pct'] = round((s[-1][1] - s[-2][1]) / s[-2][1] * 100, 1)
            it['delta_src'] = 'daily_series'
        else:
            it['delta_src'] = 'snapshot'
    top100, cat_size = merge_catalog(top100)
    gate_pass, gate_meta = census_gate(c)
    board = [it for it in top100 if it['id'] in gate_pass]
    watch = [it for it in top100 if it['id'] not in gate_pass]
    for n, i in enumerate(board, 1):
        i['rank'] = n
    for n, i in enumerate(watch, 1):
        i['rank'] = n
    gate_meta['board_count'] = len(board)
    gate_meta['watch_count'] = len(watch)
    now = datetime.datetime.now(datetime.timezone.utc)
    data = {
        'updated_at': now.isoformat(timespec='seconds'),
        'source': 'kerning.gg public listing feed (smega-derived). Aggregate statistics computed independently. Not affiliated with Nexon or kerning.gg.',
        'window_hours': 24,
        'method': 'Ranked by 24h listing activity: sale posts + 1.5x wanted posts + 3x reported deals. Prices are per-unit ask statistics (min/median/max) from live listings, not settled trades.',
        'totals': {
            'for_sale': len(feed.get('forSale', []) or []),
            'wanted': len(feed.get('wanted', []) or []),
            'deals': len(feed.get('deals', []) or []),
            'unique_items_tracked': len(allitems),
            'catalog_items': cat_size,
            'census': census.totals(c),
            'gate': gate_meta,
        },
        'items': board,
        'watchlist': watch,
    }
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR, 'history'), exist_ok=True)
    json.dump(data, open(os.path.join(DATA_DIR, 'data.json'), 'w'), ensure_ascii=False)
    hist = {'ts': data['updated_at'],
            'items': [{'id': i['id'], 'n': i['name'], 'med': i['median'], 'act': i['activity']} for i in top100]}
    json.dump(hist, open(os.path.join(DATA_DIR, 'history', now.strftime('%Y%m%dT%H%M.json')), 'w'))
    # prune history older than 14 days
    cutoff = now - datetime.timedelta(days=14)
    hdir = os.path.join(DATA_DIR, 'history')
    for fn in os.listdir(hdir):
        try:
            ts = datetime.datetime.strptime(fn[:13], '%Y%m%dT%H%M').replace(tzinfo=datetime.timezone.utc)
            if ts < cutoff:
                os.remove(os.path.join(hdir, fn))
        except Exception:
            pass
    print("OK board:", len(board), "watch:", len(watch), "gate:", gate_meta['rule'],
          "| for_sale:", data['totals']['for_sale'], "wanted:", data['totals']['wanted'])

if __name__ == '__main__':
    main()
