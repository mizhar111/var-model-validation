"""Challenger model: GJR-GARCH(1,1) with Student-t innovations.

    sigma^2_t = omega + (alpha + gamma * I[e_{t-1} < 0]) e^2_{t-1} + beta sigma^2_{t-1}

Chosen as the challenger because it addresses the champion's specific suspected
weakness. Historical simulation weights every day in the window equally, so it
adapts slowly to a change in volatility regime and its exceptions cluster. A
conditional volatility model with a leverage term should spread exceptions out.
If it does not, the champion's clustering is a property of the data rather than
of the model, and the finding changes.

The model is refit every `refit_every` days rather than daily. Daily refitting of
2,262 forecasts is not free and parameter drift over 20 business days is small
relative to the conditional variance update, which runs every day regardless.
That trade-off is itself a limitation and is recorded as such in the report.
"""

import warnings

import numpy as np
from arch import arch_model
from scipy import stats

warnings.filterwarnings("ignore")


def garch_var_series(pnl, window=500, alpha=0.99, es_alpha=0.975, refit_every=20):
    """Out-of-sample one-day-ahead VaR and ES from a rolling GJR-GARCH fit."""
    x = np.asarray(pnl, dtype=float)
    n = len(x)
    scale = 1.0 / np.std(x[:window])  # arch prefers O(1) inputs

    var_out = np.full(n, np.nan)
    es_out = np.full(n, np.nan)

    params = None
    nu = 8.0
    for t in range(window, n):
        if params is None or (t - window) % refit_every == 0:
            w = x[t - window:t] * scale
            res = arch_model(w, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t").fit(
                disp="off", show_warning=False
            )
            params = res.params
            nu = float(params.get("nu", 8.0))

        w = x[t - window:t] * scale
        mu = float(params["mu"])
        omega, a, g, b = (float(params[k]) for k in ("omega", "alpha[1]", "gamma[1]", "beta[1]"))

        # Filter the conditional variance forward through the window.
        e = w - mu
        h = np.var(w)
        for i in range(len(e)):
            h = omega + (a + g * (e[i] < 0)) * e[i] ** 2 + b * h
        sigma = np.sqrt(h) / scale

        t_scale = np.sqrt(nu / (nu - 2))
        var_out[t] = -(mu / scale + sigma * stats.t.ppf(1 - alpha, nu) / t_scale)

        q = 1 - es_alpha
        tq = stats.t.ppf(q, nu)
        es_std = (stats.t.pdf(tq, nu) / q) * ((nu + tq ** 2) / (nu - 1)) / t_scale
        es_out[t] = sigma * es_std - mu / scale

    return var_out, es_out
