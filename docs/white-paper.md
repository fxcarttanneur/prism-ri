# Prism-RI: An Exact, Audited Gross-to-Net Combined Ratio Walk for Reinsurance Held, from Swiss Local GAAP to IFRS 17

Dec 18, 2026 · Francois-Xavier Cart-Tanneur, Independent Consultant · White paper

## Abstract

A Swiss Property & Casualty insurer that buys reinsurance and reports on both the statutory basis (Local GAAP) and
IFRS 17 publishes two net Combined Ratios for the same treaties. Under Local GAAP the ceded accounts mirror the gross;
under IFRS 17 a reinsurance contract held is measured on its own, with its own contract boundary, a discounted Asset
for Incurred Claims, an allowance for reinsurer default and, where the underlying business is onerous, a
Loss-Recovery Component. The walk between the two net ratios is usually rebuilt after both ledgers have closed, and it
is the step that holds the close open longest.

This paper presents Prism-RI, an open-source Python pipeline that computes both ledgers from the same treaty cash
flows in a single deterministic run. The difference between the two net Combined Ratios splits exactly into the gross
spread, five reinsurance drivers (treaty boundary, commission and reinstatement presentation, discounting and risk
adjustment of recoveries, non-performance risk, Loss-Recovery Component) and one re-basing term. The split has no
residual and does not depend on the order of the drivers. A second result proves that, over the full run-off,
cumulative net profit is identical on both bases. Eight control gates check these identities and the inputs at every
close.

On a synthetic Swiss P&C insurer with CHF <!-- prism-ri:fact:gwp_total -->500<!-- /prism-ri:fact:gwp_total -->M of gross premium and five treaties, every control gate passed, the walk closed
exactly for every line and quarter, and the two ledgers agreed over the full run-off. No comparison with a manual close
is reported; the shorter close calendar is a design goal, not a measured result.

**Keywords:** IFRS 17, reinsurance contracts held, Loss-Recovery Component, Premium Allocation Approach, Combined
Ratio, P&C insurance, Local GAAP, financial close automation

**JEL:** G22, M41, M42, C63

## 1. Introduction

Reinsurance is where Local GAAP and IFRS 17 disagree most for a P&C insurer, and the disagreement is structural. Swiss
statutory accounts present ceded premiums, claims and commissions as the reinsurer's share of the gross figures.
IFRS 17.60-70A treats each treaty as a separate contract held. The result is a second set of net figures that differs
from the first for reasons of timing, measurement and presentation, and that Finance must explain every quarter.

The usual explanation is a spreadsheet walk assembled after the gross close, the ceded technical accounts and the
actuarial valuation of recoveries are all complete. Prism-RI makes the walk a by-product of the close. Its
contributions are:

1. an exact, order-independent decomposition of the net Combined Ratio spread into seven named steps, of which the
   first is the gross spread already explained by the companion project Prism-PC-Bridge (Section 3);
2. a proof that cumulative net profit is identical on both bases over the full run-off, which turns completeness of
   the walk into a testable property (Section 5);
3. eight control gates that check every accounting identity to CHF 1e-6 before any figure is released (Section 6);
4. a governance design in which an AI agent may draft commentary but never produce a figure (Section 6).

## 2. The two net Combined Ratios

With gross earned premium $$P_g$$, nominal gross claims $$L_g$$, gross expenses $$E_g$$ (B65 attributable plus B66
non-attributable), ceded earned premium $$P_c$$, ceded claims $$L_c$$, ceding commission $$C$$ and reinstatement
premium $$R$$:

$$
CR^{L}_{Net} = \frac{L_g + E_g - L_c - C}{P_g - P_c - R}.
$$

Under IFRS 17, the amounts recovered from reinsurers $$\text{REC}_i$$ comprise the present value of recoveries, the
change in the risk adjustment for risk transferred (IFRS 17.64), claims-contingent commission, less reinstatement
premiums, plus Loss-Recovery Component income (IFRS 17.66A), less the change in the non-performance allowance
(IFRS 17.63, 67). The allocation of reinsurance premiums $$\text{RIEXP}_i$$ is net of the fixed commission
(IFRS 17.86):

$$
CR^{I}_{Net} = \frac{ISE_g - \text{REC}_i}{ISR_g - \text{RIEXP}_i}.
$$

## 3. The exact walk

Each driver $$k$$ changes the numerator by $$n_k$$ and the denominator by $$d_k$$ when moving from the Local GAAP to the
IFRS 17 net basis. Because $$N_I = N_L + \sum_k n_k$$ and $$D_I = D_L + \sum_k d_k$$,

$$
CR^{I}_{Net} - CR^{L}_{Net} = \sum_k \frac{n_k - CR^{L}_{Net}\, d_k}{D_I}.
$$

