
import os
import io
import datetime as dt
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from scoring import score_breakdown
from data_feeds import (
    get_price_history, get_macro_snapshot, get_sector_rel_strength,
    get_fundamental_snapshot, get_valuation_snapshot, get_technical_snapshot,
    get_options_snapshot, get_option_chain, rank_leap_contracts, entry_zone_from_price
)

st.set_page_config(page_title="Pablo's LEAPS Entry Scoring Dashboard", layout="wide")
st.title("Pablo's LEAPS Entry Scoring Dashboard")

with st.sidebar:
    st.header("Inputs")
    ticker = st.text_input("Ticker", value="AAPL").upper()
    target_delta = st.slider("Target Delta", 0.5, 0.9, 0.65, 0.01)
    min_days = st.slider("Min Days to Expiration (LEAP)", 365, 1000, 365, 30)
    use_mock = st.checkbox("Use Mock Data (offline)", value=True)
    if use_mock:
        os.environ["LEAPS_USE_MOCK"] = "1"
    else:
        os.environ["LEAPS_USE_MOCK"] = "0"
    st.caption("Tip: Leave Mock ON if you don't have API access or internet.")

# Fetch core data
price = get_price_history(ticker)
macro = get_macro_snapshot()
sector_rs = get_sector_rel_strength(ticker)
fund = get_fundamental_snapshot(ticker)
val = get_valuation_snapshot(ticker)
tech = get_technical_snapshot(price)
opt = get_options_snapshot(ticker, target_delta=target_delta)
entry = entry_zone_from_price(price)

inputs = {**macro, "sector_rel_strength": sector_rs, **fund, **val, **tech, **opt}
scores, total, reco = score_breakdown(inputs)

# Header metrics
c1, c2, c3, c4 = st.columns([1,1,1,1])
c1.metric("Ticker", ticker)
c2.metric("Total Score (0–100)", total)
c3.metric("Recommendation", reco)
if entry:
    c4.metric("Last Price", f'{entry["last"]:.2f}')

st.subheader("Score Breakdown (1–10)")
df_scores = pd.DataFrame([scores]).T.reset_index()
df_scores.columns = ["Category", "Score (1–10)"]
st.dataframe(df_scores, hide_index=True, use_container_width=True)

# Contract Picker
st.subheader("Suggested LEAP Contracts")
chain = get_option_chain(ticker, min_days=min_days)
ranked = rank_leap_contracts(chain, target_delta=target_delta, top_n=8)
if ranked is None or ranked.empty:
    st.info("No contracts available (check internet/API or try Mock Data).")
else:
    # Formatting
    show = ranked.copy()
    show["expiry"] = pd.to_datetime(show["expiry"]).dt.date
    show["iv"] = (show["iv"]*100).round(2)
    show["spread"] = show["spread"].round(2)
    show["delta"] = show["delta"].round(3)
    show = show.rename(columns={"iv":"IV (%)"})
    st.dataframe(show[["expiry","strike","delta","openInterest","volume","bid","ask","spread","lastPrice","days","score"]], use_container_width=True)

# Entry Zone Helper with price chart
st.subheader("Entry Zone Helper")
if entry:
    colA, colB, colC = st.columns(3)
    colA.metric("Support", f'{entry["support"]:.2f}')
    colB.metric("Entry Range", f'{entry["entry_low"]:.2f} – {entry["entry_high"]:.2f}')
    colC.metric("Target Zone", f'{entry["target_mid"]:.2f} – {entry["target_high"]:.2f}')

    # Chart with shaded zones
    fig, ax = plt.subplots(figsize=(8,3))
    price.plot(ax=ax)
    ax.axhspan(entry["entry_low"], entry["entry_high"], alpha=0.2)
    ax.axhline(entry["support"], linestyle="--", linewidth=1)
    ax.axhline(entry["resistance"], linestyle="--", linewidth=1)
    ax.set_title(f"{ticker} Price with Entry/Support/Resistance Zones")
    ax.set_xlabel("Date"); ax.set_ylabel("Price")
    st.pyplot(fig)

