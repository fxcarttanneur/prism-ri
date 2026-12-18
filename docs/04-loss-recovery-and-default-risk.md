# 4. Loss-Recovery Components & Reinsurer Default Risk

This chapter covers the two IFRS 17 items for reinsurance held that have no Local GAAP counterpart: the Loss-Recovery Component (IFRS 17.66A–66B, 70A) and the allowance for reinsurer non-performance (IFRS 17.63). It also describes the discounted AIC and its risk adjustment, which both depend on.

## 4.1 The Asset for Incurred Claims

For each treaty the AIC at quarter end $$t$$ is the present value of future recoveries on claims already incurred, plus the risk adjustment for the risk transferred, less the non-performance adjustment:

$$
\text{AIC}(t) = \underbrace{\sum_{s>t} \text{Rec}(s)\, v_t(s-t)}_{\text{PV of recoveries}} + RA_c(t) - NPR(t).
$$

The discount factors $$v_t(\tau) = (1 + y_t(\tau))^{-\tau}$$ come from the CHF spot curve at the valuation date plus an illiquidity adjustment (bottom-up approach, IFRS 17.B80). The run-off beyond 2026 is valued on the 31.12.2026 curve held constant. The curves are generated in `snb_yield_curves.csv`:

<!-- prism-ri:table:curves -->
| Valuation date | 3m | 1y | 2y | 3y | 5y | 10y | Illiquidity adj. |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 31.12.2025 | 0.41% | 0.58% | 0.72% | 0.80% | 0.89% | 0.97% | 0.40% |
| 31.03.2026 | 0.43% | 0.59% | 0.73% | 0.82% | 0.91% | 0.99% | 0.40% |
| 30.06.2026 | 0.49% | 0.65% | 0.79% | 0.87% | 0.96% | 1.04% | 0.40% |
| 30.09.2026 | 0.39% | 0.55% | 0.69% | 0.78% | 0.87% | 0.95% | 0.40% |
| 31.12.2026 | -0.36% | -0.20% | -0.06% | 0.02% | 0.11% | 0.19% | 0.40% |
<!-- /prism-ri:table:curves -->

*Table 4.1: CHF spot curves used for discounting.*

**Risk adjustment for risk transferred.** IFRS 17.64 sets the RA of a reinsurance contract held as the amount of risk transferred by the holder to the issuer. The model takes it as the same percentage of the ceded PV as the gross RA is of the gross PV, so that the ceded RA is the proportional share of the gross RA for quota shares.

**Roll-forward.** The PV stock moves by new claims, interest unwind, the effect of rate changes and payments:

$$
PV(t) = PV(t-1) + \text{New}(t) + \underbrace{\text{Unwind}(t) + \text{RateChange}(t)}_{\text{RFIE}(t)} - \text{Rec}(t).
$$

Insurance finance income goes to profit or loss (IFRS 17.88(a)), outside the service result. CTL-04 recomputes every PV directly from the curve file and checks the roll-forward and the split of finance income between unwind and rate change.

<!-- prism-ri:table:ifie -->
| Line | IFIE gross: unwind (expense) | IFIE gross: rate change (expense) | RFIE: unwind (income) | RFIE: rate change (income) | Net finance result (P&L) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Motor Liability | 0.308 | 0.633 | 0.113 | 0.256 | -0.572 |
| Property | 0.189 | 0.115 | 0.092 | 0.052 | -0.159 |
| Commercial Liability | 0.209 | 0.669 | 0.084 | 0.268 | -0.527 |
| Total | 0.706 | 1.418 | 0.289 | 0.576 | -1.259 |
<!-- /prism-ri:table:ifie -->

*Table 4.2: FY2026 insurance finance income and expenses, CHF M.*

## 4.2 The Loss-Recovery Component

### 4.2.1 The onerous test on the gross side

Under the PAA a group is tested for onerousness when facts and circumstances indicate it (IFRS 17.57). If the fulfilment cash flows relating to the remaining coverage exceed the carrying amount of the liability for remaining coverage, the difference is a loss component, recognised immediately in insurance service expenses (IFRS 17.58):

$$
LC(t) = \max\!\big(0,\ \text{FCF}^{rem}(t) - \text{LRC}(t)\big),
$$

with

$$
\text{FCF}^{rem}(t) = \sum_{i=1}^{3}\Big[\text{ELR}\cdot E(t+i)\cdot \sum_j p_j\, v_t(i+j)\,(1+ra) + m(t)\,E(t+i)\,v_t(i)\Big],
$$

where $$E(t+i)$$ is the premium still to be earned in quarter $$t+i$$, ELR the expected loss ratio, $$p_j$$ the payment pattern, $$ra$$ the RA loading and $$m(t)$$ the maintenance expense ratio.

In the case study the 2026 Commercial Liability group passes the test in Q1 and Q2. Two events then make it onerous:

1. a **maintenance cost shock** in Q3, when maintenance expenses rise from 10% to 25% of premium; and
2. a **fall in CHF rates** in Q4, which raises the PV of the remaining claims.

