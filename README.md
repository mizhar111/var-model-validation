# Independent Model Validation: Historical Simulation VaR

A full model validation pack on the historical simulation VaR model from the
[var-engine](../var-engine) repository, written the way a Model Risk Management
function would write it: conceptual soundness, independent implementation
reconciliation, benchmarking against a challenger, sensitivity and stability
testing, graded findings, and a recommendation with conditions of use.

**Read [VALIDATION_REPORT.md](VALIDATION_REPORT.md) first.** The code here exists to
produce the evidence in it.

## Outcome

Approved with conditions. Three findings, one high severity.

The headline result is that the champion model **passes aggregate coverage and
still fails**. Over the full sample it produces 29 exceptions against 22.6
expected, comfortably inside the Kupiec confidence region. Conditioned on
volatility regime it breaches at **9.78x the expected rate during rates-driven
stress** and reaches the Basel **red zone**, with 11 exceptions inside a single
250-day window.

A GJR-GARCH challenger on identical data produces a statistically
indistinguishable exception count (30 against 29) but never leaves the amber zone,
at a 3.5% lower average VaR. The clustering is therefore a property of the
champion, not of the data, and a remediation path is evidenced rather than
asserted.

![Regime performance](outputs/regime_performance.png)

## Why the champion is re-implemented, not imported

`src/champion.py` rebuilds the model from its documentation rather than importing
the owner's code. A validation that runs the developer's own implementation can
test whether the model is a good model, but it cannot detect implementation error,
which is the most common finding in real validation work. The two implementations
reconcile exactly at 29 exceptions, so no implementation finding was raised.

## Running it

```bash
pip install -r requirements.txt
python run.py --source synthetic     # reproduces the committed evidence
python run.py --source yahoo         # rerun on real market data
```

Writes `outputs/evidence.json` and three charts. Runtime is a few minutes, dominated
by the rolling GARCH refits.

## Layout

```
VALIDATION_REPORT.md   the deliverable
src/champion.py        independent re-implementation of the model under review
src/challenger.py      GJR-GARCH(1,1) Student-t benchmark
src/sensitivity.py     window, confidence level and regime testing
src/data.py            shared data source (identical to var-engine, by design)
run.py                 evidence pack
```

## Note on data

The committed evidence uses the seeded synthetic generator so the pack reproduces
offline. It is not market data. Section 9 of the report states what that costs the
conclusions.