# --- Export buttons ---
st.subheader("Export Report")
def build_excel(scores, total, reco, entry, ranked, out_path):
    with pd.ExcelWriter(out_path, engine="openpyxl") as xw:
        pd.DataFrame([scores]).T.rename(columns={0:"Score"}).to_excel(xw, sheet_name="Scores")
        meta = pd.DataFrame({
            "Metric": ["Total Score","Recommendation","Last","Support","Entry Low","Entry High","Target Mid","Target High"],
            "Value": [total, reco, *( [entry.get(k,"") for k in ["last","support","entry_low","entry_high","target_mid","target_high"]] if entry else [""]*6 )]
        })
        meta.to_excel(xw, sheet_name="Summary", index=False)
        if ranked is not None and not ranked.empty:
            ranked.to_excel(xw, sheet_name="Contracts", index=False)

def build_pdf(scores, total, reco, entry, ranked, out_path):
    # Simple one-page PDF using matplotlib
    fig = plt.figure(figsize=(8.5, 11))  # letter
    ax_title = fig.add_axes([0, 0.9, 1, 0.08]); ax_title.axis("off")
    ax_title.text(0.02, 0.5, f"Pablo's LEAPS Entry Report — {dt.date.today().isoformat()}", fontsize=16, va="center")
    ax_title.text(0.02, 0.1, f"Ticker: {ticker} | Total: {total:.2f} | Recommendation: {reco}", fontsize=12)
    # Bar chart for scores
    ax_bar = fig.add_axes([0.08, 0.55, 0.84, 0.25])
    cats = list(scores.keys()); vals = list(scores.values())
    ax_bar.bar(cats, vals)
    ax_bar.set_ylim(0,10); ax_bar.set_ylabel("Score (1–10)"); ax_bar.set_title("Score Breakdown")
    for i,v in enumerate(vals):
        ax_bar.text(i, v+0.2, f"{v:.1f}", ha="center", fontsize=8)

    # Entry zones text
    ax_text = fig.add_axes([0.08, 0.38, 0.84, 0.14]); ax_text.axis("off")
    if entry:
        lines = [
            f"Last: {entry['last']:.2f}",
            f"Support: {entry['support']:.2f}",
            f"Entry Range: {entry['entry_low']:.2f} – {entry['entry_high']:.2f}",
            f"Target Zone: {entry['target_mid']:.2f} – {entry['target_high']:.2f}",
        ]
        ax_text.text(0, 0.9, "Entry Zone", fontsize=12, weight="bold")
        ax_text.text(0, 0.5, "\n".join(lines), fontsize=10)

    # Contracts table (top 5)
    ax_tbl = fig.add_axes([0.08, 0.08, 0.84, 0.25]); ax_tbl.axis("off")
    if ranked is not None and not ranked.empty:
        tbl = ranked.head(5).copy()
        tbl["expiry"] = pd.to_datetime(tbl["expiry"]).dt.date.astype(str)
        cols = ["expiry","strike","delta","openInterest","bid","ask","spread","lastPrice","days","score"]
        celltext = tbl[cols].round(3).astype(str).values.tolist()
        collabels = ["Expiry","Strike","Delta","OI","Bid","Ask","Spread","Last","Days","Score"]
        ax_tbl.table(cellText=celltext, colLabels=collabels, loc="center")
        ax_tbl.set_title("Suggested Contracts (Top 5)")

    fig.savefig(out_path, format="pdf")
    plt.close(fig)

excel_bytes = io.BytesIO()
excel_path = "/mnt/data/LEAPS_Report.xlsx"
pdf_path = "/mnt/data/LEAPS_Report.pdf"

if st.button("Export to Excel"):
    build_excel(scores, total, reco, entry, ranked, excel_path)
    with open(excel_path, "rb") as f:
        st.download_button("Download LEAPS_Report.xlsx", data=f.read(), file_name="LEAPS_Report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

if st.button("Export to PDF"):
    build_pdf(scores, total, reco, entry, ranked, pdf_path)
    with open(pdf_path, "rb") as f:
        st.download_button("Download LEAPS_Report.pdf", data=f.read(), file_name="LEAPS_Report.pdf", mime="application/pdf")
