import pandas as pd

from data.market_data import download_prices
from data.macro_data import get_macro_data
from execution.rebalance import generate_trades, deploy_new_capital
from signals.signal_model import generate_signal_weights
from asset_screener import screen_assets, print_screener_report, get_all_tickers, USD_ASSETS
from portfolio.risk_model import (
    volatility_weights,
    momentum_factor,
    apply_drawdown_control
)
from portfolio.quant_risk_model import (
    estimate_volatility,
    covariance_matrix,
    portfolio_volatility,
    risk_contribution,
    apply_volatility_target
)
from backtest_engine import run_backtest, performance_stats


# ==================================
# SETTINGS
# ==================================

USE_SCREENER      = True    # True = otomatis pilih aset dari universe luas
                             # False = pakai tickers manual di bawah
TOP_N_ASSETS      = 20      # jumlah aset yang dipilih screener
TOTAL_CAPITAL_IDR = 100_000_000  # Rp 100 juta


# ==================================
# MANUAL TICKERS (dipakai kalau USE_SCREENER = False)
# ==================================

MANUAL_TICKERS = [
    "SPY",
    "NVDA", "MSFT", "AVGO", "CEG", "NEE",
    "GLD", "SLV",
    "TLT",
    "BTC-USD", "ETH-USD",
    "BBCA.JK", "BBRI.JK", "TLKM.JK"
]


# ==================================
# LOAD PORTFOLIO FROM EXCEL
# ==================================

def load_portfolio():
    df = pd.read_excel("portfolio.xlsx")
    portfolio = {}
    for i in range(len(df)):
        asset = str(df.iloc[i, 0]).strip()
        value = df.iloc[i, 1]
        if pd.isna(asset):
            continue
        if asset.lower() == "total":
            continue
        if pd.isna(value):
            continue
        portfolio[asset] = int(value)
    return portfolio


# ==================================
# MACRO REGIME
# ==================================

def detect_regime(macro, prices):
    inflation    = macro["inflation"]
    unemployment = macro["unemployment"]
    yield10      = macro["yield10"]
    fed_rate     = macro["fed_rate"]
    pmi          = macro["pmi"]
    oil          = macro["oil"]

    curve = yield10 - macro["yield2"]

    spy_col  = "SPY"  if "SPY"  in prices.columns else prices.columns[0]
    gld_col  = "GLD"  if "GLD"  in prices.columns else prices.columns[0]

    spy_trend  = prices[spy_col].iloc[-1] / prices[spy_col].iloc[-200] - 1
    gold_trend = prices[gld_col].iloc[-1] / prices[gld_col].iloc[-200] - 1

    growth_score    = 0
    inflation_score = 0
    flags           = []

    if pmi > 52:
        growth_score += 1
    if pmi < 48:
        growth_score -= 1

    if unemployment < 4.5:
        growth_score += 1
    if unemployment > 5.5:
        growth_score -= 1

    if curve > 0:
        growth_score += 1
    if curve < -0.5:
        growth_score -= 1
        flags.append("inverted_curve")

    if spy_trend > 0.05:
        growth_score += 1
    elif spy_trend < -0.05:
        growth_score -= 1
        flags.append("falling_market")

    if inflation > 0.03:
        inflation_score += 1

    oil_shock = oil > macro["oil_ma"] * 1.25
    if oil > macro["oil_ma"]:
        inflation_score += 1
    if oil_shock:
        flags.append("oil_shock")

    if gold_trend > 0:
        inflation_score += 1

    if yield10 > 4:
        inflation_score += 1

    if growth_score >= 2 and inflation_score >= 2:
        if "oil_shock" in flags or "falling_market" in flags:
            return "STAGFLATION_RISK", growth_score, inflation_score, flags
        return "OVERHEATING", growth_score, inflation_score, flags

    if growth_score > 1 and inflation_score < 2:
        return "EXPANSION", growth_score, inflation_score, flags

    if growth_score < 0 and inflation_score >= 2:
        return "STAGFLATION", growth_score, inflation_score, flags

    if growth_score < 0 and inflation_score < 2:
        return "RECESSION", growth_score, inflation_score, flags

    if growth_score >= 0 and inflation_score >= 2:
        return "LATE CYCLE", growth_score, inflation_score, flags

    if growth_score > 0:
        return "RECOVERY", growth_score, inflation_score, flags

    return "LATE CYCLE", growth_score, inflation_score, flags


