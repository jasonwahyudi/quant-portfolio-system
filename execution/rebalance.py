def generate_trades(target_weights, current_portfolio):
    trades = []
    total_portfolio_value = sum(current_portfolio.values())
    current_cash = current_portfolio.get("CASH", 0)
    target_alloc_sum = sum(target_weights.values())
    target_cash_weight = max(0, 1 - target_alloc_sum)
    total_buy = 0
    total_sell = 0

    for asset, weight in target_weights.items():
        target_value = weight * total_portfolio_value
        current_value = current_portfolio.get(asset, 0)
        diff = target_value - current_value
        if abs(diff) < 1000:
            continue
        if diff > 0:
            trades.append(f"BUY {asset} Rp {diff:,.0f}")
            total_buy += diff
        else:
            trades.append(f"SELL {asset} Rp {abs(diff):,.0f}")
            total_sell += abs(diff)

    target_cash_value = target_cash_weight * total_portfolio_value
    cash_change = target_cash_value - current_cash

    trades.append("")
    trades.append("CASH SUMMARY")
    trades.append(f"Current Cash Rp {current_cash:,.0f}")
    trades.append(f"Target Cash  Rp {target_cash_value:,.0f}")
    trades.append(f"Total BUY    Rp {total_buy:,.0f}")
    trades.append(f"Total SELL   Rp {total_sell:,.0f}")

    if cash_change > 1000:
        trades.append(f"HOLD / ADD CASH Rp {cash_change:,.0f}")
    elif cash_change < -1000:
        trades.append(f"DEPLOY CASH Rp {abs(cash_change):,.0f}")
    else:
        trades.append("CASH ALREADY ON TARGET")

    return trades


def deploy_new_capital(new_capital_idr, target_weights, current_portfolio):
    """
    DCA / new capital deployment module.

    Instead of a full rebalance, deploy new_capital_idr toward the assets
    that are most underweight relative to target. This minimises unnecessary
    selling and keeps transaction costs near zero for long-term investors.

    Logic:
      1. Calculate current weight of each asset in the existing portfolio.
      2. Calculate gap = target_weight - current_weight for each asset.
      3. Allocate new capital proportionally to positive gaps only
         (i.e. only buy what is underweight, never sell anything).
      4. Any residual below Rp 10,000 per asset is held as cash.
    """
    trades = []

    total_current = sum(current_portfolio.values())
    total_after   = total_current + new_capital_idr

    gaps = {}
    for asset, target_w in target_weights.items():
        current_value  = current_portfolio.get(asset, 0)
        current_w      = current_value / total_current if total_current > 0 else 0
        gap            = target_w - current_w
        if gap > 0:
            gaps[asset] = gap

    total_gap = sum(gaps.values())

    if total_gap == 0:
        trades.append(f"Portfolio already on target — hold Rp {new_capital_idr:,.0f} as cash.")
        return trades

    deployed   = 0
    allocations = []
    for asset, gap in sorted(gaps.items(), key=lambda x: -x[1]):
        alloc = (gap / total_gap) * new_capital_idr
        if alloc < 10_000:
            continue
        allocations.append((asset, alloc))
        deployed += alloc

    residual = new_capital_idr - deployed

    trades.append(f"New capital    : Rp {new_capital_idr:,.0f}")
    trades.append(f"Deployed       : Rp {deployed:,.0f}")
    trades.append(f"Held as cash   : Rp {residual:,.0f}")
    trades.append("")

    for asset, alloc in allocations:
        current_w = current_portfolio.get(asset, 0) / total_current if total_current > 0 else 0
        target_w  = target_weights.get(asset, 0)
        trades.append(
            f"BUY {asset:<10} Rp {alloc:>12,.0f}   "
            f"(cur {current_w*100:.1f}% → tgt {target_w*100:.1f}%)"
        )

    return trades