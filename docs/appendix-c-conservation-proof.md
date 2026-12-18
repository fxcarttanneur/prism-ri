# Appendix C: Mathematical Proof of Multi-Period Profit Conservation

**Claim.** For every line of business, cumulative undiscounted net underwriting profit over the full run-off is the same under Local GAAP and IFRS 17:

$$
\sum_{t=1}^{T} \Pi^{L}(t) = \sum_{t=1}^{T} \Pi^{I}(t).
$$

The two ledgers allocate the same nominal cash flows to different periods. They do not create or destroy profit. The proof below writes each IFRS 17 item as a Local GAAP item plus the change in a timing stock, and shows that every stock starts equal and ends at zero.

## C.1 Profit in each ledger

From Chapter 2, with all amounts net of reinsurance:

$$
\Pi^{L}(t) = D_L(t) - N_L(t) = \big(P_g - P_c - R\big) - \big(L_g + E_g - L_c - C\big),
$$

$$
\Pi^{I}(t) = \big(ISR_g - ISE_g\big) - \big(\text{RIEXP}_i - \text{REC}_i\big) + \text{IFIE}_{net} - E_{B66}.
$$

## C.2 Each IFRS 17 item as a Local GAAP item plus a stock change

Let $$\Delta X(t) = X(t) - X(t-1)$$.

1. **Revenue.** $$ISR_g(t) = P_g(t) + \Delta(\text{UPR} - \text{LRC})(t)$$. Revenue and earned premium differ only by the seasonal pattern; both earn the same written premium.
2. **Gross claims.** The PV roll-forward gives $$\text{PV}^{new}_g(t) + \text{Fin}_g(t) = L_g(t) - \Delta(\text{LIC}^{nom}_g - \text{LIC}^{PV}_g)(t)$$, i.e. the PV at incurrence plus finance expense equals nominal incurred less the change in the discount stock.
3. **Gross risk adjustment and loss component.** $$\Delta RA_g$$ and $$\Delta LC$$ are stock changes by definition.
4. **Expenses.** $$ISE_g$$ contains B65; $$\Pi^I$$ deducts B66 separately. Together they equal $$E_g$$.
5. **Reinsurance premium.** $$\text{RIEXP}_i(t) = (P_c - C^{fix})(t) + \Delta(\text{UPR}_c - \text{ARC})(t)$$, the ceded counterpart of item 1, with the fixed commission equal in both ledgers over the run-off (CTL-02).
6. **Recoveries.** $$V_c(t) + \text{RFIE}(t) = L_c(t) - \Delta(\text{LIC}^{nom}_c - \text{AIC}^{PV})(t)$$, the ceded counterpart of item 2.
7. **Reinsurance RA, NPR and LoReCo.** $$\Delta RA_c$$, $$\Delta NPR$$ and $$\Delta LoReCo$$ are stock changes by definition.
8. **Contingent commission and reinstatement premium.** Identical amounts appear in both ledgers; IFRS 17 only presents them differently (IFRS 17.86).

## C.3 Profit difference per period

Substituting items 1–8:

$$
\Pi^{I}(t) - \Pi^{L}(t) = \Delta S(t),
$$

where $$S$$ is the sum of the timing stocks, with signs:

$$
S = (\text{UPR} - \text{LRC}) + (\text{LIC}^{nom}_g - \text{LIC}^{PV}_g) - RA_g - LC - (\text{UPR}_c - \text{ARC}) - (\text{LIC}^{nom}_c - \text{AIC}^{PV}) + RA_c - NPR + LoReCo .
$$

## C.4 Summing over the run-off

The sum telescopes:

$$
\sum_{t=1}^{T}\big(\Pi^{I}(t) - \Pi^{L}(t)\big) = S(T) - S(0).
$$