REGIME_GUIDE = {
    "EXPANSION": {
        "assets":    "Equities, Tech, Growth, High-Beta",
        "avoid":     "Long-duration bonds, defensive cash",
        "rationale": "Low inflation, healthy hiring, positive curve — full risk-on.",
    },
    "OVERHEATING": {
        "assets":    "Commodities, Energy, Real Assets, Short-Duration",
        "avoid":     "Long-duration bonds, rate-sensitive growth",
        "rationale": "Growth strong but inflation running hot — hard assets outperform.",
    },
    "STAGFLATION_RISK": {
        "assets":    "Gold, Energy, Commodities, Short-Duration Bonds, Defensive Equities",
        "avoid":     "Long-duration bonds (TLT), high-multiple tech, emerging markets",
        "rationale": (
            "Mixed signals: PMI and unemployment still look ok on the surface "
            "but market is falling (SPY at 2026 YTD lows), payrolls contracted "
            "3x in 5 months, and oil is in shock territory (~$95/bbl, +32% above "
            "12M average) due to Iran war / Strait of Hormuz closure risk. Fed "
            "on hold at 3.64% — dual mandate conflict between sticky inflation "
            "(2.4% CPI) and weakening labour. This is stagflation risk, not "
            "expansion. Reduce growth and duration; add real asset hedges."
        ),
    },
    "LATE CYCLE": {
        "assets":    "Commodities, Energy, Gold, Short-Duration, Quality Value",
        "avoid":     "Long-duration bonds, speculative growth",
        "rationale": "Expansion losing steam — inflation above target, curve flattening.",
    },
    "STAGFLATION": {
        "assets":    "Gold, Cash, Defensive Stocks, Short-Duration",
        "avoid":     "Equities broadly, long bonds",
        "rationale": "High inflation + clearly weakening jobs — capital preservation mode.",
    },
    "RECESSION": {
        "assets":    "Long-Duration Bonds, Cash, Defensive Stocks",
        "avoid":     "Equities, commodities, credit",
        "rationale": "Unemployment >5.5% signals contraction — duration and safety first.",
    },
    "RECOVERY": {
        "assets":    "Cyclicals, Small-Cap, Credit, Balanced",
        "avoid":     "Nothing specific — diversified allocation appropriate",
        "rationale": "Transition phase — growth resuming with inflation contained.",
    },
}


# ==================================
# HELPER: NORMALIZE WEIGHTS
# ==================================

def normalize_weights(weights_dict):
    total = sum(weights_dict.values())
    if total == 0:
        n = len(weights_dict)
        return {k: 1 / n for k in weights_dict}
    return {k: v / total for k, v in weights_dict.items()}


# ==================================
# HELPER: BLEND THREE WEIGHT MODELS
# ==================================

def blend_weights(risk_weights, rp_weights, signal_weights):
    all_assets = sorted(
        set(risk_weights.keys()) | set(rp_weights.keys()) | set(signal_weights.keys())
    )
    blended = {}
    for asset in all_assets:
        rw  = risk_weights.get(asset, 0.0)
        rpw = rp_weights.get(asset, 0.0)
        sw  = signal_weights.get(asset, 0.0)
        blended[asset] = (rw + rpw + sw) / 3.0
    return normalize_weights(blended)


# ==================================
# HELPER: BACKTEST WEIGHT FUNCTION
# ==================================

def backtest_weights(prices_window):
    bt_regime = "EXPANSION"
    w = generate_signal_weights(prices_window.sort_index().sort_index(axis=1), bt_regime)
    return w


# ==================================
# MARKET DATA
# download full universe if screener is on,
# otherwise download manual tickers only
# ==================================

if USE_SCREENER:
    print("Downloading full asset universe for screening...")
    prices_full = download_prices(use_screener=True)
else:
    prices_full = download_prices(MANUAL_TICKERS)

asof_date = prices_full.index[-1]


# ==================================
# MACRO DATA (needed before regime for detect_regime)
# ==================================

macro = get_macro_data()


# ==================================
# CURRENT MACRO REGIME
# (use SPY/GLD from full universe for trend signals)
# ==================================

