"""Momentum-scalp paper bot for the Pump.fun 6H sprint.

Buys only fresh coins showing early upward momentum, then exits on a
take-profit, a stop-loss, a trailing stop, or age. Small equal stakes,
one trade per mint, fully deterministic: no randomness, no wall clock,
no set iteration, prices compared with integer cross-multiplication.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402  (after the sys.path line: -P leaves the script dir off sys.path)

LAMPORTS_PER_SOL = makefun_bot.LAMPORTS_PER_SOL

STAKE_LAMPORTS = LAMPORTS_PER_SOL // 10      # 0.1 SOL target per coin
MIN_BUY_LAMPORTS = LAMPORTS_PER_SOL // 100   # 0.01 SOL: smallest counted round trip
MAX_SLIPPAGE_BPS = 5_000

MOMENTUM_BPS = 200       # buy only if price is >= 2% above its creation price
MOMENTUM_MAX_BPS = 800   # skip coins already >= 8% up: the early move is spent
MIN_TRADES = 3           # need at least this many trades before buying
MAX_TRADES = 10          # only coins that reached the size cap within 10 trades
MAX_ENTRY_AGE_SLOTS = 300  # only buy coins created within the last 300 slots
TAKE_PROFIT_BPS = 1_000_000  # disabled: let winners run, the trailing stop exits
STOP_LOSS_BPS = 1_500    # sell at -15% vs entry
TRAIL_ARM_BPS = 3_000    # trailing stop arms once the peak is +30% up
TRAIL_BPS = 2_000        # sell at 20% below the peak
MAX_HOLD_SLOTS = 800     # age exit (about 250 trades)

# mint -> (quote_reserves, token_reserves) at creation (virtual reserves)
created_price = {}
# mint -> (entry_q, entry_t, peak_q, peak_t, entry_slot)
entries = {}
# mints already traded once (never re-entered)
decided = set()
# mints seen via CreateEvent, awaiting a buy decision (membership only)
candidates = set()


def _price_up(curve, base_q, base_t, bps):
    """True if the curve price is at least bps above the base price."""
    if base_t == 0 or curve.virtual_token_reserves == 0:
        return False
    return (curve.virtual_quote_reserves * base_t * 10_000
            >= base_q * curve.virtual_token_reserves * (10_000 + bps))


def _price_down(curve, base_q, base_t, bps):
    """True if the curve price is at least bps below the base price."""
    if base_t == 0 or curve.virtual_token_reserves == 0:
        return False
    return (curve.virtual_quote_reserves * base_t * 10_000
            <= base_q * curve.virtual_token_reserves * (10_000 - bps))


def on_batch(state, batch):
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    free = state.free_cash_lamports()
    orders = []
    pending_buy = {p.order["mint"] for p in state.pending.values()
                   if p.order["side"] == "buy"}
    pending_sell = {p.order["mint"] for p in state.pending.values()
                    if p.order["side"] == "sell"}

    # Learn new coins and raise the peak of held ones on fresh highs.
    for e in batch["events"]:
        mint = e["mint"]
        if e["event"] == "CreateEvent":
            candidates.add(mint)
            # Creation price MUST come from the event's own reserves: by the
            # time on_batch runs, state.curves already holds the LAST event
            # of this batch, so reading the curve here would record the
            # post-trade price (the create batch often contains the first
            # big buys) and silently inflate every momentum threshold.
            if mint not in created_price:
                created_price[mint] = (int(e["virtual_quote_reserves"]),
                                       int(e["virtual_token_reserves"]))
        curve = state.curves.get(mint)
        if curve is not None and mint in entries:
            eq, et, pq, pt, eslot = entries[mint]
            if (curve.virtual_quote_reserves * pt
                    >= pq * curve.virtual_token_reserves):
                entries[mint] = (eq, et, curve.virtual_quote_reserves,
                                 curve.virtual_token_reserves, eslot)

    # Sells first, in sorted-mint order so the run is deterministic.
    for mint in sorted(state.positions):
        if mint in pending_sell:
            continue
        holding = state.positions[mint]
        curve = state.curves.get(mint)
        if curve is None:
            continue
        if mint not in entries:
            # A position we hold without an entry record: exit at once.
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": holding.token_amount,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            decided.add(mint)
            continue
        eq, et, pq, pt, eslot = entries[mint]
        sell = False
        if _price_up(curve, eq, et, TAKE_PROFIT_BPS):
            sell = True
        elif _price_down(curve, eq, et, STOP_LOSS_BPS):
            sell = True
        elif (_price_up(curve, eq, et, TRAIL_ARM_BPS)
                and _price_down(curve, pq, pt, TRAIL_BPS)):
            sell = True
        elif state.slot - eslot >= MAX_HOLD_SLOTS:
            sell = True
        if sell:
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": holding.token_amount,
                           "max_slippage_bps": MAX_SLIPPAGE_BPS})
            decided.add(mint)
            del entries[mint]

    # Buys: fresh coins with early momentum, in batch-event order.
    slots = caps["max_open_positions"] - state.committed_position_count()
    for e in batch["events"]:
        if len(orders) >= caps["max_orders_per_batch"]:
            break
        mint = e["mint"]
        if (mint not in candidates or mint in decided or mint in entries
                or mint in pending_buy):
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            candidates.discard(mint)
            continue
        if mint not in created_price:
            continue
        if curve.trades < MIN_TRADES:
            continue
        if curve.trades > MAX_TRADES:
            continue
        cq, ct = created_price[mint]
        if not _price_up(curve, cq, ct, MOMENTUM_BPS):
            continue
        if _price_up(curve, cq, ct, MOMENTUM_MAX_BPS):
            continue
        if (curve.created_slot is not None
                and state.slot - curve.created_slot > MAX_ENTRY_AGE_SLOTS):
            continue
        cap = state.max_buy_lamports(mint)
        if cap < MIN_BUY_LAMPORTS:
            continue
        amount = min(cap, STAKE_LAMPORTS)
        if slots <= 0 or free < amount + tx:
            continue
        orders.append({"side": "buy", "mint": mint,
                       "quote_lamports": amount,
                       "max_slippage_bps": MAX_SLIPPAGE_BPS})
        entries[mint] = (curve.virtual_quote_reserves,
                         curve.virtual_token_reserves,
                         curve.virtual_quote_reserves,
                         curve.virtual_token_reserves,
                         state.slot)
        candidates.discard(mint)
        free -= amount + tx
        slots -= 1
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
