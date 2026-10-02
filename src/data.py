"""Return data for the portfolio.

Two sources:

  yahoo      real daily closes via yfinance. Use this. It is the point.
  synthetic  a seeded regime-switching generator, so the repo runs and the
             tests pass with no network access.

The synthetic generator is NOT market data and is never presented as such.
It exists so that CI, unit tests and a first clone all work offline. Every
figure committed to outputs/ records which source produced it.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

TICKERS = {
    "SPY": "US equity",
    "TLT": "US 20y+ Treasury",
    "GLD": "Gold",
    "BZ=F": "Brent crude",
    "JPY=X": "USDJPY",
}

# Annualised vol and pairwise correlation used by the synthetic generator.
_BASE_VOL = np.array([0.16, 0.13, 0.14, 0.32, 0.09])
_CORR = np.array([
    [1.00, -0.30, 0.05, 0.35, 0.20],
    [-0.30, 1.00, 0.25, -0.10, -0.35],
    [0.05, 0.25, 1.00, 0.15, -0.20],
    [0.35, -0.10, 0.15, 1.00, 0.10],
    [0.20, -0.35, -0.20, 0.10, 1.00],
])


@dataclass
class ReturnData:
    returns: pd.DataFrame
    source: str
    regimes: pd.Series = None

    @property
    def tickers(self):
        return list(self.returns.columns)


def load(source="yahoo", start="2015-01-01", end="2025-08-01", seed=7):
    if source == "yahoo":
        return _load_yahoo(start, end)
    if source == "synthetic":
        return _synthetic(start, end, seed)
    raise ValueError(f"unknown source: {source}")


def _load_yahoo(start, end):
    import yfinance as yf

    px = yf.download(list(TICKERS), start=start, end=end, progress=False, auto_adjust=True)
    px = px["Close"] if isinstance(px.columns, pd.MultiIndex) else px
    px = px.dropna(how="all").ffill().dropna()
    if px.empty:
        raise RuntimeError(
            "yfinance returned no data. Check connectivity, then rerun. "
            "Do not silently fall back to synthetic data for a real backtest."
        )
    rets = np.log(px / px.shift(1)).dropna()
    rets.columns = [str(c) for c in rets.columns]
    return ReturnData(rets[list(TICKERS)], source="yahoo")


def _synthetic(start, end, seed):
    """Regime-switching generator: calm, crisis, rates shock.

    Innovations are Student-t with 5 degrees of freedom so the tails are fat
    enough that a normal VaR model visibly under-covers, which is the whole
    point of the backtest.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, end)
    n, k = len(dates), len(TICKERS)

    regimes = np.zeros(n, dtype=int)  # 0 calm, 1 crisis, 2 rates shock
    i = 0
    while i < n:
        if rng.random() < 0.55:
            length = rng.integers(200, 500)
            regimes[i:i + length] = 0
        elif rng.random() < 0.6:
            length = rng.integers(20, 60)
            regimes[i:i + length] = 1
        else:
            length = rng.integers(40, 120)
            regimes[i:i + length] = 2
        i += length

    vol_mult = np.array([1.0, 3.2, 1.8])[regimes]
    drift_shift = np.array([0.0, -0.0020, -0.0004])[regimes]

    L = np.linalg.cholesky(_CORR)
    nu = 5.0
    z = rng.standard_t(nu, size=(n, k)) / np.sqrt(nu / (nu - 2))
    z = z @ L.T

    daily_vol = _BASE_VOL / np.sqrt(252)
    # Persistent volatility on top of the regime level.
    h = np.ones(n)
    for t in range(1, n):
        h[t] = 0.94 * h[t - 1] + 0.06 * min(z[t - 1, 0] ** 2, 9.0)

    rets = z * daily_vol * (vol_mult * np.sqrt(h))[:, None] + drift_shift[:, None] * np.array(
        [1.0, -0.6, -0.3, 1.4, 0.5]
    )

    df = pd.DataFrame(rets, index=dates, columns=list(TICKERS))
    return ReturnData(df, source="synthetic", regimes=pd.Series(regimes, index=dates, name="regime"))


def portfolio_pnl(returns, weights=None, notional=1_000_000.0):
    """Daily P&L in currency units for a fixed-weight portfolio."""
    if weights is None:
        weights = np.full(returns.shape[1], 1.0 / returns.shape[1])
    weights = np.asarray(weights, dtype=float)
    return pd.Series(notional * (returns.values @ weights), index=returns.index, name="pnl")
