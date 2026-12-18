# 3. Treaty Mechanics: Local GAAP vs. IFRS 17

The treaty engine (`prism_ri.treaty_engine`) produces one nominal set of cash flows per treaty. Both ledgers read from it, so every difference between them comes from measurement and presentation, never from different data. This chapter describes each treaty type and how it is accounted for under each regime.

## 3.1 Common timing conventions

* The valuation grid is quarterly. Index $$t=0$$ is the opening balance sheet at 31.12.2025, $$t=1,\dots,4$$ are the 2026 quarters, and the run-off continues to the horizon $$T$$ (<!-- prism-ri:fact:horizon -->2031Q4<!-- /prism-ri:fact:horizon -->).
* Annual policies are written at the start of each quarter and earned pro rata over four quarters. Policies written in the last three quarters of 2025 form the opening unearned premium. At transition the IFRS 17 liability for remaining coverage equals the LGAAP unearned premium reserve, which CTL-08 checks.
* Claims arise in the accident quarter and are paid along line-specific payment patterns. Large and catastrophe losses are modelled as individual events (Appendix A).
* Reinsurance cash flows follow the underlying cash flows: recoveries are paid when the gross claim is paid.

The programme itself is generated from `data/synthetic/treaties_master.csv`:

<!-- prism-ri:table:treaty_terms -->
| Treaty | Line | Type | Basis | Terms | Ceding commission | Counterparty |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `MOT_QS30` | Motor Liability | QS | risk attaching | 30% quota share | sliding 20%–30% (prov. 25% at LR 65%, slope 0.5) | Reinsurer A (AA-) |
| `MOT_XL2X1` | Motor Liability | XOL | losses occurring | CHF 2M xs CHF 1M, 2 reinst. @ 50%; rate 2.5% of subject premium | none | Reinsurer B (A+) |
| `PRP_SURPLUS` | Property | SURPLUS | risk attaching | 9 lines × CHF 2M retention; effective cession 32.75% | flat 22% | Reinsurer A (AA-) |
| `PRP_CAT15X5` | Property | CAT_XOL | losses occurring | CHF 15M xs CHF 5M, 1 reinst. @ 100%; rate 1.0% of subject premium | none | Cat panel C (A) |
| `CLB_QS40` | Commercial Liability | QS | risk attaching | 40% quota share | flat 28% | Reinsurer D (A-) |
<!-- /prism-ri:table:treaty_terms -->

*Table 3.1: Treaty programme of the case study.*

## 3.2 Quota share with sliding-scale commission (Motor)

The quota share cedes a fixed share $$q$$ of premiums and claims:

$$
P_c(t) = q\,P_g(t), \qquad L_c(t) = q\,L_g(t).
$$

The ceding commission is provisional at a rate $$c_0$$ and adjusts with the ceded loss ratio along a slope $$s$$, within a floor and a cap:

$$
c(\text{LR}) = \min\!\big(c_{max},\ \max(c_{min},\ c_0 - s\,(\text{LR} - \text{LR}_0))\big).
$$

The engine splits the commission into two parts:

* the **fixed** part, $$c_{min}\,P_c$$, payable whatever the claims experience; and
* the **contingent** part, $$(c(\text{LR}) - c_{min})\,P_c$$, which depends on claims.

| | Local GAAP | IFRS 17 |
| :--- | :--- | :--- |
| Ceded premium | earned with the gross premium | allocation of premiums paid, net of the fixed commission (IFRS 17.86) |
| Fixed commission | income, deducted from acquisition costs | reduction of the reinsurance premium |
| Contingent commission | income, deducted from acquisition costs | part of the amounts recovered (claims-contingent) |
| Ceded claims | nominal share of gross reserves | AIC: PV of recoveries plus RA for risk transferred, less NPR |

CTL-02 checks that fixed plus contingent commission equals the total commission, that the rate stays within its corridor, and that the fixed commission is the same in both ledgers over the run-off.

## 3.3 Surplus treaty (Property)

A surplus treaty cedes a risk-by-risk share that depends on the sum insured. With retention $$M$$ and capacity of $$n$$ lines, a risk with sum insured $$S_j$$ is ceded at

$$
q_j = \frac{\min\!\big(\max(S_j - M, 0),\ nM\big)}{S_j}.
$$

The portfolio's effective cession is the premium-weighted average of $$q_j$$ over the risk profile in `property_risk_profile.csv`:

<!-- prism-ri:table:risk_profile -->
| Band | Sum insured (CHF M) | Premium share | Surplus cession |
| :--- | ---: | ---: | ---: |
| B1 | 0.5 | 18.23% | 0.00% |
| B2 | 1.0 | 16.66% | 0.00% |
| B3 | 2.0 | 17.36% | 0.00% |
| B4 | 4.0 | 16.09% | 50.00% |
| B5 | 8.0 | 13.24% | 75.00% |
| B6 | 15.0 | 10.33% | 86.67% |
| B7 | 25.0 | 8.09% | 72.00% |
| **Effective** |  | 100.00% | **32.75%** |
<!-- /prism-ri:table:risk_profile -->

*Table 3.2: Property risk profile and the resulting surplus cession.*

