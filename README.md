
# LEAPS Entry Scoring — Python Apps (Web + Desktop)

Two runnable apps sharing one scoring engine.

## Quick Start

```bash
# 1) Create and activate a virtual environment
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

# 2) Install requirements
pip install -r requirements.txt
```

> By default the apps run in **mock/offline mode** so you can test without internet or API keys.
> To attempt live data, disable the mock toggle in the app UI (Streamlit) or uncheck the box (Desktop).
> Live data uses yfinance; options metrics are simplified unless you extend `data_feeds.py`.

## Streamlit Web App

```bash
streamlit run streamlit_app.py
```

- Enter a ticker, adjust target delta, and choose mock/live mode.
- The app calculates category scores, total score (0–100), and an auto recommendation.

## Desktop App (Tkinter)

```bash
python desktop_app.py
```

- Enter a ticker, set the target delta, and toggle mock data.
- Results appear in the window with total score and recommendation.

## Project Structure

```
scoring.py          # Core scoring logic + weights + recommendation mapping
data_feeds.py       # Data layer (mock by default; add your APIs for live)
streamlit_app.py    # Streamlit UI (browser)
desktop_app.py      # Tkinter UI (desktop)
requirements.txt    # Minimal dependencies
```

## Extend to Live Data

- Replace mocks in `data_feeds.py` with your preferred APIs (Finnhub, FMP, Alpha Vantage, Tradier, etc.).
- Populate:
  - Macro: VIX, rates, sector relative strength (vs SPY).
  - Fundamentals: revenue growth, margins, leverage, catalysts.
  - Valuation: PEG, EPS revisions, institutional flow.
  - Technical: RSI, distance to support, trend strength, volume profile.
  - Options: IV percentile, spread tightness, OI, delta.

## Scoring Method (Summary)

Weights: Macro 15%, Fundamentals 25%, Valuation 20%, Technical 20%, Options 20%.  
Recommendation:
- ≥85: Strong Buy Candidate
- 70–84.99: Moderate Buy Candidate
- 50–69.99: Watchlist
- <50: Avoid
