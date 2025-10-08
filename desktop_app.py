
import os
import tkinter as tk
from tkinter import ttk, messagebox

from scoring import score_breakdown
from data_feeds import (
    get_price_history, get_macro_snapshot, get_sector_rel_strength,
    get_fundamental_snapshot, get_valuation_snapshot, get_technical_snapshot,
    get_options_snapshot
)

os.environ["LEAPS_USE_MOCK"] = os.environ.get("LEAPS_USE_MOCK", "1")

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pablo's LEAPS Scoring (Desktop)")
        self.geometry("640x520")
        self.resizable(False, False)
        self.create_widgets()

    def create_widgets(self):
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="Ticker:").grid(column=0, row=0, sticky="w")
        self.ticker_var = tk.StringVar(value="AAPL")
        ttk.Entry(frm, textvariable=self.ticker_var, width=12).grid(column=1, row=0, sticky="w")

        ttk.Label(frm, text="Target Delta:").grid(column=0, row=1, sticky="w")
        self.delta_var = tk.DoubleVar(value=0.65)
        ttk.Scale(frm, from_=0.5, to=0.9, orient="horizontal", variable=self.delta_var).grid(column=1, row=1, sticky="we")
        ttk.Label(frm, textvariable=self.delta_var).grid(column=2, row=1, sticky="w")

        self.mock_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm, text="Use Mock Data (offline)", variable=self.mock_var).grid(column=0, row=2, columnspan=2, sticky="w")

        ttk.Button(frm, text="Score", command=self.on_score).grid(column=0, row=3, pady=10, sticky="w")

        sep = ttk.Separator(frm, orient="horizontal")
        sep.grid(column=0, row=4, columnspan=3, sticky="ew", pady=8)

        self.tree = ttk.Treeview(frm, columns=("Score",), show="headings", height=8)
        self.tree.heading("Score", text="Score (1–10)")
        self.tree.column("Score", width=120, anchor="center")
        self.tree.grid(column=0, row=5, columnspan=3, sticky="nsew")
        frm.rowconfigure(5, weight=1)
        frm.columnconfigure(1, weight=1)

        self.total_var = tk.StringVar(value="Total: -")
        self.reco_var = tk.StringVar(value="Recommendation: -")
        ttk.Label(frm, textvariable=self.total_var, font=("Segoe UI", 11, "bold")).grid(column=0, row=6, columnspan=3, sticky="w", pady=8)
        ttk.Label(frm, textvariable=self.reco_var, font=("Segoe UI", 11, "bold")).grid(column=0, row=7, columnspan=3, sticky="w")

    def on_score(self):
        ticker = self.ticker_var.get().upper().strip()
        os.environ["LEAPS_USE_MOCK"] = "1" if self.mock_var.get() else "0"
        try:
            price = get_price_history(ticker)
            macro = get_macro_snapshot()
            sector_rs = get_sector_rel_strength(ticker)
            fund = get_fundamental_snapshot(ticker)
            val = get_valuation_snapshot(ticker)
            tech = get_technical_snapshot(price)
            opt = get_options_snapshot(ticker, target_delta=self.delta_var.get())
            inputs = {**macro, "sector_rel_strength": sector_rs, **fund, **val, **tech, **opt}
            scores, total, reco = score_breakdown(inputs)
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        # populate tree
        for i in self.tree.get_children():
            self.tree.delete(i)
        for k, v in scores.items():
            self.tree.insert("", "end", values=(f"{k.title()}: {v:.2f}",))

        self.total_var.set(f"Total: {total:.2f}")
        self.reco_var.set(f"Recommendation: {reco}")

if __name__ == "__main__":
    App().mainloop()
