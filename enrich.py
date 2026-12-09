#!/usr/bin/env python3
"""MSCW ticker enrichment: per-item deep data from kerning.gg item pages.

kerning.gg robots.txt permits crawling public pages. We fetch /item/<id> for
each board item (rate-limited), and extract:
  - daily median/lowest series (90-day window, game launched Oct 21)
  - settled sales: sold24h / sold7d (listings flagged sold:true)
  - lowest current ask

Merges into ~/mscw-ticker-data/data.json (keeps aggregate.py's board intact).
Run every 6h via cron (100 items x 2.2s delay ~= 4 min).

SOURCE ARCHITECTURE (multi-provider averaging):
  SOURCES = [kerning]  <- live
  maplestory.watch     <- robots.txt explicitly forbids scripts + republishing;
                          permission route: their Discord (published in robots.txt)
  meowdb               <- ToS forbids scraping; Cloudflare-gated;
                          permission route: their Discord
  Composite price = mean of per-source medians once >1 source is authorized.
"""
import json, os, re, subprocess, sys, time, datetime

DATA = os.path.expanduser("~/mscw-ticker-data/data.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) MSCW-Ticker-Aggregator/1.0 (public data, attribution: kerning.gg)"
DELAY = 2.2

def fetch(url):
    r = subprocess.run(["curl", "-sL", "--max-time", "25", "-A", UA, url],
                       capture_output=True, text=True)
    return r.stdout

def flight(h):
    chunks = []
    for m in re.finditer(r'self\.__next_f\.push\(\[1,\s*"((?:[^"\\]|\\.)*)"\]\)', h, re.S):
        try:
            chunks.append(json.loads('"' + m.group(1) + '"'))
        except Exception:
            pass
    return "".join(chunks)

def balanced(f, key):
    i = f.find(key)
    if i < 0:
        return None
    start = f.index('{', i)
    depth = 0
    for j in range(start, len(f)):
        if f[j] == '{':
            depth += 1
        elif f[j] == '}':
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(f[start:j + 1])
                except Exception:
                    return None
    return None

def parse_item(h):
    f = flight(h)
    out = {}
    hist = balanced(f, '"history":{')
    if hist:
        ats = hist.get('at') or []
        lines = hist.get('lines') or {}
        allv = lines.get('all') or {}
        low = allv.get('lowest') or []
        listed = allv.get('listed') or []
        med = allv.get('median') or []
        def nn(a):
            return [x for x in a if x is not None]
        # daily series: prefer median, fall back to daily lowest
        base = med if nn(med) else low
        if nn(base):
            pairs = [[a, m] for a, m in zip(ats, base) if m is not None]
            out['series'] = pairs[-30:]          # [ms, price] last 30 pts
            out['series_kind'] = 'median' if nn(med) else 'lowest'
        if nn(listed):
            out['listed_daily'] = listed[-30:]   # daily listing counts
            out['listed_now'] = listed[-1]
        # newest non-null variant medians (stat-graded equips)
        vm = {}
        for k, v in lines.items():
            if k == 'all' or not isinstance(v, dict):
                continue
            mm = nn(v.get('median') or [])
            if mm:
                vm[k] = mm[-1]
        if vm:
            out['variant_medians'] = vm
        lows = nn(low)
        if lows:
            out['lowest_recent'] = lows[-1]
    # settled sales + census rows from listing records
    now = datetime.datetime.now(datetime.timezone.utc)
    now_s = now.isoformat(timespec='seconds')
    sold24 = sold7 = 0
    asks = []
    rows = []
    for lm in re.finditer(r'\{"id":"([0-9a-f-]{36})","kind":"(sell|buy)"(.*?)\}(?=,\{"id":"|\])', f):
        lid, kind, body = lm.group(1), lm.group(2), lm.group(3)
        pm = re.search(r'"price":(\d+)', body)
        qm = re.search(r'"quantity":(\d+)', body)
        am = re.search(r'"at":"([^"]+)"', body)
        sm = re.search(r'"sold":(true|false)', body)
        im = re.search(r'"ign":"((?:[^"\\]|\\.)*)"', body)
        if not am:
            continue
        try:
            at = datetime.datetime.fromisoformat(am.group(1))
        except Exception:
            continue
        sold_flag = 1 if (sm and sm.group(1) == 'true') else 0
        price = int(pm.group(1)) if pm else None
        qty = int(qm.group(1)) if qm else 1
        rows.append((lid, None, kind, price, qty, im.group(1) if im else None,
                     at.isoformat(timespec='seconds'), now_s, sold_flag))
        age_h = (now - at).total_seconds() / 3600
        if sold_flag:
            if age_h <= 24: sold24 += 1
            if age_h <= 168: sold7 += 1
        elif kind == 'sell' and age_h <= 24 and price and qty > 0:
            asks.append(price / qty)
    out['sold24h'] = sold24
    out['sold7d'] = sold7
    if asks:
        out['lowest_ask'] = min(asks)
    out['_rows'] = rows  # caller sets item_id + upserts into census
    return out

def main():
    d = json.load(open(DATA))
    items = d['items']
    n = int(sys.argv[1]) if len(sys.argv) > 1 else len(items)
    ok = fail = 0
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import census
    c = census.conn()
    for idx, it in enumerate(items[:n]):
        try:
            h = fetch(f"https://kerning.gg/item/{it['id']}")
            if not h or len(h) < 5000:
                fail += 1; continue
            info = parse_item(h)
            rows = info.pop('_rows', [])
            rows = [(r[0], it['id']) + tuple(r[2:]) for r in rows]
            census.upsert(c, rows)
            it.update({k: v for k, v in info.items() if v is not None})
            it['enriched_at'] = d['updated_at']
            ok += 1
        except Exception as e:
            fail += 1
            print(f"  {it.get('name')}: {e}", file=sys.stderr)
        time.sleep(DELAY)
    d['sources'] = {
        'kerning.gg': {'status': 'live', 'note': 'public feed + item pages, robots-permitted; settled-sale flags'},
        'maplestory.watch': {'status': 'pending_permission', 'note': 'robots.txt forbids scripts/republishing; inquiry Discord published in robots.txt'},
        'meowdb': {'status': 'pending_permission', 'note': 'ToS forbids scraping; Cloudflare-gated; inquiry via their Discord'},
    }
    d['composite_note'] = 'With one authorized source, displayed prices are that source. Composite = mean of per-source medians when additional sources are authorized.'
    json.dump(d, open(DATA, 'w'), ensure_ascii=False)
    print(f"ENRICH OK={ok} FAIL={fail}")

if __name__ == '__main__':
    main()
