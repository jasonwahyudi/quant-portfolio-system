import pandas as pd
import numpy as np


def get_asset_listing_dates(prices):
    listing_dates = {}
    for col in prices.columns:
        first_valid = prices[col].first_valid_index()
        listing_dates[col] = first_valid
    return listing_dates


def run_backtest(prices, weight_function,
                 warmup_days=252,
                 start_date=None, end_date=None,
                 print_availability=True):

    prices = prices.sort_index().sort_index(axis=1)

    # detect listing dates BEFORE any fill
    listing_dates = get_asset_listing_dates(prices)

    # ffill only — never bfill
    prices = prices.ffill()

    period_start = pd.Timestamp(start_date) if start_date else prices.index[0]
    period_end   = pd.Timestamp(end_date)   if end_date   else prices.index[-1]

    # earliest date in our downloaded data
    data_start = prices.index[0]

    # --- availability report ---
    if print_availability:
        print("\n  Asset availability in period:")
        for asset in sorted(listing_dates.keys()):
            ld = listing_dates[asset]

            # no data at all
            if ld is None:
                print(f"    {asset:<12} no data")
                continue

            # asset listed after period ends — not available
            if ld > period_end:
                print(f"    {asset:<12} not listed yet (listed {ld.date()})")
                continue

            # our download window starts after period_start
            # asset might exist but we don't have the data
            if data_start > period_start:
                days_missing = (data_start - period_start).days
                if ld <= period_start:
                    print(f"    {asset:<12} available [data from {data_start.date()}, "
                          f"period starts {period_start.date()} — {days_missing}d missing]")
                elif ld <= period_end:
                    days_late = (ld - period_start).days
                    print(f"    {asset:<12} listed {ld.date()} (+{days_late}d into period)")
                continue

            # normal cases
            if ld > period_start:
                days_late = (ld - period_start).days
                print(f"    {asset:<12} listed {ld.date()} (+{days_late}d into period)")
            else:
                print(f"    {asset:<12} available from start  [{ld.date()}]")

    # --- check if period is within our data window ---
    if period_end < data_start:
        print(f"\n  Period ends {period_end.date()} but earliest data is "
              f"{data_start.date()} — period not covered by downloaded data")
        return pd.Series(dtype=float), pd.Series(dtype=float)

    # clip to period
    if end_date is not None:
        prices = prices[prices.index <= period_end]

    if start_date is not None:
        start_idx = prices.index.searchsorted(period_start)
        if start_idx < warmup_days:
            available_warmup = start_idx
            print(f"\n  Not enough warmup before {period_start.date()} "
                  f"(need {warmup_days} days, have {available_warmup})")
            if available_warmup < 60:
                return pd.Series(dtype=float), pd.Series(dtype=float)
            # use whatever warmup we have
            warmup_days = available_warmup
        prices = prices.iloc[max(0, start_idx - warmup_days):]

    if len(prices) < warmup_days + 5:
        return pd.Series(dtype=float), pd.Series(dtype=float)

    returns       = prices.pct_change()
    actual_warmup = warmup_days

    portfolio_returns = []
    return_dates      = []

    for i in range(actual_warmup, len(returns)):
        current_date  = returns.index[i]
        window_prices = prices.iloc[:i].copy()

        # only assets that were listed on or before current_date
        live_assets = [
            col for col in window_prices.columns
            if listing_dates.get(col) is not None
            and listing_dates[col] <= current_date
            and window_prices[col].notna().sum() >= 30
        ]

        if not live_assets:
            continue

        window_live = window_prices[live_assets].ffill().dropna(how="all")

        if window_live.empty or len(window_live) < 30:
            continue

        try:
            weights = weight_function(window_live)
        except Exception:
            continue

        # renormalise to live assets only
        available_w = {a: w for a, w in weights.items()
                       if a in live_assets and w > 0}
        total_w = sum(available_w.values())
        if total_w == 0:
            continue
        weights_norm = {a: w / total_w for a, w in available_w.items()}

        today_returns = returns.iloc[i]

        port_ret = 0.0
        for asset, w in weights_norm.items():
            if asset in today_returns.index and pd.notna(today_returns[asset]):
                port_ret += float(w) * float(today_returns[asset])

        portfolio_returns.append(port_ret)
        return_dates.append(current_date)

    if not portfolio_returns:
        return pd.Series(dtype=float), pd.Series(dtype=float)

    portfolio_returns = pd.Series(portfolio_returns, index=return_dates, dtype=float)
    cumulative        = (1 + portfolio_returns).cumprod()

    return portfolio_returns, cumulative


def performance_stats(returns):
    returns = returns.astype(float)

    if len(returns) == 0:
        return {k: None for k in [
            "Total Return", "Period (years)", "Annual Return",
            "3Y CAGR", "5Y CAGR", "10Y CAGR",
            "Volatility", "Sharpe Ratio", "Max Drawdown"
        ]}

    cumulative    = (1 + returns).cumprod()
    final_value   = float(cumulative.iloc[-1])
    total_return  = final_value - 1
    years         = (returns.index[-1] - returns.index[0]).days / 365.25
    annual_return = final_value ** (1 / years) - 1 if years > 0 else 0.0
    vol           = returns.std() * (252 ** 0.5)
    sharpe        = annual_return / vol if vol != 0 else 0.0
    max_dd        = (cumulative / cumulative.cummax() - 1).min()

    def period_cagr(ret_series, n_years):
        n_days = int(n_years * 252)
        if len(ret_series) < n_days:
            return None
        tail = ret_series.iloc[-n_days:]
        fv   = float((1 + tail).cumprod().iloc[-1])
        return fv ** (1 / n_years) - 1

    return {
        "Total Return":   float(total_return),
        "Period (years)": round(years, 2),
        "Annual Return":  float(annual_return),
        "3Y CAGR":        period_cagr(returns, 3),
        "5Y CAGR":        period_cagr(returns, 5),
        "10Y CAGR":       period_cagr(returns, 10),
        "Volatility":     float(vol),
        "Sharpe Ratio":   float(sharpe),
        "Max Drawdown":   float(max_dd),
    }
