"""Sensitivity and stability testing.

Three axes:

  window length      250 / 500 / 1000 days. The window is the champion's only
                     free parameter, so the model's sensitivity to it is the
                     model's sensitivity, full stop.
  confidence level   95 / 97.5 / 99. Tests whether coverage failure is confined
                     to the far tail or runs through the whole distribution.
  regime             performance inside calm, crisis and rates-shock periods
                     separately. An aggregate pass can hide a regime in which
                     the model is unusable.
"""

import numpy as np
from scipy import stats

from champion import count_exceptions, historical_var_series


def kupiec(x, n, alpha):
    p = 1 - alpha
    if x == 0:
        lr = -2 * n * np.log(1 - p)
    else:
        pi = x / n
        lr = -2 * ((n - x) * np.log(1 - p) + x * np.log(p)
                   - (n - x) * np.log(1 - pi) - x * np.log(pi))
    return float(lr), float(1 - stats.chi2.cdf(lr, 1))


def window_sensitivity(pnl, windows=(250, 500, 1000), alpha=0.99):
    rows = []
    for w in windows:
        var = historical_var_series(pnl, window=w, alpha=alpha)
        exc, valid = count_exceptions(pnl, var)
        n, x = int(valid.sum()), int(exc.sum())
        lr, p = kupiec(x, n, alpha)
        e = np.asarray(exc, dtype=int)[valid]
        counts = np.convolve(e, np.ones(250, dtype=int), mode="valid") if n >= 250 else np.array([x])
        rows.append({
            "window": w,
            "n_obs": n,
            "exceptions": x,
            "expected": round((1 - alpha) * n, 1),
            "rate_pc": round(100 * x / n, 3),
            "kupiec_p": round(p, 4),
            "worst_250d": int(counts.max()),
            "mean_var": round(float(np.nanmean(var))),
        })
    return rows


def confidence_sensitivity(pnl, window=500, alphas=(0.95, 0.975, 0.99)):
    rows = []
    for a in alphas:
        var = historical_var_series(pnl, window=window, alpha=a)
        exc, valid = count_exceptions(pnl, var)
        n, x = int(valid.sum()), int(exc.sum())
        lr, p = kupiec(x, n, a)
        rows.append({
            "alpha": a,
            "exceptions": x,
            "expected": round((1 - a) * n, 1),
            "rate_pc": round(100 * x / n, 3),
            "kupiec_p": round(p, 4),
            "mean_var": round(float(np.nanmean(var))),
        })
    return rows


def regime_performance(pnl, regimes, window=500, alpha=0.99):
    """Exception rate inside each regime, conditional on the model being live."""
    var = historical_var_series(pnl, window=window, alpha=alpha)
    exc, valid = count_exceptions(pnl, var)
    names = {0: "calm", 1: "crisis", 2: "rates_shock"}
    rows = []
    reg = np.asarray(regimes)
    for code, name in names.items():
        mask = valid & (reg == code)
        n, x = int(mask.sum()), int((exc & mask).sum())
        if n == 0:
            continue
        rows.append({
            "regime": name,
            "days": n,
            "exceptions": x,
            "expected": round((1 - alpha) * n, 1),
            "rate_pc": round(100 * x / n, 3),
            "ratio_to_expected": round((x / n) / (1 - alpha), 2),
        })
    return rows
