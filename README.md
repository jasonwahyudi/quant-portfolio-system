# Quantitative Portfolio Management System

A fully automated Python system for macro-aware portfolio allocation.

## Features
- Macro regime detection (7 regimes) via FRED API
- Auto asset screener — ranks 87 assets by regime fit
- Three-model weight blending: risk model + signal model + risk parity
- 14-year backtest: CAGR 5.77%, Sharpe 1.47, Max Drawdown -8.67%
- Dynamic asset availability filter — no data leakage
- DCA capital deployment module

## Backtest Results
| Period | Return | Sharpe |
|--------|--------|--------|
| Full 14yr (2011-2026) | +119.83% | 1.47 |
| COVID 2020 | +9.54% | 1.37 |
| Fed Rate Hike 2022 | +0.45% | 0.08 |
| Bull Run 2013-2017 | +11.02% | 0.87 |

## Setup
1. Clone this repo
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `portfolio_sample.xlsx` to `portfolio.xlsx` and fill in your holdings
4. Copy `config/config_sample.py` to `config/config.py` and add your FRED API key
5. Run: `python3 main.py`

## Tech Stack
Python, pandas, numpy, yfinance, fredapi, openpyxl
