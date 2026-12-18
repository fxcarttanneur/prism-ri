"""Portfolio, treaty and valuation assumptions for the Q1-Q4 2026 Swiss P&C case study.

Every number that drives the synthetic close lives here, so the data generator, the engines and
the documentation read one source. Monetary amounts are CHF.

Time grid
---------
Quarter index ``t`` counts reporting quarters: ``t = 0`` is the opening balance date 31.12.2025,
``t = 1..4`` are 2026Q1..2026Q4 (the close being reported) and ``t = 5..T_HORIZON`` is the run-off.
Annual policies are written evenly at the start of each quarter and earned pro rata over four
quarters. Underwriting cohorts ``u = -2, -1, 0`` (2025Q2..2025Q4) are the legacy book whose
unearned premium is open at transition; cohorts ``u = 1..4`` are the 2026 underwriting year.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SEED = 42
FIRST_YEAR = 2026
N_REPORT = 4  # 2026Q1..2026Q4
T_HORIZON = 24  # run-off horizon in quarters (to 2031Q4); all cash flows settle by t = 22
LEGACY_COHORTS: tuple[int, ...] = (-2, -1, 0)
COHORTS_2026: tuple[int, ...] = (1, 2, 3, 4)
ALL_COHORTS: tuple[int, ...] = LEGACY_COHORTS + COHORTS_2026
TOL_CHF = 1e-6  # penny-exact tolerance for every control gate (CLAUDE.md section 2)
TOL_RATIO = 1e-9  # tolerance on ratio identities (dimensionless)

# Seasonal pattern of expected property claims by calendar quarter (storm season Q2-Q3).
# Any four consecutive quarters sum to 1, so a cohort earned on this pattern is fully earned.
SEASON: dict[int, float] = {1: 0.20, 2: 0.32, 3: 0.28, 4: 0.20}

# Illiquidity adjustment added to the SNB-based CHF risk-free spot curve (bottom-up, IFRS 17.36).
ILLIQUIDITY_ADJ = 0.0040


def period_label(t: int) -> str:
    """Label of quarter index ``t`` (``0`` -> ``2025Q4``, ``1`` -> ``2026Q1``)."""
    return f"{FIRST_YEAR + (t - 1) // 4}Q{(t - 1) % 4 + 1}"


def season_of(t: int) -> int:
    """Calendar quarter (1..4) of quarter index ``t``."""
    return (t - 1) % 4 + 1


def treaty_year_of(t: int) -> int:
    """Calendar (treaty) year of quarter index ``t``."""
    return FIRST_YEAR + (t - 1) // 4


@dataclass(frozen=True)
class LobAssumptions:
    """Gross assumptions for one line of business (mirrors Prism-PC-Bridge's gross portfolio)."""

    code: str
    name: str
    gwp_annual: float
    elr_attritional: float  # expected attritional loss ratio on earned premium
    att_sigma: float  # lognormal volatility of quarterly attritional losses
    acq_ratio: float  # B65 attributable acquisition costs, % of written premium
    maint_ratio: float  # B65 attributable maintenance costs, % of earned premium
    overhead_ratio: float  # B66 non-attributable overheads, % of earned premium
    ra_pct: float  # risk adjustment, % of discounted LIC (IFRS 17.37) and of AIC (IFRS 17.64)
    pattern_attritional: tuple[float, ...]
    pattern_large: tuple[float, ...] = ()
    ifrs_seasonal: bool = False  # IFRS 17 revenue follows the expected claims pattern (B126(b))
    maint_shock_ratio: float | None = None  # attributable maintenance ratio after the shock
    maint_shock_from_t: int | None = None
    onerous_test: bool = False  # run the PAA onerous test (IFRS 17.57-58) on the 2026 group
    pricing_elr: float | None = None  # expected loss ratio used in the onerous test

    @property
    def quarterly_written(self) -> float:
        return self.gwp_annual / 4.0

    def maint_ratio_at(self, t: int) -> float:
        if (self.maint_shock_ratio is not None and self.maint_shock_from_t is not None
                and t >= self.maint_shock_from_t):
            return self.maint_shock_ratio
        return self.maint_ratio


MOTOR = LobAssumptions(
    code="MOTOR",
    name="Motor Liability",
    gwp_annual=220_000_000.0,
    elr_attritional=0.585,
    att_sigma=0.035,
    acq_ratio=0.12,
    maint_ratio=0.08,
    overhead_ratio=0.05,
    ra_pct=0.04,
    pattern_attritional=(0.30, 0.20, 0.12, 0.08, 0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.03, 0.02),
    pattern_large=(0.05, 0.08, 0.08, 0.08, 0.08, 0.08, 0.07, 0.07, 0.07, 0.07, 0.06, 0.06,
                   0.05, 0.05, 0.03, 0.02),
)

PROPERTY = LobAssumptions(
    code="PROPERTY",
    name="Property",
    gwp_annual=180_000_000.0,
    elr_attritional=0.50,
    att_sigma=0.045,
    acq_ratio=0.18,
    maint_ratio=0.09,
    overhead_ratio=0.05,
    ra_pct=0.03,
    pattern_attritional=(0.40, 0.30, 0.12, 0.07, 0.05, 0.03, 0.02, 0.01),
    pattern_large=(0.25, 0.35, 0.20, 0.10, 0.05, 0.03, 0.02),  # catastrophe event pattern
    ifrs_seasonal=True,
)

COMLIAB = LobAssumptions(
    code="COMLIAB",
    name="Commercial Liability",
    gwp_annual=100_000_000.0,
    elr_attritional=0.74,
    att_sigma=0.03,
    acq_ratio=0.14,
    maint_ratio=0.10,
    overhead_ratio=0.05,
    ra_pct=0.07,
    pattern_attritional=(0.04, 0.06, 0.07, 0.08, 0.08, 0.08, 0.08, 0.07, 0.07, 0.07, 0.06, 0.06,
                         0.05, 0.05, 0.04, 0.04),
    maint_shock_ratio=0.25,  # Q3 2026 cost-centre expense shock (Prism-17 re-allocation)
    maint_shock_from_t=3,
    onerous_test=True,
    pricing_elr=0.74,
)

LOBS: tuple[LobAssumptions, ...] = (MOTOR, PROPERTY, COMLIAB)
LOB_BY_CODE: dict[str, LobAssumptions] = {lob.code: lob for lob in LOBS}


@dataclass(frozen=True)
class LargeLossAssumptions:
    """Motor large bodily-injury claims (Poisson frequency, capped Pareto severity)."""

    lam_per_quarter: float = 3.0  # expected count per quarter at full exposure
    xm: float = 1_000_000.0
    alpha: float = 1.9
    cap: float = 12_000_000.0


MOTOR_LARGE = LargeLossAssumptions()

# Q2 2026 hail/storm event on the Property book (gross, before any reinsurance).
CAT_EVENT_T = 2
CAT_EVENT_GROSS = 26_000_000.0


@dataclass(frozen=True)
class ReinsurerCredit:
    """Counterparty assumptions for the non-performance adjustment (IFRS 17.63)."""

    name: str
    rating: str
    pd_annual: float
    lgd: float


@dataclass(frozen=True)
class TreatyTerms:
    """Contract terms of one reinsurance treaty held."""

    treaty_id: str
    lob: str
    kind: str  # QS, SURPLUS, XOL (per occurrence) or CAT_XOL (per event)
    basis: str  # risk_attaching or losses_occurring
    reinsurer: ReinsurerCredit
    cession: float = 0.0  # QS share (SURPLUS: effective share is derived from the risk profile)
    commission_fixed: float = 0.0  # flat or minimum commission (not contingent on claims)
    sliding_max: float | None = None  # sliding-scale maximum commission
    sliding_provisional: float | None = None
    sliding_pivot_lr: float | None = None  # loss ratio at which the provisional rate applies
    sliding_slope: float | None = None  # commission points per loss-ratio point
    retention_line: float | None = None  # SURPLUS: retained line
    lines: int | None = None  # SURPLUS: capacity in lines
    priority: float | None = None  # XOL / CAT_XOL
    limit: float | None = None
    rate_on_subject: float | None = None  # XoL premium as % of subject earned premium
    reinstatements: int = 0
    reinstatement_rate: float = 0.0  # % of the annual premium per full reinstatement
    applies_after: str | None = None  # treaty whose cession is deducted first


REINSURER_A = ReinsurerCredit("Reinsurer A", "AA-", 0.0003, 0.55)
REINSURER_B = ReinsurerCredit("Reinsurer B", "A+", 0.0005, 0.55)
REINSURER_C = ReinsurerCredit("Cat panel C", "A", 0.0008, 0.55)
REINSURER_D = ReinsurerCredit("Reinsurer D", "A-", 0.0015, 0.60)

TREATIES: tuple[TreatyTerms, ...] = (
    TreatyTerms(
        treaty_id="MOT_QS30", lob="MOTOR", kind="QS", basis="risk_attaching",
        reinsurer=REINSURER_A, cession=0.30, commission_fixed=0.20,
        sliding_max=0.30, sliding_provisional=0.25, sliding_pivot_lr=0.65, sliding_slope=0.50,
    ),
    TreatyTerms(
        treaty_id="MOT_XL2X1", lob="MOTOR", kind="XOL", basis="losses_occurring",
        reinsurer=REINSURER_B, priority=1_000_000.0, limit=2_000_000.0,
        rate_on_subject=0.025, reinstatements=2, reinstatement_rate=0.50, applies_after="MOT_QS30",
    ),
    TreatyTerms(
        treaty_id="PRP_SURPLUS", lob="PROPERTY", kind="SURPLUS", basis="risk_attaching",
        reinsurer=REINSURER_A, commission_fixed=0.22, retention_line=2_000_000.0, lines=9,
    ),
    TreatyTerms(
        treaty_id="PRP_CAT15X5", lob="PROPERTY", kind="CAT_XOL", basis="losses_occurring",
        reinsurer=REINSURER_C, priority=5_000_000.0, limit=15_000_000.0,
        rate_on_subject=0.010, reinstatements=1, reinstatement_rate=1.00,
        applies_after="PRP_SURPLUS",
    ),
    TreatyTerms(
        treaty_id="CLB_QS40", lob="COMLIAB", kind="QS", basis="risk_attaching",
        reinsurer=REINSURER_D, cession=0.40, commission_fixed=0.28,
    ),
)
TREATY_BY_ID: dict[str, TreatyTerms] = {t.treaty_id: t for t in TREATIES}

# Property risk profile (sum-insured bands) for the surplus treaty; premium shares are drawn
# deterministically around these anchors by the data generator.
PROPERTY_SI_BANDS: tuple[float, ...] = (
    500_000.0, 1_000_000.0, 2_000_000.0, 4_000_000.0, 8_000_000.0, 15_000_000.0, 25_000_000.0,
)
PROPERTY_SHARE_ANCHORS: tuple[float, ...] = (0.18, 0.17, 0.17, 0.16, 0.14, 0.10, 0.08)


@dataclass(frozen=True)
class CurveAssumptions:
    """Nelson-Siegel parameters of the CHF risk-free spot curve and quarterly shifts."""

    beta0: float = 0.0105
    beta1: float = -0.0070
    beta2: float = 0.0020
    lam: float = 1.5
    tenors_max_years: float = 10.0
    # Parallel shift by valuation index t (0 = 31.12.2025); Q4 2026 is the yield-curve drop.
    shifts: dict[int, float] = field(
        default_factory=lambda: {0: 0.0, 1: 0.0005, 2: 0.0010, 3: 0.0, 4: -0.0080}
    )
    noise_bp: float = 3.0


CURVE = CurveAssumptions()

# B65/B66 cost-centre mapping used for the Prism-17 expense interface (CTL-02).
COST_CENTRES: dict[str, tuple[str, float]] = {
    # cost centre: (IFRS 17 bucket, share of that bucket's expense)
    "CC100-Distribution": ("B65_ACQ", 0.70),
    "CC110-Underwriting": ("B65_ACQ", 0.30),
    "CC200-PolicyAdmin": ("B65_MAINT", 0.60),
    "CC210-IT-Operations": ("B65_MAINT", 0.40),
    "CC900-Corporate": ("B66", 1.00),
}
