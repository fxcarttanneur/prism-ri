"""Custom exceptions raised by the control gates (CLAUDE.md section 2: no silent failures)."""

from __future__ import annotations


class PrismRIControlError(AssertionError):
    """Base class for every control-gate failure. Carries the control id."""

    control_id: str = "CTL-??"

    def __init__(self, message: str) -> None:
        super().__init__(f"[{self.control_id}] {message}")


class TreatyConservationError(PrismRIControlError):
    """CTL-01: Gross - Ceded != Net on the nominal Local GAAP basis."""

    control_id = "CTL-01"


class CommissionTieOutError(PrismRIControlError):
    """CTL-02: ceding commissions or the B65/B66 expense split do not tie out."""

    control_id = "CTL-02"


class ReinstatementError(PrismRIControlError):
    """CTL-03: reinstatement premiums do not match the XoL recovery layers."""

    control_id = "CTL-03"


class ValuationTieOutError(PrismRIControlError):
    """CTL-04: discounted AIC / LIC and finance income do not reconcile to nominal reserves."""

    control_id = "CTL-04"


class NonPerformanceRiskError(PrismRIControlError):
    """CTL-05: the counterparty default adjustment (IFRS 17.63) is negative or unbounded."""

    control_id = "CTL-05"


class LossRecoveryMismatchError(PrismRIControlError):
    """CTL-06: Loss-Recovery Component differs from LC x cession % (IFRS 17.66A-66B)."""

    control_id = "CTL-06"


class BridgeTieOutError(PrismRIControlError):
    """CTL-07: CR_Net_LGAAP + sum(bridge steps) != CR_Net_IFRS17."""

    control_id = "CTL-07"


class RunOffInvarianceError(PrismRIControlError):
    """CTL-08: cumulative undiscounted net profit over run-off differs between ledgers."""

    control_id = "CTL-08"
