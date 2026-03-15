
def macro_regime(macro):

    score = {}

    inflation = macro["inflation"]
    yield10 = macro["yield10"]

    if inflation > 0.03 and yield10 > 4:

        score["Commodities"] = 1
        score["Bonds"] = -1

    else:

        score["Bonds"] = 1
        score["Commodities"] = -1

    return score
