"""
Models for the Camp BuildTrack Capital Raise module.

Core data structures for investors, loans, draws, and financial scenarios.
All monetary values use Decimal for precise financial calculation.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Optional


# --------------------------------------------------------------------------- #
# Precision helpers                                                           #
# --------------------------------------------------------------------------- #

ZERO = Decimal("0")
CENTS = Decimal("0.01")


def money(value: int | float | str | Decimal) -> Decimal:
    """Convert a raw number into a 2-decimal-place Decimal.

    Args:
        value: An int (cents), float, str, or Decimal to quantise.

    Returns:
        Decimal quantised to 2 decimal places (ROUND_HALF_UP).
    """
    if isinstance(value, int):
        # interpret bare ints as dollars, not cents — keep simple
        return Decimal(value).quantize(CENTS, rounding=ROUND_HALF_UP)
    return Decimal(str(value)).quantize(CENTS, rounding=ROUND_HALF_UP)


def pct(value: int | float | str | Decimal) -> Decimal:
    """Convert a percentage like 8 (meaning 8%) into Decimal('0.08')."""
    return (Decimal(str(value)) / Decimal("100")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


# --------------------------------------------------------------------------- #
# Enums                                                                        #
# --------------------------------------------------------------------------- #


class CapitalStructureType(Enum):
    """Identifies which capital-raise structure is in play."""

    A_SINGLE_REFI = "A"          # Single $480K refinance
    B_SPLIT_REFI_INVESTOR = "B"   # $285K DSCR refi + $195K investor notes


class InvestorTier(Enum):
    """Investor return tiers — critical business rule.

    FIRST_FOUNDERS is Briscoe-only and one-time.  After Briscoe this tier
    never appears again.  All future camps use PRIVATE_INVESTORS at 10%.
    """

    FIRST_FOUNDERS = "first_founders"    # 18% — Briscoe only, one-time
    PRIVATE_INVESTORS = "private"        # 10% — all future camps
    DSCR_LENDER = "dscr_lender"          # 8-10% — institutional DSCR


class LoanType(Enum):
    """Loan classification."""

    CONSTRUCTION = "construction"          # Short-term construction debt
    REFINANCE = "refinance"               # Long-term refi (Structure A)
    DSCR = "dscr"                        # DSCR loan (Structure B)
    INVESTOR_NOTE = "investor_note"       # Private investor note


class DrawStatus(Enum):
    """Status of a construction draw request."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    FUNDED = "funded"
    REJECTED = "rejected"


class LenderStatus(Enum):
    """Pipeline status for a lender outreach."""

    NOT_CONTACTED = "not_contacted"
    CONTACTED = "contacted"
    TERM_SHEET_RECEIVED = "term_sheet_received"
    UNDERWRITING = "underwriting"
    COMMITTED = "committed"
    CLOSED = "closed"
    DECLINED = "declined"


class ScenarioType(Enum):
    """DSCR / NOI projection scenario."""

    DOWNSIDE = "downside"   # Case A — HUD transitional housing comps
    UPSIDE = "upside"        # Case B — Operator pro forma


# --------------------------------------------------------------------------- #
# Core dataclasses                                                             #
# --------------------------------------------------------------------------- #


@dataclass
class Investor:
    """Represents a single investor in the capital raise."""

    investor_id: str
    name: str
    tier: InvestorTier
    committed_amount: Decimal = ZERO
    contact_email: str = ""
    contact_phone: str = ""
    notes: str = ""
    joined_date: Optional[date] = None

    @property
    def annual_rate(self) -> Decimal:
        """Return the annual interest rate for this investor's tier."""
        # Delegate to investor_tiers module at runtime to avoid circular import
        from .investor_tiers import get_tier_rate
        return get_tier_rate(self.tier)

    @property
    def annual_debt_service(self) -> Decimal:
        """Interest-only annual debt service for this investor."""
        return (self.committed_amount * self.annual_rate).quantize(CENTS)

    @property
    def monthly_debt_service(self) -> Decimal:
        """Interest-only monthly debt service for this investor."""
        return (self.annual_debt_service / Decimal("12")).quantize(CENTS)


@dataclass
class Investment:
    """A discrete investment commitment from an investor into a specific property."""

    investment_id: str
    investor_id: str
    property_name: str
    amount: Decimal
    tier: InvestorTier
    annual_rate: Decimal
    term_months: int = 60           # default 5-year term
    funded_date: Optional[date] = None
    notes: str = ""

    @property
    def annual_interest(self) -> Decimal:
        return (self.amount * self.annual_rate).quantize(CENTS)

    @property
    def monthly_interest(self) -> Decimal:
        return (self.annual_interest / Decimal("12")).quantize(CENTS)


@dataclass
class Loan:
    """Represents a loan (construction, refinance, DSCR, or investor note)."""

    loan_id: str
    loan_type: LoanType
    lender_name: str
    principal: Decimal
    annual_rate: Decimal
    term_years: int = 30
    amortization_years: int = 30
    structure: CapitalStructureType = CapitalStructureType.A_SINGLE_REFI
    origination_date: Optional[date] = None
    status: str = "active"
    notes: str = ""

    @property
    def monthly_rate(self) -> Decimal:
        """Monthly periodic rate (annual_rate / 12)."""
        return (self.annual_rate / Decimal("12")).quantize(
            Decimal("0.00000001"), rounding=ROUND_HALF_UP
        )

    @property
    def monthly_payment(self) -> Decimal:
        """Fully-amortising monthly payment (standard formula)."""
        r = self.monthly_rate
        n = Decimal(self.amortization_years * 12)
        if r == ZERO:
            return (self.principal / n).quantize(CENTS)
        # M = P * r(1+r)^n / ((1+r)^n - 1)
        factor = (Decimal("1") + r) ** n
        numerator = self.principal * r * factor
        denominator = factor - Decimal("1")
        return (numerator / denominator).quantize(CENTS, rounding=ROUND_HALF_UP)

    @property
    def annual_debt_service(self) -> Decimal:
        """Annual debt service (12 × monthly payment)."""
        return (self.monthly_payment * Decimal("12")).quantize(CENTS)

    @property
    def total_interest_paid(self) -> Decimal:
        """Total interest over the full amortisation term."""
        total = self.monthly_payment * Decimal(self.amortization_years * 12)
        return (total - self.principal).quantize(CENTS)


