import numpy as np
import pandas as pd
import datetime as dt
import os
from math import log, sqrt, exp
from math import erf

USE_MOCK_DATA = os.environ.get("LEAPS_USE_MOCK", "1") == "1"

def _mock_series(days=252, start=100.0, vol=0.25, drift=0.10, seed=42):
    rng = np.random.default_rng(seed)
    dtau = 1/252
    prices = [start]
    for _ in range(days-1):
        shock = (drift - 0.5*vol**2)*dtau + vol*np.sqrt(dtau)*rng.standard_normal()
        prices.append(prices[-1]*np.exp(shock))
    idx = pd.bdate_range(end=dt.date.today(), periods=days)
    return pd.Series(prices, index=idx, name="Close")

def get_price_history(ticker: str) -> pd.Series:
    if USE_MOCK_DATA:
        base = (abs(hash(ticker)) % 50) + 75
        return _mock_series(start=base, seed=abs(hash(ticker)) % 10_000)
    try:
        import yfinance as yf
        data = yf.download(ticker, period="2y", interval="1d", auto_adjust=True, progress=False)
        return data["Close"].rename("Close")
    except Exception:
        return _mock_series()

def get_sector_rel_strength(ticker: str) -> float:
    if USE_MOCK_DATA:
        return np.clip(((abs(hash(ticker)) % 100) - 50)/50, -1, 1)
    # TODO: compare sector ETF vs SPY here with real data
    return 0.0

def get_macro_snapshot() -> dict:
    if USE_MOCK_DATA:
        vix = 16 + (abs(hash("vix")) % 100)/20  # ~16..21
        return {"vix": float(vix)}
    try:
        import yfinance as yf
        vix_series = yf.download("^VIX", period="1mo", interval="1d", progress=False)["Close"]
        return {"vix": float(vix_series.iloc[-1])}
    except Exception:
        return {"vix": 20.0}

def get_fundamental_snapshot(ticker: str) -> dict:
    if USE_MOCK_DATA:
        return {
            "rev_growth": 10 + (abs(hash(ticker+"rg")) % 150)/5 - 15,  # ~-15..+15
            "margin_trend": (abs(hash(ticker+"mt")) % 200)/100 - 1,    # -1..+1
            "leverage": (abs(hash(ticker+"lev")) % 400)/100,           # 0..4x
            "catalysts": (abs(hash(ticker+"cat")) % 4)                 # 0..3
        }
    # TODO: pull from API (e.g., FMP, Alpha Vantage)
    return {}

def get_valuation_snapshot(ticker: str) -> dict:
    if USE_MOCK_DATA:
        return {
            "peg": max(0.3, (abs(hash(ticker+"peg")) % 300)/100),        # 0.3..3.0
            "eps_revision": (abs(hash(ticker+"eps")) % 200)/100 - 1,     # -1..+1
            "inst_flow": (abs(hash(ticker+"inst")) % 200)/100 - 1        # -1..+1
        }
    return {}

def get_technical_snapshot(price_series: pd.Series) -> dict:
    if price_series is None or len(price_series) < 30:
        return {}
    rsi = compute_rsi(price_series, 14)
    support = price_series.rolling(50).min().iloc[-1]
    resistance = price_series.rolling(50).max().iloc[-1]
    last = float(price_series.iloc[-1])
    dist_to_support = max(0.0, (last - support) / last * 100)  # % above support
    # simple trend proxy
    slope = np.polyfit(range(len(price_series[-50:])), price_series[-50:], 1)[0]
    trend = 0.5 if slope > 0 else -0.5
    volsup = 0.6
    return {
        "rsi": float(rsi),
        "dist_to_support": float(dist_to_support),
        "trend_strength": float(trend),
        "volume_support": float(volsup),
        "support": float(support),
        "resistance": float(resistance),
        "last_price": float(last)
    }

def compute_rsi(series: pd.Series, period: int = 14) -> float:
    delta = series.diff()
    up = delta.clip(lower=0).rolling(period).mean()
    down = -delta.clip(upper=0).rolling(period).mean()
    rs = up / (down + 1e-9)
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1])

# ---- Option helpers ----
def _norm_cdf(x):
    return 0.5*(1.0 + erf(x/np.sqrt(2)))

def bs_delta_call(S, K, T, r, sigma):
    if sigma <= 0 or T <= 0:
        return float(S > K)
    d1 = (np.log(S/K) + (r + 0.5*sigma**2)*T)/(sigma*np.sqrt(T))
    return float(_norm_cdf(d1))

