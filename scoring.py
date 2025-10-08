
import math

WEIGHTS = {
    "macro": 0.15,
    "fundamentals": 0.25,
    "valuation": 0.20,
    "technical": 0.20,
    "options": 0.20,
}

def clamp(x, lo=1, hi=10):
    return max(lo, min(hi, float(x)))

def recommendation(total_score: float) -> str:
    if total_score >= 85:
        return "Strong Buy Candidate"
    if total_score >= 70:
        return "Moderate Buy Candidate"
    if total_score >= 50:
        return "Watchlist"
    return "Avoid"

def weighted_total(scores: dict) -> float:
    # scores keys: macro, fundamentals, valuation, technical, options (1–10 each)
    total = 0.0
    for k, w in WEIGHTS.items():
        total += clamp(scores.get(k, 0)) * w * 10  # convert to 0–100 scale
    return round(total, 2)

def score_breakdown(inputs: dict) -> dict:
    """
    Inputs should contain normalized metrics; this function converts to 1–10 subscores.
    Expect keys (some may be None):
      - vix, sector_rel_strength
      - rev_growth, margin_trend, leverage, catalysts
      - peg, eps_revision, inst_flow
      - rsi, dist_to_support, trend_strength, volume_support
      - iv_percentile, spread_quality, oi_liquidity, target_delta
    Fallbacks apply when data is missing.
    """
    # --- Macro ---
    vix = inputs.get("vix")           # e.g., 12–35+
    sector_rs = inputs.get("sector_rel_strength")  # -1..+1 vs S&P
    macro = 5.0
    if vix is not None and sector_rs is not None:
        vix_score = 10 - min(9, max(0, (vix - 12) / 2))  # lower VIX -> higher score
        rs_score = 5 + 5 * max(-1, min(1, sector_rs))    # -1..+1 -> 0..10 around 5
        macro = 0.6 * vix_score + 0.4 * rs_score
    macro = clamp(macro)

    # --- Fundamentals ---
    fundamentals = 5.0
    rg = inputs.get("rev_growth")     # % YoY
    mt = inputs.get("margin_trend")   # -1 (shrinking) .. +1 (expanding)
    lev = inputs.get("leverage")      # NetDebt/EBITDA
    cat = inputs.get("catalysts")     # 0..3 (none..strong pipeline)
    subs = []
    if rg is not None:
        subs.append( max(1, min(10, 5 + rg/5)) )
    if mt is not None:
        subs.append( 5 + 5*max(-1, min(1, mt)) )
    if lev is not None:
        subs.append( max(1, min(10, 10 - 2*max(0, lev))) )
    if cat is not None:
        subs.append( 3 + 2.5*max(0, min(3, cat)) )
    if subs:
        fundamentals = sum(subs)/len(subs)
    fundamentals = clamp(fundamentals)

    # --- Valuation ---
    valuation = 5.0
    peg = inputs.get("peg")  # lower better
    eps_rev = inputs.get("eps_revision")  # -1..+1
    inst = inputs.get("inst_flow")  # -1..+1
    subs = []
    if peg is not None:
        subs.append( max(1, min(10, 10 - 4*(peg-0.5))) )  # peg ~0.5→10, 3.0→0ish
    if eps_rev is not None:
        subs.append( 5 + 5*max(-1, min(1, eps_rev)) )
    if inst is not None:
        subs.append( 5 + 5*max(-1, min(1, inst)) )
    if subs:
        valuation = sum(subs)/len(subs)
    valuation = clamp(valuation)

    # --- Technical ---
    technical = 5.0
    rsi = inputs.get("rsi")  # 0..100
    dist = inputs.get("dist_to_support")  # % above support (negative = below)
    trend = inputs.get("trend_strength")  # -1..+1
    volsup = inputs.get("volume_support")  # 0..1
    subs = []
    if rsi is not None:
        subs.append( max(1, min(10, 10 - abs(50 - rsi)/5)) )  # prefer 30-50 zone improving
    if dist is not None:
        subs.append( max(1, min(10, 10 - max(0, dist)/2)) )   # closer to support → better
    if trend is not None:
        subs.append( 5 + 5*max(-1, min(1, trend)) )
    if volsup is not None:
        subs.append( 2 + 8*max(0, min(1, volsup)) )
    if subs:
        technical = sum(subs)/len(subs)
    technical = clamp(technical)

    # --- Options ---
    options = 5.0
    ivp = inputs.get("iv_percentile")  # 0..1 (lower better)
    spread = inputs.get("spread_quality")  # 0..1 (1=tight)
    oi = inputs.get("oi_liquidity")  # 0..1
    delta = inputs.get("target_delta")  # 0..1 (best 0.6–0.75)
    subs = []
    if ivp is not None:
        subs.append( max(1, min(10, 10 - 8*ivp)) )
    if spread is not None:
        subs.append( 2 + 8*max(0, min(1, spread)) )
    if oi is not None:
        subs.append( 2 + 8*max(0, min(1, oi)) )
    if delta is not None:
        subs.append( max(1, min(10, 10 - 20*abs(delta-0.675))) )
    if subs:
        options = sum(subs)/len(subs)
    options = clamp(options)

    out = {
        "macro": round(macro, 2),
        "fundamentals": round(fundamentals, 2),
        "valuation": round(valuation, 2),
        "technical": round(technical, 2),
        "options": round(options, 2),
    }
    total = weighted_total(out)
    return out, total, recommendation(total)
