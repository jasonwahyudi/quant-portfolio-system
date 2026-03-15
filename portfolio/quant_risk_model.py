import numpy as np
import pandas as pd


# ==================================
# RETURNS
# ==================================

def get_returns(prices):

    prices = prices.ffill().dropna()

    returns = prices.pct_change().dropna()

    return returns


# ==================================
# VOLATILITY ESTIMATION
# ==================================

def estimate_volatility(prices, lookback=252):

    prices = prices.ffill().dropna()

    window = prices.iloc[-lookback:]

    returns = window.pct_change().dropna()

    vol = returns.std() * np.sqrt(252)

    return vol


# ==================================
# COVARIANCE MATRIX
# ==================================

def covariance_matrix(prices, lookback=252):

    prices = prices.ffill().dropna()

    window = prices.iloc[-lookback:]

    returns = window.pct_change().dropna()

    cov = returns.cov() * 252

    return cov


# ==================================
# PORTFOLIO VOLATILITY
# ==================================

def portfolio_volatility(weights, cov):

    assets = list(cov.columns)

    w = np.array([weights.get(a, 0.0) for a in assets])

    port_var = w.T @ cov.values @ w

    port_vol = np.sqrt(port_var)

    return float(port_vol)


# ==================================
# RISK CONTRIBUTION
# ==================================

def risk_contribution(weights, cov):

    assets = list(cov.columns)

    w = np.array([weights.get(a, 0.0) for a in assets])

    port_vol = np.sqrt(w.T @ cov.values @ w)

    if port_vol == 0:
        return {a: 0.0 for a in assets}

    mrc = (cov.values @ w) / port_vol

    rc = w * mrc

    rc_pct = rc / rc.sum()

    return dict(zip(assets, rc_pct))


# ==================================
# VOLATILITY TARGETING
# ==================================

def apply_volatility_target(weights, cov, target_vol=0.30, max_scale=2.0):

    current_vol = portfolio_volatility(weights, cov)

    if current_vol == 0:
        return weights, current_vol, 1.0, 1.0, 0.0

    raw_scale = target_vol / current_vol

    applied_scale = min(raw_scale, max_scale)

    effective_vol = current_vol * applied_scale

    scaled_weights = {}

    for asset, weight in weights.items():

        scaled_weights[asset] = weight * applied_scale

    total = sum(scaled_weights.values())

    if total != 0:
        scaled_weights = {k: v / total for k, v in scaled_weights.items()}

    return scaled_weights, float(current_vol), float(raw_scale), float(applied_scale), float(effective_vol) 