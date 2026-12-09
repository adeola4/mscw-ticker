# Meso's dollar value — the corner model, and why it is currently unpublished

Used by any answer to "what is meso actually worth" and by the `~/mscw-watch/` generators.

## Status: no number is confirmed

Nexon sells **NX** at a fixed $1 per 1,000 and never sells meso. The meso side of the conversion is
players buying cash items and reselling them in the Free Market — player-set, floating, inconsistent.
Two candidate framings have been produced and both were rejected by the operator:

- An implied "Nexon charges $X per million for meso" reading — wrong, because Nexon has no meso price.
- A **30,000 meso per 1,000 NX** reading and everything derived from it. Verdict: *inverted* —
  "it's the other way around". No replacement rate has been stated.

**Therefore: print no implied $/M, no spread, and no crossover until the operator states the rate
verbatim in-thread.** Null the constant, keep the formula in code, and label the output unconfirmed.
When a rate does arrive, record it as a dated observation and quote it with its date.

## The corners

| Corner | Who sets it | Does it move |
|---|---|---|
| NPC price | the game | never — a constant, so it only measures *relative* prices |
| NX price | Nexon | fixed: $1 per 1,000 NX |
| NX → meso rate | players reselling cash items | floats, inconsistent, currently unconfirmed |
| Reseller USD rate | gold sellers | moves with supply, quoted per 100k |

There is no official meso price at any point in this model.

## Formulas (apply only to an operator-stated rate)

```
implied_usd_per_million    = 1_000_000 / (meso_per_1000nx / nx_usd_per_1000)
gold_usd_per_million       = gold_usd_per_100k * 10
crossover_meso_per_1000nx  = 1_000_000 / gold_usd_per_million * nx_usd_per_1000
```

The crossover is the durable quantity: it is the rate at which the cash-shop route stops being the
cheaper one, so it survives the next reading. The spread does not.

## What is worth publishing instead

- **The board**: item, latest series point, movement against the previous point *with the interval
  printed*, and the evidence counts (observations / settled / listed now). No dollar figures.
- **The crossover**, once a rate exists, as the one number that decides which route is cheaper.
- **The why.** The operator's actual ask is causal: when a market sits still while it should be
  climbing, explain the mechanism — posted quotes not repricing, no clearing trades at depth,
  supply walls, attention moving elsewhere. Item prices are inputs, not the product.

## Failure modes seen

- Calling a player-set rate Nexon's price.
- Publishing a rate the operator has already contradicted. Strip it from every template in the same
  turn — an annotated stale number still ships in the video.
- Treating the rate as stable enough for a headline without a date.
- Mixing the two percentage directions in one sentence (23% above vs 19% below): both are arithmetically
  right and together they read as a contradiction.
- Reviving the **"basket"** (a fixed meso shopping list). It was our construct, not a market object, and
  it was retired as meaningless. Use one real item's price if an effort comparison is needed.
- Using an NPC-ratio "debasement index" as the headline: NPC prices are constants, so all movement sits
  on the item side and the index says nothing about meso's value.
- Reading a flat percentage column as a settled market without checking the newest series point — a
  stopped series and a sticky market produce the same zeros.
