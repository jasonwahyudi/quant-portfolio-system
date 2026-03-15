# =====================================
# Portfolio Report System
# =====================================

# Nama aset supaya lebih mudah dibaca
names = {

    "EEM":"Emerging Markets ETF",
    "SPY":"US S&P500 ETF",
    "QQQ":"Nasdaq 100 ETF",

    "GLD":"Gold ETF",
    "SLV":"Silver ETF",

    "EMB":"Emerging Market Bonds",

    "XLK":"US Technology Sector",
    "XLF":"US Financial Sector",
    "XLV":"US Healthcare Sector",
    "XLE":"US Energy Sector",

    "VNQ":"US Real Estate",

    "BTC-USD":"Bitcoin",
    "ETH-USD":"Ethereum",

    "BBCA.JK":"Bank Central Asia",
    "BBRI.JK":"Bank Rakyat Indonesia",
    "TLKM.JK":"Telkom Indonesia"
}


def print_report(weights,trades):

    print("\n==============================")
    print("PORTFOLIO TARGET WEIGHTS")
    print("==============================\n")

    for asset,weight in weights.items():

        label = names.get(asset,asset)

        print(label,"-",round(weight*100,2),"%")



    print("\n==============================")
    print("REBALANCE TRADES (RUPIAH)")
    print("==============================\n")


    for asset,value in trades.items():

        if abs(value) < 100000:
            continue

        label = names.get(asset,asset)

        if value > 0:

            print("BUY  ",label,"Rp {:,}".format(round(value)))

        else:

            print("SELL ",label,"Rp {:,}".format(round(abs(value))))


    print("\n==============================")
    print("END OF REPORT")
    print("==============================\n")
