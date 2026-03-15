def optimize_weights(prices, tech_scores, sentiment_scores, macro_scores):

    weights = {}

    tickers = list(prices.columns)

    n = len(tickers)

    for t in tickers:
        weights[t] = 1/n

    return weights
