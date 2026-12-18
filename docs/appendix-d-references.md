# Appendix D: Regulatory & Technical References

## D.1 IFRS 17 Insurance Contracts

IFRS Foundation, *IFRS 17 Insurance Contracts*, as amended in June 2020 (effective 1 January 2023). Paragraphs referred to in this paper:

| Paragraph | Subject | Where used |
| :--- | :--- | :--- |
| 34 | Contract boundary | Ch. 3 treaty boundary step |
| 36–37 | Discounting; risk adjustment for non-financial risk | Ch. 4 gross LIC |
| 57–58 | Onerous groups under the PAA | Ch. 4, Ch. 7 loss component |
| 60–70A | Reinsurance contracts held | Ch. 2–4 throughout |
| 63 | Non-performance risk of the reinsurer | Ch. 4 NPR |
| 64 | Risk adjustment for risk transferred | Ch. 4 AIC |
| 87–88 | Reinsurance finance income; P&L option | Ch. 4 RFIE |
| 66A–66B, 70A | Loss-Recovery Component | Ch. 4, Ch. 7 |
| 67 | Changes in non-performance risk in profit or loss | Ch. 4 |
| 69–70 | PAA for reinsurance contracts held | Ch. 3 |
| 86 | Presentation of income and expenses from reinsurance held | Ch. 2 commission and reinstatement step |
| B65–B66 | Attributable and non-attributable expenses | Ch. 2 B65/B66 split |
| B80 | Bottom-up discount rates (illiquidity adjustment) | Ch. 4 curves |
| B119C–B119F | Adjusting and unwinding the Loss-Recovery Component | Ch. 4 |
| B126 | Insurance revenue under the PAA (expected pattern of release of risk) | Ch. 3, Ch. 7 seasonality |

## D.2 Swiss statutory accounting and supervision

* *Swiss Code of Obligations* (CO), Art. 957–963b, commercial accounting and financial reporting.
* *Insurance Supervision Act* (ISA / VAG), SR 961.01.
* *Insurance Supervision Ordinance* (ISO / AVO), SR 961.011, including the provisions on the statutory annual accounts of insurers.
* *FINMA Insurance Supervision Ordinance* (AVO-FINMA), SR 961.011.1, presentation rules for the statutory accounts of insurers.
* FINMA Circular 2017/2 *Corporate governance – insurers*.
* FINMA Circular 2017/3 *SST*, which replaced FINMA Circular 2008/44 *SST*. Both concern the Swiss Solvency Test, not statutory accounting; they are listed because the project brief cites 2008/44.

## D.3 Supervisory guidance on AI and operational risk

* FINMA Guidance 08/2024, *Governance and risk management when using artificial intelligence*, 18 December 2024.
* FINMA Circular 2023/1, *Operational risks and resilience – banks* (in force 1 January 2024). Addressed to banks; cited in Chapter 6 only as a benchmark.

## D.4 Companion projects

* `Prism-17`: IFRS 17 expense attribution (B65/B66) feeding the expense split used here.
* `Prism-PC-Bridge`: gross P&C Local GAAP ↔ IFRS 17 combined-ratio walk, whose gross spread is the first step of the net walk.
* `Prism-CSM`: long-duration life business under the General Measurement Model (out of scope here).

## D.5 Software

* Python 3.11+, NumPy, pandas, SciPy, Matplotlib, pytest.
* JupyterLite / Pyodide for running the notebook in the browser.
* GitBook Git Sync for publishing `docs/`; Pandoc for Word and PDF export:

```bash
pandoc docs/0*.md docs/appendix-*.md -o prism-ri-whitepaper.docx --toc
```

## D.6 Data

All data in this repository is synthetic and generated with a fixed seed. The yield curves are shaped like CHF curves but are not Swiss National Bank data, and the reinsurers are fictitious.
