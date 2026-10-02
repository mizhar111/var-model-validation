"""Produce the evidence pack for VALIDATION_REPORT.md.

Run:  python run.py [--source synthetic|yahoo]
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from challenger import garch_var_series  # noqa: E402
from champion import count_exceptions, historical_es_series, historical_var_series  # noqa: E402
from data import load, portfolio_pnl  # noqa: E402
from sensitivity import (  # noqa: E402
    confidence_sensitivity, kupiec, regime_performance, window_sensitivity,
)

OUT = os.path.join(os.path.dirname(__file__), "outputs")
WINDOW, ALPHA, ES_ALPHA = 500, 0.99, 0.975
RECONCILIATION_TARGET = {"exceptions": 29, "rate_pc": 1.28}


def main(source="synthetic", seed=7):
    os.makedirs(OUT, exist_ok=True)
    data = load(source=source, seed=seed)
    weights = np.full(data.returns.shape[1], 1.0 / data.returns.shape[1])
    pnl = portfolio_pnl(data.returns, weights, 1_000_000.0)
    ev = {"source": data.source, "n_days": int(len(pnl))}

    # ---- 1. independent reconciliation of the champion --------------------
    var_c = historical_var_series(pnl, WINDOW, ALPHA)
    es_c = historical_es_series(pnl, WINDOW, ES_ALPHA)
    exc_c, valid = count_exceptions(pnl, var_c)
    n, x = int(valid.sum()), int(exc_c.sum())
    ev["reconciliation"] = {
        "target": RECONCILIATION_TARGET,
        "independent_exceptions": x,
        "independent_rate_pc": round(100 * x / n, 3),
        "matches": x == RECONCILIATION_TARGET["exceptions"],
    }

    # ---- 2. challenger ----------------------------------------------------
    var_g, es_g = garch_var_series(pnl, WINDOW, ALPHA, ES_ALPHA)
    exc_g, valid_g = count_exceptions(pnl, var_g)
    xg, ng = int(exc_g.sum()), int(valid_g.sum())
    _, p_c = kupiec(x, n, ALPHA)
    _, p_g = kupiec(xg, ng, ALPHA)

    def worst250(exc, valid):
        e = np.asarray(exc, dtype=int)[valid]
        return int(np.convolve(e, np.ones(250, dtype=int), mode="valid").max())

    ev["benchmark"] = {
        "champion": {"exceptions": x, "rate_pc": round(100 * x / n, 3),
                     "kupiec_p": round(p_c, 4), "worst_250d": worst250(exc_c, valid),
                     "mean_var": round(float(np.nanmean(var_c)))},
        "challenger": {"exceptions": xg, "rate_pc": round(100 * xg / ng, 3),
                       "kupiec_p": round(p_g, 4), "worst_250d": worst250(exc_g, valid_g),
                       "mean_var": round(float(np.nanmean(var_g)))},
    }

    # ---- 3. sensitivity ---------------------------------------------------
    ev["window_sensitivity"] = window_sensitivity(pnl, alpha=ALPHA)
    ev["confidence_sensitivity"] = confidence_sensitivity(pnl, WINDOW)
    if data.regimes is not None:
        ev["regime_performance"] = regime_performance(pnl, data.regimes.values, WINDOW, ALPHA)

    # ---- 4. stability of the VaR level ------------------------------------
    dv = np.diff(var_c[valid]) / var_c[valid][:-1]
    ev["stability"] = {
        "mean_abs_daily_var_change_pc": round(float(100 * np.nanmean(np.abs(dv))), 3),
        "max_daily_var_jump_pc": round(float(100 * np.nanmax(np.abs(dv))), 2),
        "days_var_moved_gt_10pc": int(np.sum(np.abs(dv) > 0.10)),
    }

    with open(os.path.join(OUT, "evidence.json"), "w") as f:
        json.dump(ev, f, indent=2, default=str)

    _charts(pnl, var_c, var_g, exc_c, exc_g, valid, valid_g, ev)
    print(json.dumps(ev, indent=2, default=str))
    return ev


def _charts(pnl, var_c, var_g, exc_c, exc_g, valid, valid_g, ev):
    kw = dict(dpi=140, bbox_inches="tight")
    idx = pnl.index

    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.plot(idx, pnl / 1e3, lw=0.4, color="0.7", label="Daily P&L")
    ax.plot(idx, -var_c / 1e3, lw=1.3, color="tab:blue", label="Champion: historical sim")
    ax.plot(idx, -var_g / 1e3, lw=1.3, color="tab:red", label="Challenger: GJR-GARCH t")
    ax.set_ylabel("GBP thousands")
    ax.set_title("Champion against challenger, one-day 99% VaR")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.savefig(os.path.join(OUT, "champion_vs_challenger.png"), **kw)
    plt.close(fig)

    ws = pd.DataFrame(ev["window_sensitivity"])
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.bar(ws["window"].astype(str), ws["exceptions"], width=0.5, label="Observed")
    ax.plot(ws["window"].astype(str), ws["expected"], "o--", color="black", label="Expected at 99%")
    ax.set_xlabel("Lookback window (days)")
    ax.set_ylabel("Exceptions")
    ax.set_title("Sensitivity of coverage to the lookback window")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3, axis="y")
    fig.savefig(os.path.join(OUT, "window_sensitivity.png"), **kw)
    plt.close(fig)

    if "regime_performance" in ev:
        rp = pd.DataFrame(ev["regime_performance"])
        fig, ax = plt.subplots(figsize=(7.5, 4.2))
        ax.bar(rp["regime"], rp["ratio_to_expected"], width=0.5, color="tab:orange")
        ax.axhline(1.0, color="black", ls="--", lw=1, label="Expected")
        ax.set_ylabel("Exception rate / expected rate")
        ax.set_title("Champion coverage by volatility regime")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3, axis="y")
        fig.savefig(os.path.join(OUT, "regime_performance.png"), **kw)
        plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", default="synthetic", choices=["yahoo", "synthetic"])
    p.add_argument("--seed", type=int, default=7)
    a = p.parse_args()
    main(a.source, a.seed)
