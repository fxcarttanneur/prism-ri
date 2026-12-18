# 2. Gross-to-Net Combined Ratio Bridge Mathematics

This chapter defines the two net combined ratios and derives the seven-step walk between them. The decomposition is an algebraic identity: it holds to machine precision for every line and every period, which is what control gate CTL-07 checks (Appendix B). The implementation is `prism_ri.ri_bridge.bridge_row`.

## 2.1 Notation

For one line of business and one reporting period, all amounts in CHF:

| Symbol | Meaning | Ledger |
| :--- | :--- | :--- |
| $$P_g$$ | Gross earned premium | LGAAP |
| $$L_g$$ | Gross incurred claims, nominal | LGAAP |
| $$E_g$$ | Gross expenses: acquisition and maintenance (B65) plus non-attributable overhead (B66) | LGAAP |
| $$P_c$$ | Ceded earned premium | LGAAP |
| $$L_c$$ | Ceded incurred claims, nominal | LGAAP |
| $$C$$ | Ceding commission, fixed $$C^{fix}$$ plus claims-contingent $$C^{var}$$ | both |
| $$R$$ | Reinstatement premium booked on XoL recoveries | both |
| $$ISR_g$$ | Insurance revenue (PAA, IFRS 17.B126) | IFRS 17 |
| $$ISE_g$$ | Insurance service expenses: PV of incurred claims, change in RA, change in loss component, B65 expenses | IFRS 17 |
| $$A_c$$ | Allocation of reinsurance premiums paid (ARC), over the treaty's own coverage pattern | IFRS 17 |
| $$V_c$$ | PV of recoveries at incurrence, from the treaty's own AIC | IFRS 17 |
| $$\Delta RA_c$$ | Change in risk adjustment for risk transferred (IFRS 17.64) | IFRS 17 |
| $$\Delta NPR$$ | Change in non-performance allowance (IFRS 17.63(b)) | IFRS 17 |
| $$\Delta LoReCo$$ | Loss-Recovery Component income (IFRS 17.66A) | IFRS 17 |

B66 overheads are not attributable to fulfilment and sit outside insurance service expenses (IFRS 17.B66(d)), which is one of the reasons the gross ratios differ.

## 2.2 The two net ratios

**Local GAAP.** Ceded items mirror the gross. Commission reduces expenses, and the reinstatement premium is an additional ceded premium:

$$
CR^{L}_{Net} = \frac{N_L}{D_L}
= \frac{L_g + E_g - L_c - C^{fix} - C^{var}}{P_g - P_c - R}
$$

**IFRS 17.** IFRS 17.86 requires income and expenses from reinsurance held to be presented separately from insurance contracts issued. Amounts that are not contingent on claims (the fixed commission) reduce the premium allocation. Claims-contingent amounts (the sliding-scale commission, the reinstatement premium) belong to the amounts recovered. For a net ratio on the insurer's reporting basis we therefore define:

$$
\text{REC}_i = V_c + \Delta RA_c + C^{var} - R + \Delta LoReCo - \Delta NPR,
\qquad
\text{RIEXP}_i = A_c - C^{fix}
$$

$$
CR^{I}_{Net} = \frac{N_I}{D_I} = \frac{ISE_g - \text{REC}_i}{ISR_g - \text{RIEXP}_i}
$$

Insurance finance income and expenses (IFIE and RFIE) stay out of both ratios, as the companion `Prism-PC-Bridge` does for the gross walk. They come back in the profit conservation of Appendix C.

## 2.3 Exact additive decomposition

Write each driver $$k$$ as a pair $$(n_k, d_k)$$: its contribution to the change in the numerator and in the denominator when moving from the LGAAP net basis to the IFRS 17 net basis, so that

$$
N_I = N_L + \sum_k n_k, \qquad D_I = D_L + \sum_k d_k .
$$

Then

$$
CR^{I}_{Net} - CR^{L}_{Net}
= \frac{N_L + \sum_k n_k}{D_I} - \frac{N_L}{D_L}
= \frac{\sum_k n_k - CR^{L}_{Net}\,\sum_k d_k}{D_I}
= \sum_k \underbrace{\frac{n_k - CR^{L}_{Net}\, d_k}{D_I}}_{\text{effect}_k}.
$$

The middle step uses $$N_L = CR^L_{Net}\,D_L$$ and $$D_I - D_L = \sum_k d_k$$. No ordering, interaction term or residual is involved, because every effect is measured against the same reference ratio and the same final denominator.

The six drivers in CHF are:

| Driver $$k$$ | $$n_k$$ | $$d_k$$ |
| :--- | :--- | :--- |
| Gross | $$ISE_g - (L_g + E_g)$$ | $$ISR_g - P_g$$ |
| Treaty boundary / coverage pattern | $$0$$ | $$-\big[(A_c - C^{fix}_I) - (P_c - C^{fix}_L)\big]$$ |
| Commission & reinstatement | $$C^{fix}_L + R$$ | $$C^{fix}_L + R$$ |
| AIC discounting & RA | $$-(V_c + \Delta RA_c - L_c)$$ | $$0$$ |
| Non-performance risk | $$\Delta NPR$$ | $$0$$ |
| Loss-Recovery Component | $$-\Delta LoReCo$$ | $$0$$ |

