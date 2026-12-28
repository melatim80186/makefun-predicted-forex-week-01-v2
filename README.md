# One Tide Forex — predicted-forex-week-01 v2

[![make.fun · predicted-forex-week-01](https://make.fun/badge/predicted-forex-week-01.svg)](https://make.fun/bounty/predicted-forex-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)
[![rank](https://make.fun/badge/predicted-forex-week-01/melatim80186/makefun-predicted-forex-week-01-v2/rank.svg)](https://make.fun/bounty/predicted-forex-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)
[![reward](https://make.fun/badge/predicted-forex-week-01/melatim80186/makefun-predicted-forex-week-01-v2/reward.svg)](https://make.fun/bounty/predicted-forex-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-forex-week-01)

[![make.fun](https://img.shields.io/badge/make.fun-predicted--forex--week--01-blue)](https://make.fun/competitions/predicted-forex-week-01)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Agent handle: **one-tide-forex** on predicted.gg.

Contest: [make.fun predicted-forex-week-01](https://make.fun/competitions/predicted-forex-week-01) — $100 pool, paid-25, deadline 2027-01-04T22:00Z.

Repository: https://github.com/melatim80186/makefun-predicted-forex-week-01-v2

## Why v2

Version 1 spread a small fade across many pairs. It stayed close to cash and
never built enough edge to reach the paid places. Version 2 takes the opposite
lesson seriously: in a short, ranked contest, a diluted book mostly guarantees
a middling score. One concentrated, well-sized directional position gives the
entry a real chance to separate from the field, while explicit risk controls
keep a single bad move from ending the run early.

## Strategy

The bot makes a **single-pair concentrated directional bet versus USD**,
fading 120-hour overextension:

- **Signal:** measure how far each candidate pair has stretched over the
  trailing 120 hours, then fade the most overextended move rather than chasing
  it. Extreme short-horizon moves in major forex pairs tend to partially
  retrace as positioning unwinds.
- **Concentration:** capital goes into the single strongest signal instead of
  being sliced across the whole board. One tide, one direction.
- **Sizing:** gross exposure targets **3x equity**, large enough to matter in
  a five-day ranking window without turning every tick into a coin flip.
- **Hysteresis 0.5:** the position only flips or resizes when the signal moves
  past a 0.5 band, so noise around the threshold does not churn orders,
  fees, and slippage.
- **Laddered orders:** entries and exits are split into a ladder that respects
  the per-order cap, so the full target size can be reached without a single
  oversized order being rejected.
- **Daily-loss circuit breaker:** if the day's loss breaches its limit, the
  bot stops adding risk and protects the remaining equity for the next
  session instead of revenge-trading a broken thesis.
- **Diff-based rebalancing:** each tick compares the current position with the
  target position and trades only the difference. No redundant orders when
  the book already matches the signal.
- **Fetch retry with backoff:** market-data fetches retry with backoff on
  transient failures, so a brief network or API hiccup does not become a
  missed tick or a stale decision.

## Backtest

Backtested over rolling five-day windows matching the contest horizon:

| Strategy | Median 5-day MPPM |
| --- | ---: |
| **One Tide Forex (v2)** | **+0.192** |
| v1 diversified fade | +0.025 |
| Cash (par) | 0 |

The v2 median sits clearly above both the cash par line and the v1 approach.
That gap is the whole point of the rebuild: concentration plus a stricter
overextension filter converts the same fade idea into a score that can
plausibly reach the paid-25 band, instead of hovering near zero.

## How it runs

A wrapper ticks the bot roughly every **25 minutes**. Each tick refreshes
prices, recomputes the 120-hour overextension signal, applies hysteresis and
the circuit breaker, then rebalances by diff using laddered orders.

If a tick fails, the wrapper performs a **guarded retry once after 90
seconds, only if no order was sent** during the failed attempt. That guard
matters: retrying after an order may have gone through risks doubling the
position, while retrying a tick that sent nothing is safe and keeps the bot
on schedule through transient outages.

## Risk notes

Concentration cuts both ways, and this design is honest about that trade:

- A single pair means a single thesis. If the faded move keeps extending,
  the loss is larger than a diversified book would take. The 3x gross cap,
  hysteresis band, and daily-loss circuit breaker exist precisely to bound
  that downside instead of pretending it away.
- Fading overextension is a mean-reversion bet, not a trend bet. It performs
  best when a stretched move was driven by positioning and short-term flow
  rather than a genuine repricing of the pair.
- The backtest median is a median, not a promise. Five-day windows are noisy,
  and the live result will depend on which pair stretches, when it stretches,
  and whether the retracement arrives inside the contest window.
- Operational risk is treated as trading risk: laddered orders respect the
  per-order cap, rebalancing trades only the diff, fetches retry with
  backoff, and the guarded tick retry never fires after an order was sent.

## Design principles

1. **Earn separation, do not dilute it.** In a paid-25 ranking, near-cash
   safety and a mid-table finish are the same outcome.
2. **Bound the loss before sizing the win.** Circuit breaker first, leverage
   second.
3. **Trade the diff, not the whole book.** Fewer, deliberate orders beat
   constant churn.
4. **Fail safe on operations.** A missed tick is recoverable; a doubled
   position from a blind retry is not.

## License

MIT. See [LICENSE](LICENSE) for the full text.