Every effect is measured against the same reference ratio and the same final denominator, so there is no interaction
term and the order of the drivers does not matter. The gross driver is reported as the gross spread
$$\Delta CR_{Gross}$$ that the CFO already knows, and its difference from the net-basis effect is shown as a separate
re-basing term $$\varepsilon_{denom}$$. The full derivation is in
[Chapter 2](02-gross-to-net-bridge-math.md).

## 4. Results of the case study

The case study is a synthetic Swiss insurer with Motor Liability, Property and Commercial Liability, protected by a
sliding-scale quota share and a per-occurrence excess of loss on Motor, a surplus treaty and a catastrophe excess of
loss on Property, and a quota share on Commercial Liability. The year contains a run of large Motor losses, a Q2
windstorm, a Q3 maintenance cost shock and a Q4 fall in CHF rates.

<!-- prism-ri:table:bridge_fy_lob -->
| Step | Motor Liability | Property | Commercial Liability | Total |
| :--- | ---: | ---: | ---: | ---: |
| CR Net LGAAP | 99.45% | 93.61% | 117.40% | 100.66% |
| Gross LGAAP -> IFRS 17 spread | -4.06 | -4.21 | -0.40 | -3.38 |
| Treaty boundary / coverage pattern (IFRS 17.34) | +0.00 | -0.17 | +0.00 | -0.07 |
| Commission & reinstatement reclassification (IFRS 17.86) | +0.06 | +0.70 | -2.74 | -0.08 |
| AIC discounting & risk adjustment (IFRS 17.64) | -0.43 | -0.17 | -1.84 | -0.61 |
| Reinsurer non-performance risk (IFRS 17.63) | +0.00 | +0.00 | +0.05 | +0.01 |
| Loss-Recovery Component (IFRS 17.66A) | +0.00 | +0.00 | -0.74 | -0.15 |
| Denominator re-basing (gross -> net premium) | -1.46 | -1.54 | -0.16 | -1.24 |
| **CR Net IFRS 17** | **93.56%** | **88.23%** | **111.56%** | **95.15%** |
| Check: sum of steps − spread | < 1e-09 | < 1e-09 | < 1e-09 | < 1e-09 |
<!-- /prism-ri:table:bridge_fy_lob -->

*Table 1: FY2026 net Combined Ratio walk by line, in percentage points.*

For the portfolio, the net ratio is <!-- prism-ri:fact:total_fy_cr_net_lgaap -->100.66%<!-- /prism-ri:fact:total_fy_cr_net_lgaap --> under Local GAAP and
<!-- prism-ri:fact:total_fy_cr_net_ifrs17 -->95.15%<!-- /prism-ri:fact:total_fy_cr_net_ifrs17 --> under IFRS 17. Three findings stand out:

* **The gross walk carries most of the net spread.** The gross spread and its re-basing explain most of the net spread
  on Motor and Property. A net walk built without the gross walk cannot be reconciled.
* **Reinsurance-specific drivers sit where business is long-tailed or onerous.** On Commercial Liability the
  commission presentation, the discounting of recoveries and the Loss-Recovery Component together move the net ratio
  by several points. The year-end loss component of CHF <!-- prism-ri:fact:lc_q4 -->1.321<!-- /prism-ri:fact:lc_q4 -->M is offset by a recovery of
  CHF <!-- prism-ri:fact:loreco_q4 -->0.529<!-- /prism-ri:fact:loreco_q4 -->M.
* **Quarterly swings offset over the year.** Seasonal Property revenue and the treaty's own coverage pattern create
  large quarterly differences, explained by the treaty boundary step, that largely cancel over the full year.

<!-- prism-ri:table:bridge_total -->
| Step | 2026Q1 | 2026Q2 | 2026Q3 | 2026Q4 | FY2026 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| CR Net LGAAP | 91.71% | 111.69% | 107.53% | 91.95% | 100.66% |
| Gross LGAAP -> IFRS 17 spread | -1.96 | -8.90 | -6.67 | +2.71 | -3.38 |
| Treaty boundary / coverage pattern (IFRS 17.34) | -0.61 | +1.95 | +1.23 | -2.59 | -0.07 |
| Commission & reinstatement reclassification (IFRS 17.86) | +1.12 | -1.56 | -0.81 | +0.89 | -0.08 |
| AIC discounting & risk adjustment (IFRS 17.64) | -0.77 | -1.00 | -0.29 | -0.36 | -0.61 |
| Reinsurer non-performance risk (IFRS 17.63) | +0.02 | +0.02 | +0.01 | +0.01 | +0.01 |
| Loss-Recovery Component (IFRS 17.66A) | +0.00 | +0.00 | -0.35 | -0.24 | -0.15 |
| Denominator re-basing (gross -> net premium) | -0.61 | -2.82 | -2.66 | +1.49 | -1.24 |
| **CR Net IFRS 17** | **88.88%** | **99.37%** | **97.98%** | **93.86%** | **95.15%** |
| Check: sum of steps − spread | < 1e-09 | < 1e-09 | < 1e-09 | < 1e-09 | < 1e-09 |
<!-- /prism-ri:table:bridge_total -->

