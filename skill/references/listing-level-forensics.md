# Listing-level forensics — separating a dupe from a dump

Board aggregates carry price only. A price collapse has at least three causes that look identical
at aggregate resolution: a duplication bug, an unannounced drop/craft change, and ordinary dumping
by players who cannot see each other's stock. Shop-level capture separates them.

## Capture

`~/mscw-exchange/listings_watch.py` parses the `"shops":[...]` JSON array embedded in each mesos.gg
item page (`https://mesos.gg/en/market/<item_id>/`):

```json
{"channel":40,"mapId":80002018,"title":"scroll","perBundle":1,
 "quantity":1,"price":350000,"seenAt":1796307410}
```

- `channel` + `mapId` is the shop's stable identity (no owner name is published).
- `title` is player-written — a strong operator fingerprint when the same string recurs.
- `quantity` is the stock signal; `seenAt` is a unix second the site last observed it.
- Store one row per shop per run keyed `(run_ts, item_id, channel, map_id)`; 0.4s between items.

## The five signatures

| Signature | Query shape | Reads as |
|---|---|---|
| Undercut wall | share of shops within 1% of the modal price, per item | no price discovery; market snaps instead of sliding. 30–48% of shops on one number is common on scrolls |
| Supply burst | shops count between two runs up ≥50% and +5 absolute | stock arriving from somewhere other than normal drops |
| Stock jump | total `quantity` per item up >50% between runs | one holder or one operator stepping up |
| Billboard shop | price >10,000,000 on an item whose modal price is <1,000 | a sign, not an offer; exclude from any median |
| One operator, many shops | same `title` across ≥4 distinct `channel`s on one item | distribution by a single actor, not a market |

## Verdict discipline

- Fewer than three capture intervals: report the signature and the number, and say the call is
  provisional. One interval is a coincidence.
- A burst plus a flat price = a holder absorbing, not a flood. A burst plus a falling price = supply
  exceeding demand, still not proof of a dupe.
- The dupe print that actually holds up: the **same shop** re-listing the **same stock** after it
  disappeared, or quantity on a drop-scarce item stepping ~10× inside hours while its price holds.
- Never publish a dupe claim off one snapshot; Nexon never announces these, so a wrong call is
  unfalsifiable and expensive to retract.
