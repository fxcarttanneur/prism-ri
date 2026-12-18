# 6. AI Governance & Control Gates

## 6.1 Principle: deterministic core, probabilistic edge

Every figure in the close comes from deterministic code and passes eight control gates before anything else can read it. A language model may sit at the edge of this process, to draft commentary and to suggest which movements deserve a closer look. It may never produce, change or approve a figure.

In practice this means three hard boundaries:

1. **Read-only inputs.** The agent reads only the structured audit pack (`outputs/audit_pack.json`). It has no access to the ledger, the treaty engine or the control code.
2. **No numbers of its own.** The agent writes text with placeholders such as `{TOTAL.FY2026.cr_net_ifrs17:pct}`. The placeholders are filled from the audit pack by deterministic code. A gate rejects any draft that contains a typed figure.
3. **Pull requests only.** The agent proposes; a person approves. Its output arrives as a pull request diff to `governance/`, never as a direct commit to `main`, and never as a change to `data/`, `src/` or `outputs/`.

## 6.2 The control gates

The gates are listed below with their result on the case study. The formal assertions are in Appendix B.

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

*Table 6.1: Control gate results for the FY2026 close (tolerance CHF 1e-6).*

The gates are grouped by the stage of the close they protect:

* **CTL-01 Treaty cession** checks that gross claims equal the triangles, that gross less ceded equals net, that ceded amounts stay between zero and gross, that proportional cessions equal share times gross, and that XoL events reconcile.
* **CTL-02 Expense and commission** ties the B65/B66 split received from `Prism-17` to the GL postings and checks the commission corridor and split.
* **CTL-03 Reinstatement** recomputes every reinstatement premium from the treaty terms and checks the aggregate cap.
* **CTL-04 AIC discounting** recomputes every present value directly from the curve file and checks the roll-forward and the split of finance income.
* **CTL-05 Default risk** bounds the non-performance allowance and checks that it runs off to zero.
* **CTL-06 Loss-Recovery** checks the trigger and proportion of the Loss-Recovery Component.
* **CTL-07 Net bridge walk** checks that the seven steps add up to the net spread for every line and period, and that lines add up to the total.
* **CTL-08 Run-off invariance** checks that cumulative net profit is identical in both ledgers over the full run-off and that all stocks are closed at the horizon.

Each gate counts its checks and records the largest absolute difference found. Both go into the audit pack, together with the SHA-256 hash of every input file, so a reviewer can confirm which data produced which result.

## 6.3 The governance agent

`prism_ri.governance_agent` drafts the CFO's gross-to-net commentary and proposes threshold flags. It has two engines:

* an **offline template engine**, which needs no network access and produces a deterministic draft. CI uses it to verify that the committed draft is consistent with the current close; and
* an **API engine**, which asks a Claude model to write the commentary from the audit pack. The prompt contains only the audit pack and the placeholder grammar.

Whichever engine wrote it, every draft passes the same gate (`check_draft`):

1. All placeholders must name a line, a period and a key that exist in the audit pack.
2. No digits may appear outside placeholders, except IFRS 17 paragraph references, control identifiers, quarter labels, years and treaty descriptions such as "40% quota share".
3. The filled draft is written to `governance/cfo_commentary_FY2026.md`, with the unfilled template and the audit pack hash in the companion JSON file.

`python -m prism_ri.governance_agent --verify` refills the committed template from a fresh close and fails if the text changes. A stale commentary cannot survive a change to the data.

## 6.4 Threshold flags

The agent also proposes flags for movements above thresholds, for example a net spread above a set number of points in a quarter, a Loss-Recovery Component worth more than a set number of points, or a non-performance allowance above a set share of the treaty's AIC. Flags are written to `governance/threshold_flags_FY2026.json` and arrive in the same pull request. They are a prompt for review, not a control: the control gates have already passed when a flag is raised.

## 6.5 Regulatory alignment

Swiss supervisory guidance on the use of AI by supervised institutions is set out in FINMA Guidance 08/2024 *Governance and risk management when using artificial intelligence* (December 2024). It expects a clear allocation of responsibility, an inventory and risk classification of AI applications, data quality, testing and monitoring, explainability, and independent review. The design above maps onto these expectations:

| FINMA Guidance 08/2024 expectation | Prism-RI design |
| :--- | :--- |
| Governance and accountability | the agent can only propose; approval is a person's pull request review |
| Inventory and risk classification | one application, narrow scope: commentary and flags on close output |
| Data quality | the agent reads only the audit pack, after all control gates have passed |
| Tests and ongoing monitoring | `check_draft` on every draft; `--verify` in CI on every push |
| Explainability and documentation | each sentence links to named audit pack fields through its placeholders |
| Independent review | figures come from deterministic code; the draft is reviewed in a pull request |

FINMA Circular 2023/1 *Operational risks and resilience – banks* is addressed to banks. Its principles on change management and critical functions are a useful benchmark for an insurer's close process, but they do not apply to insurers directly. Insurance-specific requirements on governance and internal control come from the Insurance Supervision Act and Ordinance and from FINMA Circular 2017/2 *Corporate governance – insurers*.

## 6.6 What a reviewer signs

A close is ready for sign-off when:

1. all eight gates have passed (the audit pack records this);
2. `docs_tables --check` and `governance_agent --verify` pass, so documentation and commentary match the close; and
3. a person has reviewed and merged the governance pull request.

The generated commentary and flags are a starting point for that review. The conclusions remain the reviewer's.
