#!/usr/bin/env python3
"""MSCW full-catalog crawler — kerning.gg item universe (sitemap: ~1,517 items).

Crawls every item page at a polite delay, extracts per-item market stats,
writes ~/mscw-ticker-data/catalog.json  {item_id: {...stats}}.
aggregate.py merges catalog.json into the board so the Top 100 is ranked
across the WHOLE catalog, not just the homepage feed window.

Run nightly via cron. ~50 min at 2s delay.
"""
import json, os, re, subprocess, sys, time, datetime

CAT = os.path.expanduser("~/mscw-ticker-data/catalog.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) MSCW-Ticker-Aggregator/1.0 (public data, attribution: kerning.gg)"
DELAY = float(os.environ.get("MSCW_DELAY", "2.0"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from enrich import fetch, parse_item, flight  # reuse parsers
import census

def sitemap_ids():
    h = fetch("https://kerning.gg/sitemap.xml")
    ids = []
    for m in re.finditer(r'<loc>https://kerning\.gg/item/(\d+)[^<]*</loc>', h):
        ids.append(int(m.group(1)))
    return sorted(set(ids))

def main():
    ids = sitemap_ids()
    if not ids:
        print("SITEMAP FETCH FAILED", file=sys.stderr); sys.exit(1)
    old = {}
    if os.path.exists(CAT):
        try:
            old = json.load(open(CAT))
        except Exception:
            old = {}
    # resume support: skip items crawled <20h ago unless --force
    force = '--force' in sys.argv
    now = datetime.datetime.now(datetime.timezone.utc)
    todo = []
    for i in ids:
        e = old.get(str(i))
        if force or not e:
            todo.append(i); continue
        try:
            at = datetime.datetime.fromisoformat(e['crawled_at'])
            if (now - at).total_seconds() > 20 * 3600:
                todo.append(i)
        except Exception:
            todo.append(i)
    print(f"catalog: {len(ids)} items, {len(todo)} to crawl", file=sys.stderr)
    out = old
    ok = fail = 0
    c = census.conn()
    for n, iid in enumerate(todo):
        try:
            h = fetch(f"https://kerning.gg/item/{iid}")
            if not h or len(h) < 5000:
                fail += 1; time.sleep(DELAY); continue
            info = parse_item(h)
            rows = info.pop('_rows', [])
            rows = [(r[0], iid) + tuple(r[2:]) for r in rows]
            census.upsert(c, rows)
            # grab name/market from flight if we don't have it yet
            if 'name' not in info:
                f = flight(h)
                m = re.search(r'"item":\{"id":%d,"name":"((?:[^"\\]|\\.)*)","category":"([^"]*)","type":"[^"]*","market":"([^"]*)"' % iid, f)
                if m:
                    info['name'] = json.loads('"%s"' % m.group(1))
                    info['category'] = m.group(2)
                    info['market'] = m.group(3)
            prev = out.get(str(iid), {})
            info['name'] = info.get('name') or prev.get('name') or f"item-{iid}"
            info['market'] = info.get('market') or prev.get('market') or '?'
            info['category'] = info.get('category') or prev.get('category') or ''
            info['crawled_at'] = now.isoformat(timespec='seconds')
            out[str(iid)] = info
            ok += 1
        except Exception as e:
            fail += 1
            print(f"  {iid}: {e}", file=sys.stderr)
        if (n + 1) % 100 == 0:
            json.dump(out, open(CAT, 'w'))
            print(f"  checkpoint {n+1}/{len(todo)} ok={ok} fail={fail}", file=sys.stderr)
        time.sleep(DELAY)
    json.dump(out, open(CAT, 'w'))
    print(f"CATALOG DONE total={len(out)} ok={ok} fail={fail}")

if __name__ == '__main__':
    main()
