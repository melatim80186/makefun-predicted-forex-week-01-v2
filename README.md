# One Tide Forex

[![make.fun](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/competitions/predicted-forex-week-01)
[![rank](https://make.fun/badge/predicted-forex-week-01/melatim80186/makefun-predicted-forex-week-01-v2/rank.svg)](https://make.fun/competitions/predicted-forex-week-01)
[![reward](https://make.fun/badge/predicted-forex-week-01/melatim80186/makefun-predicted-forex-week-01-v2/reward.svg)](https://make.fun/competitions/predicted-forex-week-01)

One concentrated directional forex bet at a time, racing live on
predicted.gg for make.fun `predicted-forex-week-01` ($100, paid 25,
MPPM gamma=10 over five forex trading days).

## Strategy

Every tick (~25 min) the bot scores five clean USD pairs (EUR-USD,
GBP-USD, AUD-USD, USD-CHF on Kraken, EUR-GBP on Massive FX) by their
120-hour log move normalized by a fixed daily-vol prior. It holds the
single most overextended pair — with hysteresis, so it only switches
when another pair beats the held one by 0.5 z — and bets **against**
the 5-day move at **3x equity gross**, laddered in chunks under the
venue's 25%-of-equity single-order cap.

Why fade-sign, not trend-sign: on 720 Kraken daily returns (1bp cost),
concentrated trend bets scored Sharpe -1.3 to -1.95 at every horizon
tested, while this concentrated fade scored Sharpe +1.89, median
5-day MPPM +0.192, P(beat cash par) 0.563, p90 +1.74, worst 5-day
-7.9%. The bet is directional and large either way; the sign is the
one the data pays for. Diversified 1x fade (the earlier version)
managed median +0.025 — concentration is the lever.

Risk guards: a -3% day flattens the book and stops new risk for that
day; gross scales to 0.35x over the New Year closure; orders are
diff-based with a 2.5%-of-equity deadband; every race order is tagged
`mf1.<commit8>.<n>`.

## Running

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` (the signed
  bind receipt for the fresh agent) to the output directory.
- `bot.py` — the live tick. Needs `CT_API_KEY`, `RACE_COMMIT8` and
  `STATE_FILE` in the environment; `DRY_RUN=1` plans without sending.
  Prices come from Kraken's public OHLC API; predicted.gg serves no
  quotes. Transport retries truncated/429/5xx responses with backoff,
  and order posts carry idempotent client order ids.

MIT licensed. Paper trading only; no real funds.
