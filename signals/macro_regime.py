def detect_regime(inflation, unemployment):

    # high inflation
    if inflation > 0.03 and unemployment < 5:
        return "inflation"

    # stagflation
    if inflation > 0.03 and unemployment > 6:
        return "stagflation"

    # expansion
    if inflation < 0.02 and unemployment < 5:
        return "expansion"

    # recession
    return "recession"
