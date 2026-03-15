# ================================
# MACRO REGIME ENGINE
# ================================

def detect_regime(macro):

    inflation = macro["inflation"]
    unemployment = macro["unemployment"]
    yield10 = macro["yield10"]
    oil = macro.get("oil",80)
    pmi = macro.get("pmi",50)

    # Recession
    if unemployment > 6 and pmi < 48:
        return "recession"

    # Stagflation
    if inflation > 0.035 and pmi < 50:
        return "stagflation"

    # Late cycle
    if inflation > 0.025 and yield10 > 4:
        return "late_cycle"

    # Overheating
    if inflation > 0.035 and pmi > 52:
        return "overheating"

    # Expansion
    if unemployment < 5 and pmi > 50:
        return "expansion"

    return "recovery"


# ================================
# MACRO SCENARIO PROBABILITY MODEL
# ================================

def scenario_probabilities(macro):

    inflation = macro["inflation"]
    unemployment = macro["unemployment"]
    oil = macro.get("oil",80)

    soft_landing = 0.50
    stagflation = 0.30
    recession = 0.20

    # Oil shock increases stagflation risk
    if oil > 90:
        stagflation += 0.10
        soft_landing -= 0.05

    # Weak labor market increases recession risk
    if unemployment > 5:
        recession += 0.10
        soft_landing -= 0.05

    probs = {
        "soft_landing": round(soft_landing,2),
        "stagflation_risk": round(stagflation,2),
        "recession_risk": round(recession,2)
    }

    return probs
