# MSCW game-economy variables — where they come from and what they are

Needed because the product is *explanation*: without the game's own variables, any "why did this
price move" answer is just restating the price chart.

## Sourcing recipe (free, no API key)

1. `web_search` with `site:reddit.com r/MSClassicWorld <topic>` — e.g. `meso per hour`,
   `economy inflation meso sink`, `drop rate nerf bots`, `NX cash shop resell`.
2. `web_extract` the permalinks that carry numbers. Reddit's `.json` search returns **403** to a
   plain curl/UA from this host; the search-engine route works and includes top comments, which
   is where the actual figures sit (posts are usually opinion, comments carry the data).
3. Keep the source post title beside every variable. A variable with no community source is a
   guess and must be labelled as one.

## The variable set (community-sourced, treat as estimates not canon)

| Variable | Value | Why it matters | Source post |
|---|---|---|---|
| Raw meso from grinding, lv30–60 | ~100k meso/hr | floor on money creation at low level | "How did the OGs make meso" |
| Potion burn while training, 3rd job | ~5M meso/hr in NLC pots, 2–3× at 4th | the dominant sink; can exceed income | "MSClassic meta breaking features" |
| MP valuation in the economy | 2 mesos per MP; ~28 mesos per mob | sets the cost of every skill rotation | "You Are (Probably) Playing Classic Wrong" |
| Share of circulating meso from item sales | ~99% (drops ~1%) | **drop rate is the money printer, not farm speed** — a drop-rate change is monetary policy | "How do you think trading/economy will be" |
| Bots | flood commons (price down), push rares up (their meso goes to buyers) | explains divergence between item classes | "Bots" |
| Market structure | no auction house; most trades in Discord, invisible to every board | a "frozen" listed price may be a listing artifact, not a market | "Pre-Big Bang had an Auction House…" |
| Sinks | potions, SP/AP resets, 5% trade tax (proposed), Owl of Minerva (NX) | where meso leaves the system | several, cross-checked |
| Baseline | everyone starts at zero meso, so prices should climb as supply accumulates | the expectation a flat market is measured against | "How will MS classic start…" |

## How to use them

- Income vs burn is the first check: if a class of player earns 100k/hr and burns 5M/hr, they are
  net *sellers* of farmed loot and the price of what they farm must fall. That one ratio explains
  most "why is this cheap" questions better than any chart.
- Drop rate sits upstream of nearly all meso in circulation, so a price collapse across farmed
  goods has three candidates in order of likelihood: drop-rate change, craft/dupe flood, demand
  collapse from players out-growing the band. Name the order, then test with shop-level capture.
- Any NX→meso rate stays unconfirmed until the operator states it. Do not derive one from these
  variables — that exact derivation was rejected.
