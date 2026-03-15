from fredapi import Fred
from config.config import fred_api_key

fred = Fred(api_key=fred_api_key)

def get_macro_data():
    inflation    = fred.get_series("CPIAUCSL").pct_change(12).dropna().iloc[-1]
    unemployment = fred.get_series("UNRATE").dropna().iloc[-1]
    yield10      = fred.get_series("DGS10").dropna().iloc[-1]
    yield2       = fred.get_series("DGS2").dropna().iloc[-1]
    fed_rate     = fred.get_series("FEDFUNDS").dropna().iloc[-1]
    pmi          = fred.get_series("MANEMP").pct_change(12).dropna().iloc[-1] * 100 + 50

    # Oil: WTI spot price and its 12-month moving average
    oil_series   = fred.get_series("DCOILWTICO").dropna()
    oil          = float(oil_series.iloc[-1])
    oil_ma       = float(oil_series.iloc[-252:].mean())

    return {
        "inflation":    float(inflation),
        "unemployment": float(unemployment),
        "yield10":      float(yield10),
        "yield2":       float(yield2),
        "fed_rate":     float(fed_rate),
        "pmi":          float(pmi),
        "oil":          oil,
        "oil_ma":       oil_ma,
    }