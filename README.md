# MSCW Ticker — MapleStory Classic World market-data pipeline

$0 live market board for MapleStory Classic World (Windia), built entirely from
crawl-permitted public sources. Every published number carries its sample size;
nothing is presented as a market price without transaction evidence.

**Live board:** https://mscw-ticker.vercel.app
**Data feed:** https://github.com/adeola4/mscw-ticker-data (`data.json`, 15-min cadence)

## What it does

- `aggregate.py` — parses the kerning.gg home feed (Next.js RSC payload), upserts a
  listing census, applies the sample gate, writes `data.json` + 14-day rolling history
- `census.py` — SQLite listing ledger deduped by listing UUID: every listing ever seen,
  first-seen timestamp, sell/buy kind, settled-sale flag. This is the sample-size engine:
  depth comes from accumulation, not from scraping more sites
- `enrich.py` — per-item pages: 90-day price series, settled flags, listing depth;
  backfills each item's full listing history into the census
- `catalog.py` — full-catalog crawl (~1,517 items) via the sitemap, 2s/item courtesy delay
- `update.sh` — cron wrapper: aggregate → commit → push

## Renderers (announcement images, 1080px, live data, zero hand-editing)

- `item_grid.py` — **Daily Item Announcement**: 2×2 grid, top-left split in half (5 items).
  Each box: item name → pixel-art icon in an inventory slot → latest price with series kind
  (MEDIAN/LOWEST), as-of date, and census evidence counts
- `grid_board.py` — four-quadrant market announcement: scrolls / weapons / 7-day movers /
  most-traded-by-settled-sales
- `tape_board.py` — 1080×1920 story-format daily tape
- `board_grid.py` — strict five-card board: median-only, ≥2 independent desks, ≥100 live listings

Sample renders: `item_grid.png`, `grid_board.png`.

## Data-integrity rules (non-negotiable, user-mandated)

1. **Sample gate** — a board seat requires ≥5 settled sales (all-time) OR ≥5 observed
   listings in a rolling 168h. Sub-gate items go to a visible watchlist, never priced as markets.
2. **Every median shows its n=** — labeled confidence beats fake precision.
3. **Movers** come from median-kind series only, with a junk-listing guard
   (baseline outside 0.1×–10× of the series median is walked forward). One typo ask
   can never fabricate a mover.
4. **A lowest ask is never a headline price** — it describes one seller, not the market.
5. **Source posture** — kerning.gg is the parsed feed (robots permits). maplestory.watch and
   MeowDB are never fetched by scripts. Polite rate limits protect the one legal source.
6. **No RMT** — no real-money-trading facilitation anywhere. Attribution, ask-vs-settled
   distinction, and no-RMT lines ship in every footer.

## Skill

`skill/` contains the full agent skill (`SKILL.md` + `references/`) — the operations runbook:
feed-parsing mechanics (RSC payloads, pointer dereferencing, UA rotation), the Nexon news
JSON wire, kerning's hidden API endpoints, meso-dollar valuation discipline, listing-level
forensics, and render-QA rules. Drop the folder into your agent's skills directory.

## Requirements

Python 3.11+, Pillow (renders), sqlite3 (stdlib). Vercel CLI for site deploys. No API keys, no paid services.

## License

MIT — see LICENSE. Not affiliated with Nexon. Item icons © their sources; pixel icons supplied by the operator.
