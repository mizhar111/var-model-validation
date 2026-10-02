"""Independent re-implementation of the champion model.

The champion is the historical simulation VaR from the var-engine repository.
It is re-implemented here from the model documentation rather than imported.

This is deliberate. A validation that executes the developer's own code can test
whether the model is a good model, but it cannot detect implementation error,
which is the single most common finding in model validation. Reconciling two
independent implementations to the same figures is the test. Any difference is a
finding in its own right.

Reconciliation target (synthetic source, seed 7, 500-day window, 99%):
    exceptions = 29, observed rate = 1.28%
"""

import numpy as np


def historical_var_series(pnl, window=500, alpha=0.99):
    """One-day-ahead historical simulation VaR, strictly out of sample."""
    x = np.asarray(pnl, dtype=float)
    n = len(x)
    out = np.full(n, np.nan)
    q = 1.0 - alpha
    for t in range(window, n):
        out[t] = -np.quantile(x[t - window:t], q)
    return out


def historical_es_series(pnl, window=500, alpha=0.975):
    x = np.asarray(pnl, dtype=float)
    n = len(x)
    out = np.full(n, np.nan)
    q = 1.0 - alpha
    for t in range(window, n):
        w = x[t - window:t]
        cut = np.quantile(w, q)
        tail = w[w <= cut]
        out[t] = -tail.mean() if tail.size else -cut
    return out


def count_exceptions(pnl, var):
    pnl = np.asarray(pnl, dtype=float)
    var = np.asarray(var, dtype=float)
    valid = ~np.isnan(var)
    exc = np.zeros(len(pnl), dtype=bool)
    exc[valid] = pnl[valid] < -var[valid]
    return exc, valid
