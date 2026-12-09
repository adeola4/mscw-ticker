# Nexon wire + Kerning live quotes

Two sources, both structured. Neither needs a scraper.

## Nexon official news (Classic World)

```
GET https://g.nexonstatic.com/maplestory/cms/v1/news      -> JSON array, ~470 items
item: { id, name, summary, category, liveDate, isMSCW }
```

- The public page `https://www.nexon.com/maplestory/news/mscw` is a JS shell: raw HTML is ~3.7 KB with
  zero article links. The payload lives on Nexon's static CDN.
- Filter `isMSCW == true` for Classic World. Observed split: maintenance 13, general 23, sale 7,
  update 2, events 1.
- Article URL: `https://www.nexon.com/maplestory/news/<category>/<id>` (verified resolving).
- Dedupe on Nexon's own `id`. Store `(id, name, category, live_date, posted)` in SQLite.
- **First run must baseline**: insert all existing rows with `posted=0`, post nothing, log the count.
- Ping a role only for `update` / `maintenance` categories, and only for items newer than the baseline;
  everything else posts quietly to the news channel.

## Kerning Exchange (prices, listings)

Raw `curl` and Playwright's default headless UA both get `403`. Use a desktop Chrome `user_agent`
on the Playwright context.

### Search / listings

```
GET /api/smega-page?size=N&q=<urlencoded {"kind":null,"market":null,"words":["Steely"],
    "job":null,"sort":"new","minLevel":null,"maxLevel":null,"page":0}>
-> { rows: [ { ign, item:{id,name,...}, kind:"sell"|"buy", buyout, mid, times,
              item_id, last_seen_at } ] }
```

This is also the cheapest name→item-id resolver: filter `words` and read `item_id`.

### Item id resolution by probing

```
GET /item/<id>-x   ->  <title><Item Name>: price and listings | MapleStory Classic</title>
```

Known ids in this family: `2040800` Gloves Attack Lesser · `2040801` Gloves Attack Intermediate ·
`2040802` Gloves Attack Greater · `2040803`/`2040807` Chaos · `2040804` Gloves Magic Attack Lesser ·
`2040805` Magic Attack Intermediate · `2040806` Magic Attack Greater · `4010000` Bronze Ore ·
`4010001` Iron Ore · `4010002` Mithril Ore · `2070005` Steely Throwing Knives ·
`1112223` Ink-and-Wash Painting Name Tag Ring.

### What the item page actually says

Rendered innerText contains, in order:

```
Selling              7-day median 11m   77 players
Buying               7-day median 10m   47 players
Lowest asking        24 hours       11m   <ign> · <age>
Smegas               <n> in 30 days

<Selling {n} / Buying {n} / Recently sold {n}>   <- counts block, no spaces in raw text
```

Mapping used by the announcement cards:

| Card field | Source line |
|---|---|
| MEDIAN price | `7-day median` under Selling |
| LOWEST price | `Lowest asking 24 hours` |
| obs | `<n> in 30 days` (smegas) |
| settled | `Recently sold <n>` |
| listed now | `Selling <n>` from the counts block |

Scrape by line index, not by a whole-page regex: find the label line, then parse the next 1–2 lines.
Money parser must handle `11m`, `1.49m`, `237,500`, `12.3m`; anything unparsed stays `None` so the
card prints an em dash rather than a fabricated number.

The history endpoint `/api/smega-history?v=3&item=<id>&at=<iso>` returns `{v, t0, names:[...],
rows:[[...]]}` where `rows` is a dense numeric grid with no published column meaning. Don't decode
it blind — the rendered page already exposes every figure the cards need.

## Render pipeline (card grid → PNG)

1. `scripts/tape_live.py` — Playwright, desktop UA, one item page per card, writes `data/market_input.json`
   shaped `{generated, footer, items:[{name,label,label_date,price,obs,settled,listed,icon}]}`.
2. `scripts/render_tape.py` — builds HTML from inline CSS, `page.set_content`, screenshot `body` at
   `device_scale_factor=2`, 1180 px grid (3-up row, third card wider, then 2-up).
3. Post the PNG; never hand-edit a rendered number.

Run both as modules: `python -m scripts.tape_live`, `python -m scripts.render_tape`.