Adding up the rows reproduces $$N_I - N_L$$ and $$D_I - D_L$$ exactly. Appendix C gives the line-by-line proof.

## 2.4 Reporting the gross step on the gross basis

The effect of the gross driver measured on the net basis, $$(n_{gross} - CR^L_{Net} d_{gross})/D_I$$, is not the number a reader will recognise. The CFO already knows the gross spread from the gross bridge:

$$
\Delta CR_{Gross} = \frac{ISE_g}{ISR_g} - \frac{L_g + E_g}{P_g}.
$$

The walk therefore shows $$\Delta CR_{Gross}$$ as its first step and books the difference to a separate, named step:

$$
\varepsilon_{denom} = \frac{n_{gross} - CR^L_{Net}\, d_{gross}}{D_I} - \Delta CR_{Gross}.
$$

$$\varepsilon_{denom}$$ is the **re-basing effect**. The same gross change in CHF moves the net ratio more than the gross ratio, because the net premium is smaller than the gross premium and the reference ratio is the net one. It is not an error term: it is fully determined and CTL-07 checks it to $$10^{-9}$$. The full walk is then

$$
\Delta CR_{Net} = \Delta CR_{Gross} + \Delta_{TB} + \Delta_{Comm/Reinst} + \Delta_{AIC} + \Delta_{NPR} + \Delta_{LoReCo} + \varepsilon_{denom}.
$$

## 2.5 Reading the drivers

* **Gross spread** ($$\Delta CR_{Gross}$$). Inherited from the gross bridge: discounting of gross claims, the gross risk adjustment, B66 overheads leaving the ratio, the gross loss component and the seasonal revenue pattern of Property.
* **Treaty boundary / coverage pattern** ($$\Delta_{TB}$$). Under LGAAP the ceded premium is earned in step with the gross premium. Under IFRS 17 the allocation of premiums paid follows the treaty's own expected pattern of coverage (IFRS 17.B126 applied to the held contract) within its own boundary (IFRS 17.34). Where gross revenue is seasonal, as for Property, the two patterns diverge inside the year and converge over the coverage period.
* **Commission and reinstatement** ($$\Delta_{Comm/Reinst}$$). A pure presentation step. Moving the same amount into both numerator and denominator lowers a ratio above 100% and raises a ratio below 100%.
* **AIC discounting and RA** ($$\Delta_{AIC}$$). The ceded share of claims is recognised at present value, plus the risk adjustment for the risk transferred to the reinsurer. The effect grows with the duration of the ceded reserves.
* **Non-performance risk** ($$\Delta_{NPR}$$). A small charge that grows with the ceded AIC and with the counterparty's probability of default.
* **Loss-Recovery Component** ($$\Delta_{LoReCo}$$). Non-zero only when an underlying group is onerous and covered by proportional reinsurance entered into before or with the onerous contracts (IFRS 17.66A).
* **Re-basing** ($$\varepsilon_{denom}$$). See Section 2.4.

## 2.6 Worked example: the FY2026 total

The CHF walk below feeds the ratio walk of Chapter 7. Each row is a pair $$(n_k, d_k)$$ from the table in Section 2.3.

<!-- prism-ri:table:bridge_chf -->
| Driver (FY2026, total) | Numerator change n_k (CHF M) | Denominator change d_k (CHF M) |
| :--- | ---: | ---: |
| Gross LGAAP → IFRS 17 | -17.741 | -0.900 |
| Treaty boundary / coverage pattern | 0.000 | 0.239 |
| Commission & reinstatement reclass | 44.368 | 44.368 |
| AIC discount & RA | -2.235 | 0.000 |
| Non-performance risk | 0.046 | 0.000 |
| Loss-Recovery Component | -0.529 | 0.000 |
| **Net numerator / denominator change** | **23.909** | **43.707** |
| Net numerator N (LGAAP → IFRS 17) | 322.874 → 346.783 |  |
| Net denominator D (LGAAP → IFRS 17) |  | 320.748 → 364.455 |
<!-- /prism-ri:table:bridge_chf -->

*Table 2.1: FY2026 CHF numerator and denominator changes by driver, all lines.*

Two features are worth noting. The commission and reinstatement step is large in CHF but moves both sides equally, so its ratio effect is small. The gross step changes the denominator by the difference between IFRS 17 insurance revenue and LGAAP earned premium, which for annual policies written at quarter starts comes mainly from the seasonal Property pattern.

## 2.7 Properties

1. **Exactness.** $$\sum_k \text{effect}_k = CR^I_{Net} - CR^L_{Net}$$ identically. CTL-07 checks it for every line and period.
2. **Additivity across periods in CHF, not in ratios.** The CHF pairs $$(n_k, d_k)$$ add up across quarters and lines. Ratio effects do not, because each period has its own denominator. The full-year walk is computed from full-year CHF aggregates, not by adding quarterly points.
3. **Additivity across lines in CHF.** CTL-07 also checks that the line CHF pairs add up to the total.
4. **Order independence.** The result does not depend on the order in which the drivers are listed, unlike sequential step-in methods.

The interactive notebook [`notebooks/01_ri_gross_to_net_walk.ipynb`](../notebooks/01_ri_gross_to_net_walk.ipynb) recomputes every step from the ledger and draws the waterfall.