@dataclass
class DrawItem:
    """A single line item within a construction draw request."""

    item_id: str
    description: str
    category: str                    # e.g. "foundation", "framing", "permits"
    budgeted_amount: Decimal
    spent_to_date: Decimal = ZERO
    requested_amount: Decimal = ZERO
    vendor: str = ""
    invoice_number: str = ""
    percentage_complete: Decimal = ZERO  # 0.00 to 1.00

    @property
    def remaining_budget(self) -> Decimal:
        return (self.budgeted_amount - self.spent_to_date).quantize(CENTS)

    @property
    def over_budget(self) -> bool:
        return self.spent_to_date + self.requested_amount > self.budgeted_amount


@dataclass
class DrawSchedule:
    """A complete construction draw request document."""

    draw_id: str
    property_name: str
    property_address: str
    draw_number: int
    request_date: date
    items: list[DrawItem] = field(default_factory=list)
    status: DrawStatus = DrawStatus.DRAFT
    total_budget: Decimal = ZERO
    total_spent_prior: Decimal = ZERO
    total_requested: Decimal = ZERO
    reviewer: str = ""
    notes: str = ""

    def add_item(self, item: DrawItem) -> None:
        self.items.append(item)
        self.recalculate()

    def remove_item(self, item_id: str) -> None:
        self.items = [i for i in self.items if i.item_id != item_id]
        self.recalculate()

    def recalculate(self) -> None:
        """Recompute totals from the item list."""
        self.total_budget = money(sum((i.budgeted_amount for i in self.items), ZERO))
        self.total_spent_prior = money(sum((i.spent_to_date for i in self.items), ZERO))
        self.total_requested = money(sum((i.requested_amount for i in self.items), ZERO))

    @property
    def total_committed(self) -> Decimal:
        """Total spent to date + current request."""
        return (self.total_spent_prior + self.total_requested).quantize(CENTS)

    @property
    def pct_of_budget_used(self) -> Decimal:
        """Percentage of total budget consumed after this draw."""
        if self.total_budget == ZERO:
            return ZERO
        return (self.total_committed / self.total_budget * Decimal("100")).quantize(
            Decimal("0.01")
        )


@dataclass
class FinancialScenario:
    """A DSCR / NOI projection scenario for the property."""

    scenario_name: str
    scenario_type: ScenarioType
    gross_revenue_low: Decimal
    gross_revenue_high: Decimal
    noi_low: Decimal
    noi_high: Decimal
    dscr_low: Decimal
    dscr_high: Decimal
    basis: str                     # e.g. "$23-$40/day/unit, 24 units in 12 rooms"
    units: int = 24                # number of income-producing units
    rooms: int = 12                # number of rooms
    description: str = ""

    @property
    def gross_revenue_range(self) -> str:
        return f"${self.gross_revenue_low:,.0f} – ${self.gross_revenue_high:,.0f}"

    @property
    def noi_range(self) -> str:
        return f"${self.noi_low:,.0f} – ${self.noi_high:,.0f}"

    @property
    def dscr_range(self) -> str:
        return f"{self.dscr_low:.1f}x – {self.dscr_high:.1f}x"


@dataclass
class PropertyInfo:
    """Static information about the property under development."""

    name: str
    address: str
    city: str = "Houston"
    state: str = "TX"
    zip_code: str = "77033"
    total_budget: Decimal = ZERO
    spent_to_date: Decimal = ZERO
    remaining_budget: Decimal = ZERO
    current_loan_amount: Decimal = ZERO
    arv_base: Decimal = ZERO
    arv_with_patio: Decimal = ZERO
    deadline: date = field(default_factory=lambda: date(2026, 12, 1))

    @property
    def full_address(self) -> str:
        return f"{self.address}, {self.city}, {self.state} {self.zip_code}"

    @property
    def pct_budget_spent(self) -> Decimal:
        if self.total_budget == ZERO:
            return ZERO
        return (self.spent_to_date / self.total_budget * Decimal("100")).quantize(
            Decimal("0.01")
        )

    @property
    def pct_budget_remaining(self) -> Decimal:
        return (Decimal("100") - self.pct_budget_spent).quantize(Decimal("0.01"))

    @property
    def arv_range(self) -> str:
        return f"${self.arv_base:,.0f} – ${self.arv_with_patio:,.0f}"


@dataclass
class CapitalStructurePlan:
    """Describes a capital raise structure (A or B)."""

    structure_type: CapitalStructureType
    label: str
    description: str
    total_raise: Decimal
    debt_retired: Decimal
    rehab_funding: Decimal
    launch_capital: Decimal
    investor_note_amount: Decimal = ZERO
    dscr_loan_amount: Decimal = ZERO
    amortization_years: int = 30
    notes: str = ""

    @property
    def uses_of_funds(self) -> Decimal:
        """Total uses (debt retired + rehab + launch + investor notes already in raise)."""
        return (self.debt_retired + self.rehab_funding + self.launch_capital).quantize(
            CENTS
        )

    @property
    def is_balanced(self) -> bool:
        """Check if total raise equals uses of funds."""
        return self.total_raise == self.uses_of_funds