regime, g_score, i_score, flags = detect_regime(macro, prices_full)


# ==================================
# ASSET SCREENER
# runs before everything else so downstream models
# use only the screened asset universe
# ==================================

if USE_SCREENER:
    current_portfolio = load_portfolio()
    total_val = sum(current_portfolio.values())

    screened_df = screen_assets(
        prices=prices_full,
        regime=regime,
        top_n=TOP_N_ASSETS,
        total_capital_idr=total_val if total_val > 0 else TOTAL_CAPITAL_IDR
    )

    print_screener_report(screened_df, regime,
                          total_val if total_val > 0 else TOTAL_CAPITAL_IDR)

    # use only screened tickers for all downstream models
    screened_tickers = [t for t in screened_df.index if t in prices_full.columns]
    prices = prices_full[screened_tickers].copy()
else:
    current_portfolio = load_portfolio()
    prices = prices_full.copy()

# update USD_ASSETS dynamically based on actual tickers in prices
usd_assets_active = USD_ASSETS & set(prices.columns)


# ==================================
# RISK MODEL INPUTS
# ==================================

vol  = estimate_volatility(prices)
cov  = covariance_matrix(prices)
corr = prices.pct_change().corr()


# ==================================
# CORRELATION MATRIX
# ==================================

print("\n==============================")
print("CORRELATION MATRIX")
print("==============================")
print(corr.round(2))


# ==================================
# VOLATILITY ESTIMATION
# ==================================

lookback_days = 252
start_date = prices.index[-min(lookback_days, len(prices))]
end_date   = prices.index[-1]

print("\n==============================")
print("VOLATILITY ESTIMATION")
print("==============================")
print("Lookback Window :", start_date.date(), "->", end_date.date())

for asset, v in vol.items():
    print(f"{asset:12} {v*100:.2f} %")

print("Price Data As-Of :", asof_date)


# ==================================
# MACRO DATA PRINT
# ==================================

print("\n==============================")
print("MACRO DATA")
print("==============================")
print("Inflation     :", round(macro["inflation"] * 100, 2), "%")
print("Unemployment  :", macro["unemployment"], "%")
print("10Y Yield     :", macro["yield10"], "%")
print("2Y Yield      :", macro["yield2"], "%")
print("Fed Rate      :", macro["fed_rate"], "%")
print("PMI           :", round(macro["pmi"], 1))
print("Oil (WTI)     :", round(macro["oil"], 2), "$/bbl")
print("Oil 12M MA    :", round(macro["oil_ma"], 2), "$/bbl")


# ==================================
# CURRENT MACRO REGIME PRINT
# ==================================

print("\n==============================")
print("CURRENT MACRO REGIME")
print("==============================")
print(regime)
print(f"  Growth score    : {g_score}")
print(f"  Inflation score : {i_score}")
if flags:
    print(f"  Flags           : {', '.join(flags)}")


# ==================================
# REGIME ALLOCATION GUIDE
# ==================================

print("\n==============================")
print("REGIME ALLOCATION GUIDE")
print("==============================")
guide = REGIME_GUIDE.get(regime, REGIME_GUIDE["LATE CYCLE"])
print("Preferred Assets  :", guide["assets"])
print("Avoid             :", guide["avoid"])
print("Rationale         :", guide["rationale"])


# ==================================
# RISK MODEL WEIGHTS
# ==================================

risk_weights = volatility_weights(prices)
momentum     = momentum_factor(prices)

for asset in risk_weights:
    risk_weights[asset] = risk_weights[asset] * momentum.get(asset, 1)

risk_weights = normalize_weights(risk_weights)
risk_weights = apply_drawdown_control(risk_weights, prices)

print("\n==============================")
print("RISK MODEL WEIGHTS")
print("==============================")

for asset, weight in sorted(risk_weights.items()):
    print(f"{asset:12} {round(weight * 100, 2)} %")


# ==================================
# SIGNAL MODEL WEIGHTS
# ==================================

signal_weights, signal_diag = generate_signal_weights(
    prices, regime, return_diagnostics=True
)

print("\n==============================")
print("SIGNAL MODEL WEIGHTS")
print("==============================")

