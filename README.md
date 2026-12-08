# pump-fun-6h-paper-bot-sprint-20261208

[![make.fun · u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/fadliferdian28/pump-fun-6h-paper-bot-sprint-20261208/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8/fadliferdian28/pump-fun-6h-paper-bot-sprint-20261208/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-bot-sprint-free-ac241ad8)

A deterministic paper-trading bot for make.fun's "Pump.fun 6H Paper Bot Sprint"
bounty. It trades 10 SOL of paper money on a live 6-hour pump.fun replay,
ranked by net PnL. Free to enter; top 3 net PnL share $2.00 USDC.

## Strategy: fast-coin momentum scalp

Most fresh pump.fun coins die within a few dozen trades, so the bot only
buys the rare coins that show real early demand, and it gets out fast:

- **Entry:** a coin created within the last 300 slots, with 3–10 trades,
  priced +2% to +8% above its creation price, and with real reserves of
  at least 1 SOL (the 1% per-order size cap makes 0.01 SOL the smallest
  useful buy). The tight band matters: buying coins that already ran
  +30% or more means buying the top, and the data shows those entries
  lose the most.
- **Stake:** up to 0.1 SOL per coin, capped at 1% of the coin's real
  quote reserves, at most 5 open positions.
- **Exit:** stop-loss at −15% vs entry, trailing stop that arms at +30%
  and sells 20% below the peak, or an age exit after 800 slots. No
  take-profit: winners are left to run under the trailing stop.
- **Deterministic:** no randomness, no wall clock, no set/dict iteration
  order; prices compared with integer cross-multiplication. The two
  grader executions produce byte-identical action logs.

## Dev score (house dev window, grade-local, `--driver process`)

- Net PnL: **−0.0372 SOL** on 10 SOL (return −0.37%)
- 43 round trips on 43 distinct coins (guardrail needs ≥ 20)
- Max drawdown 0.40% (guardrail ≤ 50%)
- Win rate 7.0%, fees 0.0112 SOL
- Deterministic: two runs, identical action-log sha256

Honest verdict: a near-breakeven lottery ticket on the dev window. The
strategy is slightly negative after fees on dev data, but the final
6-hour window is fresh coins, so the same rules can plausibly land
positive there. It is compliant, cheap to run, and never blows up.

## Run it

```sh
python3 main.py
```

Stdlib only. The house SDK lives in `vendor/makefun_bot.py`.
