import yfinance as yf
import pandas as pd
import numpy as np

USD_ASSETS = {
    "SPY", "QQQ", "IWM", "VTV", "VUG",
    "XLE", "XLF", "XLV", "XLI", "XLB", "XLP", "XLU",
    "ARKK", "TLT", "IEF", "SHY", "TIP",
    "GLD", "SLV", "USO", "DBA", "VNQ", "EEM", "EWJ",
    "AAPL", "MSFT", "NVDA", "GOOGL", "META", "AMZN", "TSLA",
    "AVGO", "AMD", "JPM", "BAC", "GS",
    "XOM", "CVX", "COP", "JNJ", "UNH", "PFE",
    "BRK-B", "V", "MA", "CEG", "NEE", "DUK",
    "GE", "CAT", "DE", "NEM", "GOLD",
    "BTC-USD", "ETH-USD", "BNB-USD", "SOL-USD",
    "ADA-USD", "AVAX-USD", "DOT-USD", "MATIC-USD",
    "LINK-USD", "UNI-USD",
    "GC=F", "SI=F", "CL=F",
}



# ================================================================
# UNIVERSE — semua aset yang bisa dibeli dari Indonesia
# Dikelompokkan per kategori dan regime preference
# ================================================================

UNIVERSE = {

    # --- IDX Blue Chips (via IPOT/Stockbit) ---
    "IDX_BLUECHIP": [
        "BBCA.JK", "BBRI.JK", "BMRI.JK", "BBNI.JK",  # perbankan
        "TLKM.JK", "EXCL.JK",                           # telekomunikasi
        "ASII.JK", "UNVR.JK", "ICBP.JK", "INDF.JK",   # consumer
        "KLBF.JK", "SIDO.JK",                            # healthcare
        "ADRO.JK", "PTBA.JK", "ITMG.JK",               # coal/energy
        "ANTM.JK", "MDKA.JK",                            # mining/gold
        "SMGR.JK", "INTP.JK",                            # semen
        "PGAS.JK",                                        # gas
    ],

    # --- US ETFs (via Pluang/IPOT US) ---
    "US_ETF": [
        "SPY",   # S&P 500
        "QQQ",   # Nasdaq 100
        "IWM",   # Small cap
        "VTV",   # Value
        "VUG",   # Growth
        "XLE",   # Energy
        "XLF",   # Financial
        "XLV",   # Healthcare
        "XLI",   # Industrial
        "XLB",   # Materials
        "XLP",   # Consumer staples
        "XLU",   # Utilities
        "ARKK",  # Innovation
        "TLT",   # Long bond
        "IEF",   # Medium bond
        "SHY",   # Short bond
        "TIP",   # Inflation protected
        "GLD",   # Gold ETF
        "SLV",   # Silver ETF
        "USO",   # Oil ETF
        "DBA",   # Agriculture
        "VNQ",   # Real estate
        "EEM",   # Emerging markets
        "EWJ",   # Japan
    ],

    # --- US Stocks (via Gotrade/IPOT US) ---
    "US_STOCKS": [
        "AAPL", "MSFT", "NVDA", "GOOGL", "META",   # mega cap tech
        "AMZN", "TSLA", "AVGO", "AMD",              # tech
        "JPM", "BAC", "GS",                          # finance
        "XOM", "CVX", "COP",                         # energy
        "JNJ", "UNH", "PFE",                         # healthcare
        "BRK-B", "V", "MA",                          # diversified
        "CEG", "NEE", "DUK",                         # utilities/energy
        "GE", "CAT", "DE",                           # industrial
        "NEM", "GOLD",                               # gold miners
    ],

    # --- Crypto (via Pintu/Indodax) ---
    "CRYPTO": [
        "BTC-USD", "ETH-USD", "BNB-USD", "SOL-USD",
        "ADA-USD", "AVAX-USD", "DOT-USD", "MATIC-USD",
        "LINK-USD", "UNI-USD",
    ],

    # --- Commodities/Alternatives ---
    "ALTERNATIVES": [
        "GC=F",   # Gold futures
        "SI=F",   # Silver futures
        "CL=F",   # Crude oil futures
        "GLD",    # Gold ETF (duplicate intentional — more liquid)
    ],
}

# regime preference per kategori
REGIME_CATEGORY_WEIGHT = {
    "EXPANSION": {
        "US_STOCKS": 1.4, "US_ETF": 1.2, "CRYPTO": 1.3,
        "IDX_BLUECHIP": 1.1, "ALTERNATIVES": 0.6,
    },
    "OVERHEATING": {
        "ALTERNATIVES": 1.6, "US_ETF": 1.0, "IDX_BLUECHIP": 1.0,
        "US_STOCKS": 0.8, "CRYPTO": 0.7,
    },
    "STAGFLATION_RISK": {
        "ALTERNATIVES": 1.8, "IDX_BLUECHIP": 1.0, "US_ETF": 0.9,
        "US_STOCKS": 0.7, "CRYPTO": 0.5,
    },
    "LATE CYCLE": {
        "ALTERNATIVES": 1.4, "US_ETF": 1.1, "IDX_BLUECHIP": 1.1,
        "US_STOCKS": 0.9, "CRYPTO": 0.6,
    },
    "STAGFLATION": {
        "ALTERNATIVES": 2.0, "IDX_BLUECHIP": 0.9, "US_ETF": 0.8,
        "US_STOCKS": 0.6, "CRYPTO": 0.4,
    },
    "RECESSION": {
        "US_ETF": 1.5, "IDX_BLUECHIP": 0.8, "ALTERNATIVES": 1.2,
        "US_STOCKS": 0.6, "CRYPTO": 0.3,
    },
    "RECOVERY": {
        "US_STOCKS": 1.3, "IDX_BLUECHIP": 1.3, "CRYPTO": 1.2,
        "US_ETF": 1.1, "ALTERNATIVES": 0.8,
    },
}