<!-- prism-ri:table:comliab_lc -->
| Quarter | Maint. ratio | 2y spot (incl. IA) | LRC 2026 group | FCF remaining coverage | Loss component | LoReCo (40%) | ΔLC in ISE | ΔLoReCo income |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026Q1 | 10% | 1.13% | 18.75 | 16.33 | 0.000 | 0.000 | 0.000 | 0.000 |
| 2026Q2 | 10% | 1.19% | 31.25 | 27.20 | 0.000 | 0.000 | 0.000 | 0.000 |
| 2026Q3 | 25% | 1.09% | 37.50 | 38.32 | 0.819 | 0.328 | 0.819 | 0.328 |
| 2026Q4 | 25% | 0.34% | 37.50 | 38.82 | 1.321 | 0.529 | 0.502 | 0.201 |
<!-- /prism-ri:table:comliab_lc -->

*Table 4.3: Commercial Liability 2026 group: onerous test and Loss-Recovery Component, CHF M.*

### 4.2.2 The recovery on the held side

Since the 2020 amendments, an entity that holds proportional reinsurance covering an onerous group recognises income when it recognises the loss, provided the reinsurance contract was entered into before or at the same time as the onerous contracts (IFRS 17.66A). The amount is the loss multiplied by the share of claims the entity expects to recover (IFRS 17.66B):

$$
LoReCo(t) = LC(t)\times q.
$$

The Loss-Recovery Component then tracks the loss component: it unwinds as the loss component unwinds and cannot exceed the share of the loss component the entity expects to recover (IFRS 17.B119C–B119F). The quota share on Commercial Liability is risk-attaching and incepted with the underlying policies, so it qualifies. At year end the loss component is CHF <!-- prism-ri:fact:lc_q4 -->1.321<!-- /prism-ri:fact:lc_q4 -->M and the recovery CHF <!-- prism-ri:fact:loreco_q4 -->0.529<!-- /prism-ri:fact:loreco_q4 -->M.

Non-proportional covers do not produce a Loss-Recovery Component in the model. The excess of loss layers recover only individual large or catastrophe losses, not a fixed share of all claims, and they cover lines that are not onerous. CTL-06 checks the trigger, the proportion and the absence of a LoReCo on non-proportional treaties.

### 4.2.3 Local GAAP

Swiss statutory accounts have no loss component. An expected loss on unexpired risk is covered by a premium deficiency reserve where the insurer's own reserving guidelines require one, and the ceded share follows the same rule. The model does not book a premium deficiency reserve, so the Commercial Liability loss and its recovery appear as a timing difference that reverses as the coverage runs off.

## 4.3 Reinsurer non-performance risk

IFRS 17.63 requires the measurement of reinsurance held to reflect the risk of non-performance by the issuer, including the effects of collateral and losses from disputes. Changes are recognised in profit or loss (IFRS 17.67). The model uses an expected-credit-loss approach:

$$
NPR(t) = \text{LGD}\times \sum_{s>t} \text{Rec}(s)\, v_t(s-t)\,\Big(1 - (1 - \text{PD})^{(s-t)/4}\Big),
$$

with an annual probability of default by rating and a loss given default of 55% (60% for the weakest-rated counterparty). The allowance is a deduction from the AIC.

<!-- prism-ri:table:npr -->
| Treaty | Counterparty | PD (annual) | LGD | YE AIC PV (CHF M) | YE NPR (CHF M) | NPR / AIC (bp) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `MOT_QS30` | Reinsurer A (AA-) | 0.03% | 55% | 24.510 | 0.0046 | 1.87 |
| `MOT_XL2X1` | Reinsurer B (A+) | 0.05% | 55% | 4.767 | 0.0020 | 4.15 |
| `PRP_SURPLUS` | Reinsurer A (AA-) | 0.03% | 55% | 10.045 | 0.0009 | 0.88 |
| `PRP_CAT15X5` | Cat panel C (A) | 0.08% | 55% | 2.496 | 0.0005 | 2.03 |
| `CLB_QS40` | Reinsurer D (A-) | 0.15% | 60% | 25.754 | 0.0377 | 14.64 |
<!-- /prism-ri:table:npr -->

*Table 4.4: Year-end non-performance allowance by treaty.*

The allowance is small for highly rated counterparties and short-tailed business. It matters on the long-tailed Commercial Liability quota share placed with the A- reinsurer, where the allowance is largest relative to the AIC. CTL-05 checks that the allowance stays within $$[0, \text{LGD}\times\text{exposure}]$$, is nil without exposure, and that its changes add up to zero over the run-off.

## 4.4 Effect on the net ratio

In the walk the Loss-Recovery Component and the non-performance allowance enter only the numerator. On Commercial Liability the year's walk shows <!-- prism-ri:fact:comliab_fy_d_loss_rec -->-0.74<!-- /prism-ri:fact:comliab_fy_d_loss_rec --> points for the Loss-Recovery Component and <!-- prism-ri:fact:comliab_fy_d_npr_cr -->+0.05<!-- /prism-ri:fact:comliab_fy_d_npr_cr --> points for non-performance risk. For the portfolio the figures are <!-- prism-ri:fact:total_fy_d_loss_rec -->-0.15<!-- /prism-ri:fact:total_fy_d_loss_rec --> and <!-- prism-ri:fact:total_fy_d_npr_cr -->+0.01<!-- /prism-ri:fact:total_fy_d_npr_cr --> points.
