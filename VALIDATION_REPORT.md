# Model Validation Report

**Model:** MKT-VAR-01, Historical Simulation Value at Risk
**Model owner:** Market Risk (var-engine repository)
**Validation performed by:** independent review
**Model tier:** 1 (used for limit monitoring and regulatory capital)
**Outcome:** **Approved with conditions.** Three findings, one high severity.

---

## 1. Scope and purpose

MKT-VAR-01 produces a one-day 99% Value at Risk forecast for a five-asset linear
portfolio by taking the empirical 1st percentile of the trailing 500 days of
portfolio P&L. It is used for limit monitoring and feeds the Basel traffic light
exception count.

This validation covers conceptual soundness, independent implementation
reconciliation, benchmarking against a challenger, sensitivity to the model's
single free parameter, stability of the output, and performance conditional on
volatility regime. It does not cover data sourcing controls, model change
governance, or downstream capital aggregation.

All figures below are reproducible with `python run.py --source synthetic`.
Evidence is in `outputs/evidence.json`.

---

## 2. Conceptual soundness

**Assessment: fit for purpose, with a known and material structural weakness.**

Historical simulation makes no distributional assumption. Given the fat tails
observed in the underlying returns, that is a genuine advantage over a normal
variance-covariance approach, and the benchmarking in section 4 of the model
owner's own documentation confirms the normal model over-breaches by more than
double.

The structural weakness is equal weighting. Every day in the 500-day window
contributes identically to the forecast, so a volatility regime change is only
reflected after it has already filled a meaningful share of the window. The model
is therefore expected to under-forecast at the onset of a stress period and to
over-forecast for roughly two years afterwards, long after the stress has passed.
This is not a defect of the implementation. It is what the model is.

The consequence is testable and was tested. See finding V-01.

---

## 3. Implementation reconciliation

The champion was re-implemented independently from the model documentation rather
than imported from the owner's repository, because executing the owner's code
cannot detect implementation error.

| | Owner's published figure | Independent re-implementation |
| --- | --- | --- |
| Exceptions | 29 | 29 |
| Observed rate | 1.28% | 1.282% |

**Reconciled. No implementation finding.** The out-of-sample convention was
specifically checked: the estimation window ends the day before the forecast day
and does not include it.

---

## 4. Benchmarking against a challenger

**Challenger:** GJR-GARCH(1,1) with Student-t innovations, same window, refit every
20 business days. Selected because it targets the champion's suspected weakness
directly: it updates conditional variance daily and carries a leverage term.

| | Champion | Challenger |
| --- | --- | --- |
| Exceptions (of 2,262) | 29 | 30 |
| Observed rate | 1.28% | 1.33% |
| Kupiec p | 0.196 | 0.138 |
| Worst 250-day count | **11 (red)** | **7 (amber)** |
| Mean VaR | GBP 16,160 | GBP 15,600 |

This is the central result of the validation. The two models produce
statistically indistinguishable exception *counts*. They differ sharply in how
those exceptions are *distributed*. The champion concentrates 11 breaches into a
single 250-day window and enters the Basel red zone, attracting a 4.00 capital
multiplier and a presumption that the model is rejected. The challenger never
leaves amber, at a 3.5% lower average VaR level.

The champion is therefore holding more capital and getting a worse regulatory
outcome for the same coverage. Because the challenger does not cluster on the same
data, the clustering is a property of the champion, not of the data.

---

## 5. Sensitivity testing

### 5.1 Lookback window

| Window | Exceptions | Expected | Rate | Kupiec p | Worst 250d |
| --- | --- | --- | --- | --- | --- |
| 250 | 37 | 25.1 | 1.47% | **0.026 (fail)** | 8 |
| 500 | 29 | 22.6 | 1.28% | 0.196 | 11 |
| 1000 | 19 | 17.6 | 1.08% | 0.744 | 9 |

The model's only free parameter changes the conclusion. At 250 days it fails
unconditional coverage at 5%. At 1000 days it passes comfortably. The production
setting of 500 sits between the two and passes, but the result is not robust to a
parameter choice that has no independent justification in the model documentation.
See finding V-02.