# minimum investasi per aset (Rp) — batas bawah praktis
MIN_ALLOCATION_IDR = 500_000   # Rp 500k minimum per posisi


def get_all_tickers():
    """Return flat list of all unique tickers across all categories."""
    seen = set()
    tickers = []
    for cat_tickers in UNIVERSE.values():
        for t in cat_tickers:
            if t not in seen:
                seen.add(t)
                tickers.append(t)
    return tickers


def get_ticker_category(ticker):
    for cat, tickers in UNIVERSE.items():
        if ticker in tickers:
            return cat
    return "US_ETF"


def screen_assets(prices, regime, top_n=20, total_capital_idr=100_000_000,
                  min_allocation_idr=MIN_ALLOCATION_IDR):
    """
    Screen all available assets and return top_n ranked by composite score.

    Scoring:
      40% momentum (60-day price return)
      25% risk-adjusted return (return / volatility)
      20% regime category multiplier
      15% low volatility preference
    """
    prices = prices.ffill().dropna(how="all")

    if len(prices) < 60:
        return pd.DataFrame()

    returns    = prices.pct_change().dropna()
    scores     = {}
    details    = {}

    regime_cat_weights = REGIME_CATEGORY_WEIGHT.get(
        regime, REGIME_CATEGORY_WEIGHT["LATE CYCLE"]
    )

    for ticker in prices.columns:
        series = prices[ticker].dropna()
        if len(series) < 60:
            continue

        ret_series = returns[ticker].dropna()
        if len(ret_series) < 30:
            continue

        # momentum: 60-day return
        momentum = float(series.iloc[-1] / series.iloc[-60] - 1)

        # volatility: annualised std
        vol = float(ret_series.tail(252).std() * np.sqrt(252))
        if vol == 0:
            continue

        # risk-adjusted return: sharpe proxy
        ann_return = float(ret_series.tail(252).mean() * 252)
        sharpe_proxy = ann_return / vol

        # regime category multiplier
        category    = get_ticker_category(ticker)
        cat_weight  = regime_cat_weights.get(category, 1.0)

        # low vol score (inverse — lower vol = higher score)
        vol_score = 1 / (1 + vol)

        # composite score
        score = (
            0.40 * momentum +
            0.25 * sharpe_proxy +
            0.20 * (cat_weight - 1) +   # regime boost, centred at 0
            0.15 * vol_score
        )

        scores[ticker]  = score
        details[ticker] = {
            "Category":     category,
            "Momentum":     round(momentum * 100, 2),
            "Volatility":   round(vol * 100, 2),
            "SharpeProxy":  round(sharpe_proxy, 3),
            "RegimeMult":   cat_weight,
            "Score":        round(score, 4),
        }

    if not scores:
        return pd.DataFrame()

    # rank by score, take top_n
    ranked   = sorted(scores.items(), key=lambda x: -x[1])
    selected = [t for t, _ in ranked[:top_n]]

    df = pd.DataFrame([details[t] for t in selected], index=selected)
    df.index.name = "Ticker"

    # check if minimum allocation is feasible
    min_weight = min_allocation_idr / total_capital_idr
    feasible   = top_n <= int(1 / min_weight)
    if not feasible:
        max_assets = int(1 / min_weight)
        df = df.head(max_assets)

    return df


def print_screener_report(screened_df, regime, total_capital_idr=100_000_000):
    print("\n==============================")
    print("ASSET SCREENER")
    print(f"Regime: {regime}")
    print(f"Universe screened: {sum(len(v) for v in UNIVERSE.values())} assets")
    print(f"Selected: {len(screened_df)} assets")
    print("==============================")

    if screened_df.empty:
        print("Tidak ada aset yang lolos screening")
        return

    print(f"\n{'Ticker':<14} {'Category':<16} {'Momentum':>10} "
          f"{'Volatility':>12} {'Sharpe':>8} {'Regime':>8} {'Score':>8}")
    print("-" * 80)

    for ticker, row in screened_df.iterrows():
        print(f"{ticker:<14} {row['Category']:<16} "
              f"{row['Momentum']:>9.1f}% "
              f"{row['Volatility']:>11.1f}% "
              f"{row['SharpeProxy']:>8.3f} "
              f"{row['RegimeMult']:>8.1f}x "
              f"{row['Score']:>8.4f}")

    # estimated allocation per asset
    n         = len(screened_df)
    per_asset = total_capital_idr / n
    print(f"\nEstimated allocation per asset: Rp {per_asset:,.0f} "
          f"({100/n:.1f}% each, equal-weighted baseline)")
    print("Note: actual weights will be determined by the blended model")
