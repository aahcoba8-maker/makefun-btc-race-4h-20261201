"""Steady Ladder v2 -- BTC scalp race bot for agent-fun/bars-replay/v1.

Long-biased ladder on the EMA20 z-score of the 1-minute cbBTC close:

- Buy a $100 lot when the close sits at least 8 bps under its EMA20
  (a dip), or every 15 bars regardless (a DCA that keeps the bot invested
  even while the price climbs without ever dipping), until the position
  reaches $950.
- Sell a $110 lot when the close sits at least 30 bps over its EMA20
  (a bounce) and the position is at least $610, so $500 stays long.
- Pace-forcing: over the first 240 bars, if the filled-trade count is
  below bar // 10 + 1, force one trade (a buy while there is room and
  cash, else a sell of at least $210 of position). The pace ignores the
  $500 floor, so the bot can never deadlock fully invested with no cash
  and no way to sell. After bar 240 only the signals trade.
- No stop-loss; every order names max_slippage_bps 150.

Deterministic: the only inputs are the bars themselves. No clock, no
environment, no randomness, no network, no files outside the repository.
Standard library only, plus the vendored kit shim under vendor/.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars  # noqa: E402  (vendored kit SDK shim, byte-identical copy)

SYMBOL = "CBBTC"

# Money is in micro-USDC (quote units, 1 USDC = 1_000_000 units).
BUY_LOT = 100_000_000          # $100 per buy lot (also the min notional)
SELL_LOT_VALUE = 110_000_000   # $110 of position per sell lot
POS_CAP = 950_000_000          # stop buying once the position reaches $950
POS_FLOOR = 500_000_000        # keep at least $500 long on signal sells
SELL_MIN_POS = 610_000_000     # $500 floor + one $110 sell lot
PACE_SELL_MIN_POS = 210_000_000  # pace sells need at least $210 of position
MAX_SLIPPAGE_BPS = 150
DCA_EVERY = 15                 # buy a lot every 15 bars even without a dip
PACE_BARS = 240                # pace-forcing only over the first 240 bars
EMA_LEN = 20
EMA_ALPHA = 2.0 / (EMA_LEN + 1.0)


def sell_qty_for_value(state, close, value_units):
    """Quantity of the symbol worth ``value_units`` at ``close`` (int math)."""
    sym = state.symbols[SYMBOL]
    quote_scale = state.hello["capital"]["quote_scale"]
    return value_units * 10 ** (sym["qty_scale"] + sym["price_scale"]) // (
        close * 10 ** quote_scale
    )


class Ladder:
    """Per-run strategy state: the EMA20 and the filled-trade count."""

    def __init__(self):
        self.ema = None
        self.trades = 0

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []
        close = int(bar["c"])

        # Count the fills this batch reports (orders fill one bar after
        # they are decided, so this lags the decision by exactly one bar).
        for fill in batch.get("fills", []):
            if fill.get("status") == "filled":
                self.trades += 1

        # EMA20 of the close; z is the close's distance from it in bps.
        if self.ema is None:
            self.ema = float(close)
        else:
            self.ema += (close - self.ema) * EMA_ALPHA
        z_bps = (close - self.ema) * 10000.0 / self.ema

        holding = state.positions.get(SYMBOL)
        pos_val = state.value(SYMBOL, holding.qty) if holding else 0
        cash = state.cash
        seq = state.seq

        def buy_order():
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": BUY_LOT,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]

        def sell_order():
            qty = sell_qty_for_value(state, close, SELL_LOT_VALUE)
            if holding is None or qty <= 0 or qty > holding.qty:
                return []
            return [{
                "side": "sell",
                "symbol": SYMBOL,
                "qty": qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]

        can_buy = pos_val < POS_CAP and cash >= BUY_LOT

        # Pace-forcing: guarantee at least one filled trade per 10 bars
        # over the first 240 bars, whatever the market does. The pace
        # ignores the $500 floor: a forced sell may take the position
        # below it, which is what breaks the fully-invested deadlock.
        if seq < PACE_BARS and self.trades < seq // 10 + 1:
            if can_buy:
                return buy_order()
            if pos_val >= PACE_SELL_MIN_POS:
                return sell_order()
            return []

        # Signal buys: a dip under the EMA20, or the scheduled DCA lot.
        if (z_bps <= -8.0 or seq % DCA_EVERY == 0) and can_buy:
            return buy_order()

        # Signal sells: a bounce over the EMA20, keeping $500 long.
        if z_bps >= 30.0 and pos_val >= SELL_MIN_POS:
            return sell_order()

        return []


def main():
    ladder = Ladder()
    makefun_bars.run(ladder.on_batch)


if __name__ == "__main__":
    main()
