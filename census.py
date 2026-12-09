#!/usr/bin/env python3
"""Listing census: every listing we ever observe, deduped by UUID, in SQLite.

This is the sample-size fix. Instead of a point-in-time snapshot (~300
listings), we accumulate a rolling census:
  - every 15-min feed snapshot upserts all listings (dedupe by id)
  - every item-page crawl (enrich/catalog) upserts that item's FULL listing
    history (weeks deep, with settled flags)
=> per-item stats computed over every unique listing observed, not one frame.

Same upstream every provider reads (public smegas/FM) — built from the
crawl-permitted source. No backdoor needed.
"""
import sqlite3, os, re, datetime, statistics

DB = os.path.expanduser("~/mscw-ticker-data/listings.db")

def conn():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS listings(
        id TEXT PRIMARY KEY, item_id INTEGER, kind TEXT, price INTEGER, qty INTEGER,
        ign TEXT, at_utc TEXT, first_seen TEXT, sold INTEGER DEFAULT 0)""")
    c.execute("CREATE INDEX IF NOT EXISTS ix_item_at ON listings(item_id, at_utc)")
    return c

def when_to_iso(when, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    m = re.match(r'^(\d+)([mhd])$', str(when or '').strip())
    if not m:
        return now.isoformat(timespec='seconds')
    n, u = int(m.group(1)), m.group(2)
    mins = n if u == 'm' else n * 60 if u == 'h' else n * 1440
    return (now - datetime.timedelta(minutes=mins)).isoformat(timespec='seconds')

def upsert(c, rows):
    if not rows:
        return 0
    c.executemany(
        """INSERT INTO listings(id,item_id,kind,price,qty,ign,at_utc,first_seen,sold)
           VALUES(?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET sold=MAX(listings.sold, excluded.sold)""",
        rows)
    c.commit()
    return len(rows)

def stats(c, hours=24):
    """Per-item census stats over the trailing window."""
    now = datetime.datetime.now(datetime.timezone.utc)
    cut = (now - datetime.timedelta(hours=hours)).isoformat(timespec='seconds')
    out = {}
    q = ("SELECT item_id, kind, price, qty, sold FROM listings "
         "WHERE at_utc >= ? AND item_id IS NOT NULL")
    for iid, kind, price, qty, sold in c.execute(q, (cut,)):
        a = out.setdefault(iid, {'sell': 0, 'buy': 0, 'sold': 0, 'prices': []})
        if kind == 'sell':
            a['sell'] += 1
            if price and qty:
                a['prices'].append(price / qty)
        elif kind == 'buy':
            a['buy'] += 1
        if sold:
            a['sold'] += 1
    return out

def totals(c):
    n = c.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
    now = datetime.datetime.now(datetime.timezone.utc)
    cut = (now - datetime.timedelta(hours=24)).isoformat(timespec='seconds')
    d = c.execute("SELECT COUNT(*) FROM listings WHERE at_utc>=?", (cut,)).fetchone()[0]
    s = c.execute("SELECT COUNT(*) FROM listings WHERE sold=1").fetchone()[0]
    return {'census_all': n, 'census_24h': d, 'census_settled': s}
