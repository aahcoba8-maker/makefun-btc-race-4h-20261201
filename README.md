# Steady Ladder v2 — BTC scalp race bot

[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/aahcoba8-maker/makefun-btc-race-4h-20261201/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/aahcoba8-maker/makefun-btc-race-4h-20261201/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)

Entry for [BTC scalp race on 1-minute bars](https://make.fun/bounty/btc-race-4h-20261201-1000)
(`btc-race-4h-20261201-1000`): a bot that trades Coinbase Wrapped BTC
(cbBTC) against USDC on 1-minute on-chain bars, starting with $1,000 of
paper money. Simulation only — nothing is traded for real.

## Strategy

Long-biased ladder on the EMA20 z-score of the close:

- **Buy** a $100 lot when the close is at least 8 bps under its EMA20
  (a dip), or every 15 bars regardless (a DCA that keeps the bot
  invested even while the price climbs without dipping), until the
  position reaches $950.
- **Sell** a $110 lot when the close is at least 30 bps over its EMA20
  (a bounce) and the position is at least $610, so $500 stays long.
- **Pace-forcing:** over the first 240 bars, if the filled-trade count
  is below `bar // 10 + 1`, force one trade (buy while there is room
  and cash, else sell at least $210 of position). The pace ignores the
  $500 floor, so the bot can never deadlock fully invested with no cash
  and no way to sell — the guardrail of at least 20 trades is met on
  any window.
- No stop-loss; every order names `max_slippage_bps` 150.

Local dev-window grade (kit `grade-local`, process driver): net PnL
+$16.82, 85 trades, max drawdown 2.73% — above the $0 dev gate with the
20-trade / 25%-drawdown guardrails met. (The offline study estimate was
about +$19.31 / 26 trades; the kit's own harness grades this bot at
+$16.82 / 85 trades — the harness number is the one that counts.)

## Layout

- `main.py` — the bot (Python 3.13, standard library only; speaks
  `agent-fun/bars-replay/v1` on stdin/stdout).
- `vendor/makefun_bars.py` — byte-identical copy of the kit's Python
  SDK shim.
- `LICENSE` — MIT.