for asset, weight in sorted(signal_weights.items()):
    note = ""
    mom = float(signal_diag.loc[asset, "Momentum"]) if asset in signal_diag.index else 0.0
    if weight < 0.001:
        note = " (no signal)" if abs(mom) < 1e-8 else " (very weak signal)"
    print(f"{asset:12} {round(weight * 100, 2)} %{note}")


# ==================================
# RISK PARITY WEIGHTS
# ==================================

inv_vol    = 1 / vol
rp_weights = (inv_vol / inv_vol.sum()).to_dict()

print("\n==============================")
print("RISK PARITY WEIGHTS")
print("==============================")

for asset, weight in sorted(rp_weights.items()):
    print(f"{asset:12} {round(weight * 100, 2)} %")


# ==================================
# FINAL BLENDED TARGET WEIGHTS
# ==================================

weights = blend_weights(risk_weights, rp_weights, signal_weights)

# cap maximum weight per asset at 15%
MAX_WEIGHT = 0.15
weights = {k: min(v, MAX_WEIGHT) for k, v in weights.items()}
weights = normalize_weights(weights)

print("\n==============================")
print("BLENDED MODEL WEIGHTS")
print("==============================")

for asset, weight in sorted(weights.items()):
    print(f"{asset:12} {round(weight * 100, 2)} %")


# ==================================
# FX EXPOSURE
# ==================================

total_portfolio_value = sum(current_portfolio.values())

usd_target_pct  = sum(w for a, w in weights.items() if a in usd_assets_active) * 100
idr_target_pct  = sum(w for a, w in weights.items() if a not in usd_assets_active) * 100

usd_current_val = sum(v for a, v in current_portfolio.items() if a in usd_assets_active)
idr_current_val = sum(v for a, v in current_portfolio.items()
                      if a not in usd_assets_active and a != "CASH")
cash_val        = current_portfolio.get("CASH", 0)

usd_current_pct = usd_current_val / total_portfolio_value * 100 if total_portfolio_value else 0
idr_current_pct = idr_current_val / total_portfolio_value * 100 if total_portfolio_value else 0
cash_pct        = cash_val / total_portfolio_value * 100 if total_portfolio_value else 0

print("\n==============================")
print("FX EXPOSURE")
print("==============================")
print(f"{'':20} {'Current':>10}  {'Target':>10}")
print(f"{'USD-denominated':20} {usd_current_pct:>9.1f}%  {usd_target_pct:>9.1f}%")
print(f"{'IDR-denominated':20} {idr_current_pct:>9.1f}%  {idr_target_pct:>9.1f}%")
print(f"{'Cash (IDR)':20} {cash_pct:>9.1f}%  {'0.0':>10}%")
print(f"  Note: USD assets are unhedged — IDR/USD moves affect portfolio value in rupiah")


# ==================================
# VOLATILITY TARGETING
# ==================================

wweights, current_vol, raw_scale, applied_scale, effective_vol = apply_volatility_target(
    weights, cov, target_vol=0.30, max_scale=2.0
)

print("\n==============================")
print("VOLATILITY TARGETING")
print("==============================")
print("Target Volatility         :", "30.0 %")
print("Current Volatility        :", round(current_vol * 100, 2), "%")
print("Raw Scaling Factor        :", round(raw_scale, 4))
print("Applied Scaling Factor    :", round(applied_scale, 4))
print("Effective Target Vol      :", round(effective_vol * 100, 2), "%")
print("Leverage Cap              :", "2.0 x")


# ==================================
# PORTFOLIO VOLATILITY
# ==================================

port_vol = portfolio_volatility(weights, cov)

print("\n==============================")
print("PORTFOLIO VOLATILITY")
print("==============================")
print(f"{port_vol*100:.2f} %")


# ==================================
# RISK CONTRIBUTION
# ==================================

rc = risk_contribution(weights, cov)

print("\n==============================")
print("RISK CONTRIBUTION")
print("==============================")

rc_display = {k: round(v * 100, 2) for k, v in rc.items()}
display_total = round(sum(rc_display.values()), 2)
residual = round(100.00 - display_total, 2)

if rc_display:
    largest_asset = max(rc_display, key=rc_display.get)
    rc_display[largest_asset] = round(rc_display[largest_asset] + residual, 2)

