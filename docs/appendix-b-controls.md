# Appendix B: Control Gate Formal Specifications

Each gate is a function in `prism_ri.controls`. It returns the number of checks performed and the largest absolute difference found, and raises its exception on the first failure. Monetary identities use a tolerance $$\tau = 10^{-6}$$ CHF; ratio identities use $$10^{-9}$$.

Notation: $$\ell$$ = line, $$k$$ = treaty, $$t$$ = quarter, $$T$$ = horizon, $$|x| \le \tau$$ means "equal within tolerance".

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

*Table B.1: Results on the case study.*

## CTL-01 Treaty cession conservation (`TreatyConservationError`)

For every line $$\ell$$ and quarter $$t$$:

$$
\Big|\, L_g(\ell,t) - \textstyle\sum \text{triangle increments}\,\Big| \le \tau, \qquad
\Big|\, L_g - L_c - L_{net} \,\Big| \le \tau, \qquad
0 \le L_c(k,t) \le L_g(\ell,t),
$$

and for every treaty: cumulative ceded paid never exceeds cumulative ceded incurred and equals it at $$T$$; proportional ceded premium equals share × gross earned premium; GL ceded written premium equals the engine. For every XoL event, gross loss − prior cession − recovery = retained loss ≥ 0. The surplus share in `treaties_master.csv` equals the share computed from the risk profile.

## CTL-02 Commission and expense tie-out (`CommissionTieOutError`)

$$
\Big|\textstyle\sum_{cc}\text{GL}(\ell,t,a,cc) - E_a(\ell,t)\Big| \le \tau \quad a \in \{\text{B65\_ACQ}, \text{B65\_MAINT}, \text{B66}\},
$$

$$E_{B65} + E_{B66} = E_g$$; insurance service expenses contain B65 only; $$C = C^{fix} + C^{var}$$ with $$C^{var} \ge 0$$; $$c_{min} \le c(t) \le c_{max}$$; the fixed commission is equal in both ledgers over the run-off; XoL treaties pay no commission.

## CTL-03 Reinstatement premium (`ReinstatementError`)

For each XoL treaty and treaty year:

$$
\Big|\textstyle\sum_e R_e - r\,\rho\,P^{XL}_{year}\,\frac{\min(\sum_e \text{Rec}_e,\ k\ell)}{\ell}\Big| \le \tau,
\qquad \textstyle\sum_e \text{Rec}_e \le (1+k)\,\ell,
\qquad 0 \le \text{Rec}_e \le \ell,
$$

each event's premium is pro rata as to amount and is booked in the accident quarter.

## CTL-04 AIC discounting (`ValuationTieOutError`)

For every gross line and treaty, independently of the valuation module:

$$
\Big| PV(t) - \textstyle\sum_{s>t} CF(s)\,(1 + y_t(\tfrac{s-t}{4}) + \text{IA})^{-(s-t)/4} \Big| \le \tau,
$$

$$
PV(t-1) + \text{New}(t) + \text{Fin}(t) - CF(t) = PV(t), \qquad \text{Unwind}(t) + \text{RateChange}(t) = \text{Fin}(t),
$$

$$\sum_t \text{New}(t) + \sum_t \text{Fin}(t) = \sum_t CF(t)$$; nominal reserve = cumulative incurred − cumulative paid; $$PV(T) = 0$$.

## CTL-05 Non-performance risk (`NonPerformanceRiskError`)

$$
0 \le NPR(k,t) \le \min\!\big(PV_c(k,t) + RA_c(k,t),\ \text{LGD}_k \cdot PV_c(k,t)\big),
$$

$$NPR = 0$$ when there is no exposure, $$\sum_{t=1}^{T}\Delta NPR(k,t) = 0$$ and $$NPR(k,T) = 0$$.

## CTL-06 Loss-Recovery Component (`LossRecoveryMismatchError`)

For every proportional treaty $$k$$ on line $$\ell$$ with share $$q_k$$:

$$
LC(\ell,t) \ge 0, \qquad
LC(\ell,t) > 0 \Rightarrow |LoReCo(k,t) - q_k\,LC(\ell,t)| \le \tau, \qquad
LC(\ell,t) = 0 \Rightarrow LoReCo(k,t) = 0,
$$

non-proportional treaties carry no LoReCo, and $$LoReCo(k,T) = 0$$.

## CTL-07 Net bridge walk (`BridgeTieOutError`)

For every line and period (quarters and full year):

$$
\Big| CR^{L}_{Net} + \Delta CR_{Gross} + \Delta_{TB} + \Delta_{Comm/Reinst} + \Delta_{AIC} + \Delta_{NPR} + \Delta_{LoReCo} + \varepsilon_{denom} - CR^{I}_{Net} \Big| \le 10^{-9},
$$

$$
\Big|\varepsilon_{denom} - \Big(\tfrac{n_{gross} - CR^L_{Net}\,d_{gross}}{D_I} - \Delta CR_{Gross}\Big)\Big| \le 10^{-9},
\qquad
\Big|N_L + \textstyle\sum_k n_k - N_I\Big| \le \tau,
\qquad
\Big|D_L + \textstyle\sum_k d_k - D_I\Big| \le \tau,
$$

and the CHF numerators and denominators of the lines add up to the total.

## CTL-08 Run-off invariance (`RunOffInvarianceError`)

For every line and the total:

$$
\Big| \sum_{t=1}^{T} \Pi^{L}(t) - \sum_{t=1}^{T} \Pi^{I}(t) \Big| \le \tau,
\qquad
\Pi^{I}(t) = \underbrace{(ISR_g - ISE_g) - (\text{RIEXP}_i - \text{REC}_i)}_{\text{net insurance service result}} + \text{IFIE}_{net}(t) - E_{B66}(t),
$$

every IFRS 17 timing stock (gross LIC PV and RA, AIC PV and RA, NPR, LC, LoReCo, the difference between LRC and UPR) is nil at $$T$$, and the opening LRC equals the opening UPR at transition.

## Tamper tests

`tests/test_controls.py` corrupts one result at a time by as little as one cent (a ceded premium, ceded claims above gross, a B65 expense, the commission split, a reinstatement premium, an AIC stock, a finance income amount, an NPR value, a LoReCo amount, a bridge step, a run-off flow) and checks that the matching exception is raised. A gate that cannot fail is not a control.
