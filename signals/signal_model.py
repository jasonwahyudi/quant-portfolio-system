import numpy as np
import pandas as pd


REGIME_ASSET_SCORES = {
    "EXPANSION": {
        "SPY":     1.4, "QQQ":     1.4, "NVDA":    1.4, "MSFT":    1.3,
        "AVGO":    1.3, "CEG":     1.2, "BTC-USD": 1.2, "ETH-USD": 1.1,
        "BBCA.JK":1.1, "BBRI.JK": 1.1, "TLKM.JK": 1.0,
        "GLD":     0.7, "SLV":     0.7, "TLT":     0.6,
    },
    "OVERHEATING": {
        "GLD":     1.5, "SLV":     1.4, "CEG":     1.3, "AVGO":    1.1,
        "SPY":     1.0, "QQQ":     0.9, "NVDA":    0.9, "MSFT":    0.9,
        "BTC-USD": 0.9, "ETH-USD": 0.8, "BBCA.JK": 0.9, "BBRI.JK": 0.9,
        "TLKM.JK": 0.9, "TLT":     0.5,
    },
    "STAGFLATION_RISK": {
        "GLD":     1.6, "SLV":     1.3, "CEG":     1.3, "AVGO":    1.0,
        "BBCA.JK": 0.9, "BBRI.JK": 0.9, "TLKM.JK": 0.9,
        "SPY":     0.8, "MSFT":    0.8, "QQQ":     0.7, "NVDA":    0.7,
        "BTC-USD": 0.6, "ETH-USD": 0.5, "TLT":     0.4,
    },
    "LATE CYCLE": {
        "GLD":     1.4, "SLV":     1.2, "CEG":     1.2, "AVGO":    1.1,
        "SPY":     1.0, "MSFT":    1.0, "BBCA.JK": 1.0, "BBRI.JK": 1.0,
        "TLKM.JK": 1.0, "QQQ":     0.9, "NVDA":    0.9,
        "BTC-USD": 0.7, "ETH-USD": 0.6, "TLT":     0.6,
    },
    "STAGFLATION": {
        "GLD":     1.8, "SLV":     1.4, "BBCA.JK": 1.0, "BBRI.JK": 1.0,
        "TLKM.JK": 1.0, "CEG":     0.9, "SPY":     0.7, "MSFT":    0.7,
        "AVGO":    0.7, "QQQ":     0.6, "NVDA":    0.6,
        "BTC-USD": 0.5, "ETH-USD": 0.4, "TLT":     0.4,
    },
    "RECESSION": {
        "TLT":     1.8, "GLD":     1.4, "SLV":     1.1, "MSFT":    0.9,
        "SPY":     0.7, "AVGO":    0.7, "CEG":     0.7, "BBCA.JK": 0.7,
        "BBRI.JK": 0.7, "TLKM.JK": 0.7, "QQQ":     0.6, "NVDA":    0.5,
        "BTC-USD": 0.4, "ETH-USD": 0.3,
    },
    "RECOVERY": {
        "SPY":     1.3, "QQQ":     1.2, "MSFT":    1.2, "AVGO":    1.1,
        "NVDA":    1.1, "CEG":     1.1, "BBCA.JK": 1.1, "BBRI.JK": 1.1,
        "TLKM.JK": 1.0, "BTC-USD": 1.0, "ETH-USD": 0.9,
        "GLD":     0.9, "SLV":     0.8, "TLT":     0.8,
    },
}


def compute_momentum(prices):
    prices = prices.ffill().dropna()
    lookback = min(60, len(prices) - 1)
    if lookback <= 0:
        return pd.Series(0.0, index=prices.columns)
    momentum = prices.iloc[-1] / prices.iloc[-lookback] - 1
    momentum = momentum.replace([np.inf, -np.inf], 0)
    momentum = momentum.fillna(0)
    return momentum


def compute_volatility_signal(prices):
    prices = prices.ffill().dropna()
    returns = prices.pct_change().dropna()
    vol = returns.std()
    vol = vol.replace(0, 1e-8)
    inv_vol = 1 / vol
    inv_vol = inv_vol.replace([np.inf, -np.inf], 0)
    inv_vol = inv_vol.fillna(0)
    return inv_vol


def compute_macro_signal(regime, tickers):
    regime_scores = REGIME_ASSET_SCORES.get(regime, REGIME_ASSET_SCORES["LATE CYCLE"])
    default = 0.9
    macro_score = {t: regime_scores.get(t, default) for t in tickers}
    return pd.Series(macro_score)


def generate_signal_weights(prices, regime, return_diagnostics=False):
    prices = prices.ffill().dropna()
    tickers = list(prices.columns)

    momentum     = compute_momentum(prices)
    vol_signal   = compute_volatility_signal(prices)
    macro_signal = compute_macro_signal(regime, tickers)

    score = 0.40 * momentum + 0.30 * vol_signal + 0.30 * macro_signal
    score = score.replace([np.inf, -np.inf], 0)
    score = score.fillna(0)

    zero_mask = score <= 0
    score = score - score.min()
    score = score + 1e-8
    score[zero_mask] = 0.0

    total = score.sum()
    if total == 0:
        weights = pd.Series(1.0 / len(score), index=score.index)
    else:
        weights = score / total

    weights = weights.sort_index()

    if return_diagnostics:
        diagnostics = pd.DataFrame({
            "Momentum":    momentum,
            "VolSignal":   vol_signal,
            "MacroSignal": macro_signal,
            "RawScore":    score,
            "Weight":      weights
        }).fillna(0)
        return weights.to_dict(), diagnostics

    return weights.to_dict()