for asset, value in rc_display.items():
    print(f"{asset:12} {value:.2f} %")


# ==================================
# TARGET PORTFOLIO
# ==================================

print("\n==============================")
print("TARGET PORTFOLIO")
print("==============================")

for asset, weight in sorted(weights.items()):
    print(f"{asset:12} {round(weight * 100, 2)} %")

target_cash_weight = max(0, 1 - sum(weights.values()))
print(f"{'CASH':12} {round(target_cash_weight * 100, 2)} %")


# ==================================
# BACKTEST
# ==================================

returns_bt, cumulative_bt = run_backtest(prices, backtest_weights)
stats = performance_stats(returns_bt)

print("\n==============================")
print("BACKTEST PERFORMANCE")
print("==============================")
print("\nReturn")
print("Total Return       ", f"{stats['Total Return']*100:.2f} %")
print("Annual Return      ", f"{stats['Annual Return']*100:.2f} %")
print("3Y CAGR            ", f"{stats['3Y CAGR']*100:.2f} %" if stats['3Y CAGR'] else "n/a")
print("5Y CAGR            ", f"{stats['5Y CAGR']*100:.2f} %" if stats['5Y CAGR'] else "n/a")
print("10Y CAGR           ", f"{stats['10Y CAGR']*100:.2f} %" if stats['10Y CAGR'] else "n/a")
print("\nRisk")
print("Volatility         ", f"{stats['Volatility']*100:.2f} %")
print("Max Drawdown       ", f"{stats['Max Drawdown']*100:.2f} %")
print("\nEfficiency")
print("Sharpe Ratio       ", round(stats["Sharpe Ratio"], 2))
print("\nPeriod             ", round(stats["Period (years)"], 2), "years")


# ==================================
# BACKTEST — PERIOD ANALYSIS
# ==================================

PERIODS = [
    ("2013-01-01", "2017-12-31", "Bull run + China shock + Trump rally"),
    ("2015-01-01", "2016-12-31", "China crash + oil collapse + Fed hike"),
    ("2020-01-01", "2020-12-31", "COVID crash + recovery"),
    ("2022-01-01", "2022-12-31", "Fed rate hike cycle"),
]

def fmt_stat(v, pct=True):
    if v is None:
        return "not enough data"
    return f"{v*100:.2f} %" if pct else str(round(v, 2))

for start, end, label in PERIODS:
    print(f"\n==============================")
    print(f"BACKTEST — {start} to {end}")
    print(f"  {label}")
    print("==============================")

    ret, _ = run_backtest(prices, backtest_weights,
                          start_date=start, end_date=end)
    s = performance_stats(ret)

    if s["Total Return"] is None:
        print("  Data tidak tersedia untuk periode ini")
        continue

    print("Total Return       ", fmt_stat(s["Total Return"]))
    print("Annual Return      ", fmt_stat(s["Annual Return"]))
    print("Volatility         ", fmt_stat(s["Volatility"]))
    print("Max Drawdown       ", fmt_stat(s["Max Drawdown"]))
    print("Sharpe Ratio       ", fmt_stat(s["Sharpe Ratio"], pct=False))
    print("Period             ", fmt_stat(s["Period (years)"], pct=False), "years")


# ==================================
# CURRENT PORTFOLIO
# ==================================

print("\n==============================")
print("CURRENT PORTFOLIO")
print("==============================")

for asset, value in current_portfolio.items():
    print(f"{asset:12} Rp {value:,.0f}")


# ==================================
# REBALANCE TRADES
# ==================================

trades = generate_trades(weights, current_portfolio)

print("\n==============================")
print("REBALANCE TRADES")
print("==============================")

for trade in trades:
    print(trade)


# ==================================
# NEW CAPITAL DEPLOYMENT
# ubah new_capital_idr sesuai jumlah uang baru yang mau diinvestasikan
# ==================================

new_capital_idr = 0

if new_capital_idr > 0:
    dca_trades = deploy_new_capital(new_capital_idr, weights, current_portfolio)

    print("\n==============================")
    print("NEW CAPITAL DEPLOYMENT")
    print(f"Deploying Rp {new_capital_idr:,.0f}")
    print("==============================")

    for trade in dca_trades:
        print(trade)