* **Opening.** At transition the LRC equals the UPR (gross and ceded), there are no claims stocks for the policies in scope, and no loss component, RA, NPR or LoReCo has been recognised. Hence $$S(0) = 0$$.
* **Closing.** At the horizon all premium is earned, all claims and recoveries are paid, and every stock in $$S$$ is nil. Hence $$S(T) = 0$$.

Therefore $$\sum_t \Pi^I(t) = \sum_t \Pi^L(t)$$. $$\blacksquare$$

## C.5 Numerical check

CTL-08 checks the claim for every line and the total, and checks that each stock is nil at the horizon.

<!-- prism-ri:table:runoff -->
| Line | FY2026 profit LGAAP | FY2026 profit IFRS 17 | Cumulative to 2031Q4 LGAAP | Cumulative to 2031Q4 IFRS 17 | Difference (CHF) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Motor Liability | 0.791 | -1.154 | 10.262 | 10.262 | 1.30e-08 |
| Property | 7.521 | 6.329 | 25.041 | 25.041 | 0.00e+00 |
| Commercial Liability | -10.438 | -13.761 | -11.540 | -11.540 | 5.59e-09 |
| Total | -2.126 | -8.587 | 23.764 | 23.764 | 4.10e-08 |
<!-- /prism-ri:table:runoff -->

*Table C.1: FY2026 and cumulative net profit to the horizon, CHF M.*

The total difference is CHF <!-- prism-ri:fact:runoff_diff -->4.1e-08<!-- /prism-ri:fact:runoff_diff -->, against a tolerance of CHF 1e-6. The run-off path shows the gap $$S(t)$$ opening in 2026 and closing as claims are paid:

<!-- prism-ri:table:runoff_path -->
| Quarter end | Cum. profit LGAAP | Cum. profit IFRS 17 | Gap | LIC PV | AIC PV | LC | NPR |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026Q1 | 6.57 | 3.71 | -2.8529 | 55.23 | 20.44 | 0.000 | 0.0140 |
| 2026Q2 | -2.61 | -2.01 | 0.6026 | 125.28 | 54.47 | 0.000 | 0.0287 |
| 2026Q3 | -8.72 | -6.61 | 2.1032 | 159.18 | 63.91 | 0.819 | 0.0385 |
| 2026Q4 | -2.13 | -8.59 | -6.4610 | 176.76 | 67.57 | 1.321 | 0.0457 |
| 2027Q2 | 21.09 | 14.62 | -6.4681 | 179.15 | 67.46 | 0.225 | 0.0468 |
| 2027Q4 | 23.76 | 19.60 | -4.1686 | 133.01 | 50.89 | 0.000 | 0.0344 |
| 2028Q4 | 23.76 | 21.83 | -1.9378 | 57.09 | 22.72 | 0.000 | 0.0123 |
| 2029Q4 | 23.76 | 23.23 | -0.5364 | 14.66 | 6.00 | 0.000 | 0.0024 |
| 2030Q4 | 23.76 | 23.73 | -0.0358 | 0.95 | 0.39 | 0.000 | 0.0001 |
| 2031Q4 | 23.76 | 23.76 | -0.0000 | 0.00 | 0.00 | 0.000 | 0.0000 |
<!-- /prism-ri:table:runoff_path -->

*Table C.2: Cumulative profit and IFRS 17 timing stocks along the run-off, CHF M.*

## C.6 Robustness

`tests/test_ri_conservation.py` repeats the check under parallel shifts of the discount curve of −2%, 0 and +3%. Discount rates move profit between periods but never change the total, because every PV stock is nil at both ends of the run-off. The tests also check that the quarterly profits of the two ledgers do differ, so the conservation is not satisfied trivially, and that the profit gap in each period equals the change in the timing stocks.

## C.7 What conservation does not prove

Conservation shows that nothing is lost or double-counted between the ledgers. It does not show that an assumption is right: a wrong discount curve or a wrong payment pattern would still conserve profit. Those are checked by CTL-04 (against the curve file) and by the actuarial review of assumptions.