*Table 2: Net Combined Ratio walk by quarter, all lines. The last row is the residual checked by CTL-07.*

The full set of tables is in [Case study results](07-q1-q4-case-study.md).

## 5. Profit conservation

Each IFRS 17 item can be written as a Local GAAP item plus the change in a timing stock: the difference between
unearned premium and the liability or asset for remaining coverage, the discount on claims and recoveries, the risk
adjustments, the loss component, the Loss-Recovery Component and the non-performance allowance. Summing over the
run-off, the stock changes telescope. Every stock is equal at transition and nil at the horizon, so cumulative net
profit is the same on both bases ([Appendix C](appendix-c-conservation-proof.md)).

<!-- prism-ri:table:runoff -->
| Line | FY2026 profit LGAAP | FY2026 profit IFRS 17 | Cumulative to 2031Q4 LGAAP | Cumulative to 2031Q4 IFRS 17 | Difference (CHF) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Motor Liability | 0.791 | -1.154 | 10.262 | 10.262 | < 1e-06 |
| Property | 7.521 | 6.329 | 25.041 | 25.041 | < 1e-06 |
| Commercial Liability | -10.438 | -13.761 | -11.540 | -11.540 | < 1e-06 |
| Total | -2.126 | -8.587 | 23.764 | 23.764 | < 1e-06 |
<!-- /prism-ri:table:runoff -->

*Table 3: FY2026 and cumulative net profit to the horizon, CHF M.*

Conservation is the strongest single check that the walk is complete: a driver that was left out, or counted twice,
would leave a permanent difference between the ledgers.

## 6. Controls and governance

<!-- prism-ri:table:controls -->
| Control | Stage | Name | Result | Checks | Max abs diff (CHF) |
| :--- | :--- | :--- | :---: | ---: | ---: |
| CTL-01 | Treaty Cession | Treaty cession conservation | PASS | 701 | < 1e-06 |
| CTL-02 | Expense & Commission | Commission & B65/B66 expense tie-out | PASS | 653 | < 1e-06 |
| CTL-03 | Reinstatement | Reinstatement premium reconciliation | PASS | 49 | < 1e-06 |
| CTL-04 | AIC Discounting | AIC discounting & finance income isolation | PASS | 816 | < 1e-06 |
| CTL-05 | Default Risk (NPR) | Non-performance risk bounds | PASS | 390 | < 1e-06 |
| CTL-06 | Loss-Recovery | Loss-Recovery Component trigger | PASS | 255 | < 1e-06 |
| CTL-07 | Net Bridge Walk | Net combined ratio waterfall tie-out | PASS | 100 | < 1e-06 |
| CTL-08 | Run-Off Invariance | Multi-period net profit conservation | PASS | 56 | < 1e-06 |
<!-- /prism-ri:table:controls -->

*Table 4: Control gate results.*

The gates run between the computation and every output; a failure stops the close with a named exception. They are
specified in [Appendix B](appendix-b-controls.md).

An AI agent may draft the CFO's commentary and propose threshold flags. It reads only the Audit Pack, refers to
figures by name rather than typing them, and its draft reaches the repository only through a pull request that a
person approves. The design follows FINMA Guidance 08/2024 on the governance of artificial intelligence
([Chapter 6](06-ai-governance-controls.md)).

## 7. Limitations

* The data is synthetic. The treaty programme is deliberately simple: one treaty year, annual risk-attaching
  proportional treaties and losses-occurring excess of loss covers.
* The risk adjustment for risk transferred is a fixed proportion of the ceded present value, and the non-performance
  allowance uses a simple expected-credit-loss formula with no collateral.
* Swiss statutory accounts are modelled without a premium deficiency reserve, so the loss on the onerous Commercial
  Liability group appears as a timing difference.
* No comparison with a manual close is reported.

## 8. Conclusion

Reinsurance held does not have to be the last step of a dual-reporting close. When both ledgers are computed from the
same cash flows, the net Combined Ratio walk is an identity that can be checked at every close, and its completeness
can be proved over the run-off. Prism-RI, its data generator, tests and documentation are available at
[github.com/fxcarttanneur/prism-ri](https://github.com/fxcarttanneur/prism-ri) under the MIT licence, and releases are
archived on Zenodo under [DOI 10.5281/zenodo.25393819](https://doi.org/10.5281/zenodo.25393819).

## References

See [Appendix D](appendix-d-references.md).