def get_option_chain(ticker: str, min_days: int = 365, risk_free: float = 0.04):
    """
    Returns DataFrame with columns:
    expiry, days, type, strike, lastPrice, bid, ask, volume, openInterest, iv, delta, spread
    Includes only expiries with >= min_days to expiry.
    """
    if USE_MOCK_DATA:
        # fabricate a simple chain around current price
        S = float(get_price_history(ticker).iloc[-1])
        expiries = [dt.date.today() + dt.timedelta(days=d) for d in (370, 550, 730)]
        rows = []
        for ex in expiries:
            T = (ex - dt.date.today()).days/365
            for m in [-0.3, -0.1, 0, 0.1, 0.2, 0.3]:
                K = round(S*(1+m), 2)
                iv = 0.35 - 0.05*abs(m)
                delta = bs_delta_call(S, K, T, risk_free, iv)
                bid = max(0.5, (S-K*exp(-risk_free*T))*0.5 + 2)
                ask = bid + 0.2 + 0.3*abs(m)
                rows.append({
                    "expiry": ex,
                    "days": int(T*365),
                    "type": "call",
                    "strike": round(K, 2),
                    "lastPrice": round(max(0.5, bid + (ask-bid)/2), 2),
                    "bid": round(bid, 2),
                    "ask": round(ask, 2),
                    "volume": int(1000*(1-abs(m))),
                    "openInterest": int(5000*(1-abs(m))),
                    "iv": round(iv, 3),
                    "delta": round(delta, 3),
                    "spread": round(ask-bid, 2)
                })
        return pd.DataFrame(rows)

    # Live path using yfinance
    try:
        import yfinance as yf
        tk = yf.Ticker(ticker)
        expiries = [dt.datetime.strptime(x, "%Y-%m-%d").date() for x in tk.options]
        expiries = [d for d in expiries if (d - dt.date.today()).days >= min_days]
        rows = []
        S = float(get_price_history(ticker).iloc[-1])
        for ex in expiries:
            chain = tk.option_chain(str(ex))
            calls = chain.calls.copy()
            if calls.empty:
                continue
            calls["type"] = "call"
            calls["expiry"] = ex
            calls["days"] = (ex - dt.date.today()).days
            calls["spread"] = (calls["ask"] - calls["bid"]).clip(lower=0).fillna(0.0)
            # estimate delta via BS using iv
            T = calls["days"]/365.0
            sigma = calls["impliedVolatility"].replace(0, np.nan).fillna(0.0001)
            Ks = calls["strike"]
            deltas = []
            for i in range(len(calls)):
                deltas.append(bs_delta_call(S, float(Ks.iloc[i]), float(T.iloc[i]), risk_free, float(sigma.iloc[i])))
            calls["delta"] = deltas
            calls = calls.rename(columns={
                "lastPrice": "lastPrice",
                "openInterest": "openInterest",
                "volume": "volume",
                "impliedVolatility": "iv"
            })
            rows.append(calls[["expiry","days","type","strike","lastPrice","bid","ask","volume","openInterest","iv","delta","spread"]])
        if rows:
            return pd.concat(rows, ignore_index=True)
    except Exception:
        pass
    return pd.DataFrame()

def rank_leap_contracts(df: pd.DataFrame, target_delta: float = 0.65, top_n: int = 6):
    if df is None or df.empty:
        return pd.DataFrame()
    # score = closeness to target delta (higher better), high OI, tight spread
    norm_delta = 1 - (df["delta"] - target_delta).abs()
    norm_oi = (df["openInterest"] + 1) / (df["openInterest"].max() + 1)
    norm_spread = 1 - (df["spread"] / (df["spread"].quantile(0.9) + 1e-6)).clip(0,1)
    score = 0.6*norm_delta + 0.3*norm_oi + 0.1*norm_spread
    out = df.copy()
    out["score"] = score
    out = out.sort_values(["score","openInterest"], ascending=[False, False])
    return out.head(top_n).reset_index(drop=True)

def entry_zone_from_price(price: pd.Series):
    if price is None or price.empty:
        return {}
    last = float(price.iloc[-1])
    sma200 = float(price.rolling(200).mean().iloc[-1]) if len(price) >= 200 else float(price.rolling(100).mean().iloc[-1])
    recent_low = float(price[-100:].min())
    recent_high = float(price[-100:].max())
    support = max(sma200, recent_low)
    resistance = recent_high
    entry_low = support
    entry_high = support * 1.05
    stop_watch = support * 0.97
    target_mid = (support + resistance)/2
    target_high = resistance * 0.98
    return {
        "last": last,
        "support": support,
        "resistance": resistance,
        "entry_low": entry_low,
        "entry_high": entry_high,
        "stop_watch": stop_watch,
        "target_mid": target_mid,
        "target_high": target_high
    }

def get_options_snapshot(ticker, target_delta=0.65):
    # TODO: Implement actual logic
    return {}
