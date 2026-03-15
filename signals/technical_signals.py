
import pandas as pd
import ta

def compute_technicals(prices):

    signals = {}

    for asset in prices.columns:

        df = pd.DataFrame(prices[asset])

        df["MA50"] = df[asset].rolling(50).mean()
        df["MA200"] = df[asset].rolling(200).mean()

        rsi = ta.momentum.RSIIndicator(df[asset]).rsi().iloc[-1]

        momentum = df[asset].pct_change(30).iloc[-1]

        bullish = df["MA50"].iloc[-1] > df["MA200"].iloc[-1]

        score = 0

        if bullish:
            score += 1

        if rsi < 30:
            score += 1

        if rsi > 70:
            score -= 1

        if momentum > 0:
            score += 1

        signals[asset] = score

    return signals
