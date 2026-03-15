import numpy as np
import pandas as pd



def volatility_weights(prices):

    # bersihkan data
    prices = prices.ffill().dropna()

    returns = prices.pct_change().dropna()

    vol = returns.std()

    # hindari divide by zero
    vol = vol.replace(0, 1e-8)

    inv_vol = 1 / vol

    weights = inv_vol / inv_vol.sum()

    return weights.to_dict()




def correlation_matrix(prices):

    returns = prices.pct_change().dropna()

    corr = returns.corr()

    return corr



def momentum_factor(prices):

    prices = prices.ffill().dropna()

    # gunakan 60 hari agar tidak error jika data sedikit
    lookback = min(60, len(prices)-1)

    momentum = prices.iloc[-1] / prices.iloc[-lookback] - 1

    momentum = momentum.replace([np.inf, -np.inf], 0)

    momentum = momentum.fillna(0)

    momentum = momentum.rank()

    weights = momentum / momentum.sum()

    return weights.to_dict()



def max_drawdown(prices):

    returns = prices.pct_change().dropna()

    cumulative = (1 + returns).cumprod()

    rolling_max = cumulative.cummax()

    drawdown = cumulative / rolling_max - 1

    # ambil drawdown terburuk dari semua aset
    max_dd = drawdown.min().min()

    return float(max_dd)



def apply_drawdown_control(weights, prices, threshold=-0.20):

    dd = max_drawdown(prices)

    if dd < threshold:

        for asset in weights:

            weights[asset] *= 0.5

    total = sum(weights.values())

    weights = {k:v/total for k,v in weights.items()}

    return weights