The effective share for the case study is <!-- prism-ri:fact:surplus_share -->32.75%<!-- /prism-ri:fact:surplus_share -->. CTL-01 checks that the share in `treaties_master.csv` equals the share computed from the profile, so a change to the profile cannot drift away from the treaty terms unnoticed. Commission is flat, so under IFRS 17 it reduces the reinsurance premium in full.

## 3.4 Per-occurrence excess of loss with reinstatements (Motor)

The Motor excess of loss protects the retention left after the quota share. For each large loss $$X_e$$, the amount subject to the layer is the retained part $$(1-q)X_e$$, and the recovery is

$$
\text{Rec}_e = \min\!\big(\max((1-q)X_e - D,\ 0),\ \ell\big)
$$

for a layer of limit $$\ell$$ excess of deductible $$D$$. The total of recoveries in a treaty year is capped at $$(1+k)\ell$$, where $$k$$ is the number of reinstatements.

**Premium.** The deposit premium is a rate on the subject earned premium, earned over the treaty year.

**Reinstatement premium.** Each recovery reinstates the layer, at a cost pro rata as to amount:

$$
R_e = r\cdot \rho \cdot P^{XL}_{year}\cdot \frac{\text{reinstated}_e}{\ell},
$$

where $$r$$ is the reinstatement rate and $$\rho$$ is the rate on subject premium. Only the first $$k\ell$$ of recoveries are reinstated. CTL-03 checks the booked total against

$$
\sum_e R_e = r\,\rho\,P^{XL}_{year}\cdot \frac{\min(\sum_e \text{Rec}_e,\ k\ell)}{\ell}.
$$

| | Local GAAP | IFRS 17 |
| :--- | :--- | :--- |
| Deposit premium | ceded premium | allocation of premiums paid |
| Reinstatement premium | additional ceded premium | deducted from amounts recovered (contingent on claims, IFRS 17.86) |
| Recovery | ceded claims, nominal | AIC, discounted, with RA and NPR |

## 3.5 Catastrophe excess of loss (Property)

The catastrophe cover works like the Motor excess of loss, on an event basis and after the surplus. The case study contains one windstorm in Q2: gross loss CHF <!-- prism-ri:fact:cat_gross -->26.0<!-- /prism-ri:fact:cat_gross -->M, recovery CHF <!-- prism-ri:fact:cat_recovery -->12.484<!-- /prism-ri:fact:cat_recovery -->M, and a reinstatement premium of CHF <!-- prism-ri:fact:cat_reinst -->1.498<!-- /prism-ri:fact:cat_reinst -->M at 100%. The reinstatement premium is booked in the accident quarter in both ledgers, which CTL-03 checks.

## 3.6 Contract boundary and coverage pattern (IFRS 17.34)

The treaties in the case study are annual. Proportional treaties are written on a risk-attaching basis, and the excess of loss covers on a losses-occurring basis.

* **Local GAAP.** Ceded premium is earned in step with the gross premium it relates to. There is no separate earning pattern for the treaty.
* **IFRS 17.** The reinsurance contract held is a separate contract with its own boundary. Under the PAA, the allocation of premiums paid follows the expected pattern of the treaty's coverage (IFRS 17.B126 by analogy, applied through IFRS 17.69–70). For a risk-attaching treaty the coverage is the underlying claims, so the allocation follows the gross insurance revenue pattern of the covered policies.

The two patterns coincide for Motor and Commercial Liability, whose revenue is earned evenly. They differ for Property, whose IFRS 17 revenue for 2026 policies follows the seasonal storm exposure. The treaty boundary step $$\Delta_{TB}$$ in the walk measures exactly that difference. It reverses over the coverage period, as Appendix C shows.

## 3.7 What both ledgers share

The table below gives FY2026 results by treaty. Ceded premium, commission, reinstatement premium and ceded incurred claims are the same nominal amounts in both ledgers. The IFRS 17 columns differ only through the allocation pattern, discounting, the risk adjustment, non-performance risk and the Loss-Recovery Component.

<!-- prism-ri:table:treaty_results -->
| Treaty | Ceded prem. LGAAP | RI prem. alloc. IFRS 17 | Fixed comm. | Contingent comm. | Reinst. prem. | Ceded incurred | YE ceded LIC (nom.) | YE AIC (PV) | YE RA ceded | YE NPR | YE LoReCo |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `MOT_QS30` | 66.00 | 66.00 | 13.20 | 1.90 | 0.00 | 46.42 | 24.59 | 24.51 | 0.98 | 0.005 | 0.00 |
| `MOT_XL2X1` | 5.50 | 5.50 | 0.00 | 0.00 | 5.50 | 6.00 | 4.79 | 4.77 | 0.19 | 0.002 | 0.00 |
| `PRP_SURPLUS` | 58.95 | 58.66 | 12.97 | 0.00 | 0.00 | 38.03 | 10.05 | 10.04 | 0.30 | 0.001 | 0.00 |
| `PRP_CAT15X5` | 1.80 | 1.79 | 0.00 | 0.00 | 1.50 | 12.48 | 2.50 | 2.50 | 0.07 | 0.001 | 0.00 |
| `CLB_QS40` | 40.00 | 40.00 | 11.20 | 0.00 | 0.00 | 30.09 | 25.90 | 25.75 | 1.80 | 0.038 | 0.53 |
<!-- /prism-ri:table:treaty_results -->

*Table 3.3: FY2026 results and year-end positions by treaty, CHF M.*