Note the non-monotonicity: the 500-day setting has the *fewest* exceptions of the
short windows but the *worst* 250-day cluster. Lengthening the window suppresses
the count and concentrates the breaches.

### 5.2 Confidence level

| Confidence | Exceptions | Expected | Rate | Kupiec p |
| --- | --- | --- | --- | --- |
| 95.0% | 121 | 113.1 | 5.35% | 0.451 |
| 97.5% | 62 | 56.6 | 2.74% | 0.470 |
| 99.0% | 29 | 22.6 | 1.28% | 0.196 |

Coverage degrades monotonically as the confidence level rises. The model describes
the body of the distribution well and the far tail progressively less well, which
is consistent with the equal-weighting mechanism above rather than with a coding
error.

### 5.3 Regime conditioning

| Regime | Days | Exceptions | Expected | Rate | Ratio to expected |
| --- | --- | --- | --- | --- | --- |
| Calm | 2,170 | 20 | 21.7 | 0.92% | **0.92x** |
| Rates shock | 92 | 9 | 0.9 | 9.78% | **9.78x** |

This is the finding. Aggregated over the full sample the model passes. Conditioned
on regime it is two different models: well calibrated in calm conditions, and
breaching at roughly ten times the permitted rate during rates-driven stress, when
the number is actually needed. The aggregate pass conceals it because calm days
outnumber stress days by more than twenty to one.

---

## 6. Stability

| Metric | Value |
| --- | --- |
| Mean absolute daily change in VaR | 0.11% |
| Largest single-day jump | 16.9% |
| Days moving more than 10% | 4 |

The forecast is stable day to day, which is operationally desirable, but the
stability is the same property as the slow adaptation criticised above. The four
large jumps are the days on which a severe observation entered or dropped out of
the window, a known ghost-feature of unweighted historical simulation.

---

## 7. Findings

| Ref | Severity | Finding | Required action |
| --- | --- | --- | --- |
| V-01 | **High** | Exception rate is 9.78x expected during rates-shock regimes and the model reaches the Basel red zone (11 breaches in 250 days) despite passing aggregate coverage. Model performance is not stable across regimes. | Owner to implement volatility scaling (Hull-White filtered historical simulation) or migrate to the conditional challenger. Re-validate before the next capital cycle. |
| V-02 | **Medium** | The 500-day window is undocumented and unjustified. At 250 days the model fails Kupiec at 5%. The pass is parameter-dependent. | Document the basis for the window choice and evidence it against alternatives, or adopt the 1000-day setting with the clustering caveat stated. |
| V-03 | **Low** | Expected Shortfall is under-predicted by 28% on tail days (realised / predicted = 1.28). | Acceptable while ES is not used for limits. Must be closed before any FRTB-aligned ES use. |

---

## 8. Recommendation

**Approved for continued use for limit monitoring, subject to the following
conditions:**

1. The model is **not** approved as the sole input to regulatory capital while
   V-01 is open, given the observed red-zone outcome.
2. Exception reporting must be produced conditional on volatility regime, not only
   in aggregate. The aggregate number is technically correct and practically
   misleading.
3. V-01 to be remediated within one capital cycle. The challenger in this pack
   delivers equivalent coverage without the clustering and at a lower average VaR,
   so a remediation path already exists and has been evidenced.
4. Re-validation on the earlier of: remediation of V-01, a change to the window
   parameter, or twelve months.

---

## 9. Limitations of this validation

Stated so the reader can weigh the conclusions rather than take them.

- The committed evidence uses the synthetic data source, so the regimes are known
  by construction. On real data, regime labels must be estimated, and the section
  5.3 result would carry estimation error that it does not carry here.
- The challenger is refit every 20 business days rather than daily. Parameter drift
  within a refit interval is unmeasured and would slightly flatter or penalise the
  challenger by an unknown amount.
- A single challenger was used. A second challenger from a different family
  (filtered historical simulation, extreme value theory) would strengthen section 4
  and is the obvious next step.
- One portfolio, one currency, no optionality. Nothing here speaks to the model's
  behaviour on a non-linear book.
