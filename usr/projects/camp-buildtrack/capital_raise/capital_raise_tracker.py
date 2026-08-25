"""
Capital Raise Tracker for Camp BuildTrack.

Tracks both capital-raise structures (A: single $480K refi, B: split refi +
investor notes), manages investors, loans, and raise progress against targets.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from .models import (
    CapitalStructurePlan,
    CapitalStructureType,
    Investment,
    Investor,
    InvestorTier,
    Loan,
    LoanType,
    PropertyInfo,
    money,
    pct,
    ZERO,
    CENTS,
)
from .investor_tiers import (
    get_tier_rate,
    mark_first_founders_used,
    validate_tier_for_property,
    validate_rate_for_tier,
)


# --------------------------------------------------------------------------- #
# Pre-built Briscoe property info                                              #
# --------------------------------------------------------------------------- #


def build_briscoe_property() -> PropertyInfo:
    """Return the pre-configured PropertyInfo for 4821 Briscoe St."""
    return PropertyInfo(
        name="4821 Briscoe St",
        address="4821 Briscoe St",
        city="Houston",
        state="TX",
        zip_code="77033",
        total_budget=money(155_000),
        spent_to_date=money(45_000),
        remaining_budget=money(110_000),
        current_loan_amount=money(285_000),
        arv_base=money(702_800),
        arv_with_patio=money(755_400),
        deadline=date(2026, 12, 1),
    )


def build_structure_a_plan() -> CapitalStructurePlan:
    """Return the pre-configured Structure A plan (single $480K refi)."""
    return CapitalStructurePlan(
        structure_type=CapitalStructureType.A_SINGLE_REFI,
        label="Structure A: Single $480K Refinance",
        description=(
            "Single refinance of $480,000 that retires $285K short-term "
            "construction debt, provides $95K to finish rehab, and $100K "
            "equipment & launch capital. 30-year amortization."
        ),
        total_raise=money(480_000),
        debt_retired=money(285_000),
        rehab_funding=money(95_000),
        launch_capital=money(100_000),
        amortization_years=30,
        notes=(
            "LTV: 68.3% on $702.8K ARV (base), 63.5% on $755.4K ARV (with "
            "covered patio). Debt service: $42,300/yr at 8%, $46,300 at 9%, "
            "$50,500 at 10%."
        ),
    )


def build_structure_b_plan() -> CapitalStructurePlan:
    """Return the pre-configured Structure B plan (split refi + investor notes)."""
    return CapitalStructurePlan(
        structure_type=CapitalStructureType.B_SPLIT_REFI_INVESTOR,
        label="Structure B: Split Refi + Investor Notes",
        description=(
            "$285,000 DSCR refi-only loan (~40% LTV) retires construction "
            "debt. $195,000 investor note raise provides rehab + launch "
            "capital. More conservative, lower LTV."
        ),
        total_raise=money(480_000),
        debt_retired=money(285_000),
        rehab_funding=money(95_000),
        launch_capital=money(100_000),
        investor_note_amount=money(195_000),
        dscr_loan_amount=money(285_000),
        amortization_years=30,
        notes=(
            "DSCR loan ~40% LTV on base ARV. Investor notes at 10% standard "
            "rate (18% First Founders for Briscoe only)."
        ),
    )


# --------------------------------------------------------------------------- #
# Capital Raise Tracker                                                        #
# --------------------------------------------------------------------------- #


class CapitalRaiseTracker:
    """Tracks capital raise progress for both Structure A and B.

    Manages investors, investments, loans, and provides progress reporting
    against raise targets for the Briscoe property.
    """

    def __init__(
        self,
        property_info: Optional[PropertyInfo] = None,
        structure_a: Optional[CapitalStructurePlan] = None,
        structure_b: Optional[CapitalStructurePlan] = None,
        is_briscoe: bool = True,
    ) -> None:
        self.property = property_info or build_briscoe_property()
        self.structure_a = structure_a or build_structure_a_plan()
        self.structure_b = structure_b or build_structure_b_plan()
        self.is_briscoe = is_briscoe
        self.investors: dict[str, Investor] = {}
        self.investments: list[Investment] = []
        self.loans: list[Loan] = []
        self.active_structure: Optional[CapitalStructureType] = None

    # -- Investor management ------------------------------------------------

    def add_investor(
        self,
        investor_id: str,
        name: str,
        tier: InvestorTier,
        committed_amount: Decimal | float | str | int = ZERO,
        contact_email: str = "",
        contact_phone: str = "",
        notes: str = "",
    ) -> Investor:
        """Add a new investor to the raise.

        Validates tier and rate against business rules before adding.

        Raises:
            ValueError: If tier is not allowed for this property or
                the rate doesn't match the tier rules.
        """
        validate_tier_for_property(
            tier, self.property.name, is_briscoe=self.is_briscoe
        )
        rate = get_tier_rate(tier)
        validate_rate_for_tier(tier, (rate * Decimal("100")).quantize(CENTS))

        investor = Investor(
            investor_id=investor_id,
            name=name,
            tier=tier,
            committed_amount=money(committed_amount),
            contact_email=contact_email,
            contact_phone=contact_phone,
            notes=notes,
            joined_date=date.today(),
        )
        self.investors[investor_id] = investor
        return investor

    def update_investor_commitment(
        self,
        investor_id: str,
        committed_amount: Decimal | float | str | int,
    ) -> None:
        """Update an investor's committed amount."""
        if investor_id not in self.investors:
            raise KeyError(f"Investor {investor_id} not found")
        self.investors[investor_id].committed_amount = money(committed_amount)

    def remove_investor(self, investor_id: str) -> None:
        """Remove an investor and their investments."""
        self.investors.pop(investor_id, None)
        self.investments = [
            inv for inv in self.investments if inv.investor_id != investor_id
        ]

    # -- Investment management -----------------------------------------------

    def record_investment(
        self,
        investment_id: str,
        investor_id: str,
        amount: Decimal | float | str | int,
        tier: InvestorTier,
        term_months: int = 60,
        notes: str = "",
    ) -> Investment:
        """Record a funded investment from an investor."""
        if investor_id not in self.investors:
            raise KeyError(f"Investor {investor_id} not found")
        validate_tier_for_property(
            tier, self.property.name, is_briscoe=self.is_briscoe
        )
        rate = get_tier_rate(tier)
        investment = Investment(
            investment_id=investment_id,
            investor_id=investor_id,
            property_name=self.property.name,
            amount=money(amount),
            tier=tier,
            annual_rate=rate,
            term_months=term_months,
            funded_date=date.today(),
            notes=notes,
        )
        self.investments.append(investment)
        return investment

    # -- Loan management -----------------------------------------------------

    def add_loan(self, loan: Loan) -> None:
        """Add a loan to the tracker."""
        self.loans.append(loan)

    def get_loans_by_type(self, loan_type: LoanType) -> list[Loan]:
        """Return all loans of a given type."""
        return [l for l in self.loans if l.loan_type == loan_type]

    def get_loans_by_structure(
        self, structure: CapitalStructureType
    ) -> list[Loan]:
        """Return all loans belonging to a specific capital structure."""
        return [l for l in self.loans if l.structure == structure]

    # -- Raise progress -------------------------------------------------------

    @property
    def total_investor_committed(self) -> Decimal:
        """Total committed amount from all investors."""
        return money(
            sum(
                (inv.committed_amount for inv in self.investors.values()),
                ZERO,
            )
        )

    @property
    def total_investor_funded(self) -> Decimal:
        """Total funded amount from recorded investments."""
        return money(
            sum((inv.amount for inv in self.investments), ZERO)
        )

    @property
    def total_loan_principal(self) -> Decimal:
        """Total principal across all loans."""
        return money(sum((l.principal for l in self.loans), ZERO))

    @property
    def total_annual_debt_service(self) -> Decimal:
        """Total annual debt service across all loans."""
        return money(
            sum((l.annual_debt_service for l in self.loans), ZERO)
        )

    def raise_progress(
        self, structure: CapitalStructureType
    ) -> dict:
        """Return raise progress for a specific structure.

        Args:
            structure: Which structure to report on (A or B).

        Returns:
            Dict with target, committed, funded, remaining, pct_complete.
        """
        if structure == CapitalStructureType.A_SINGLE_REFI:
            plan = self.structure_a
            target = plan.total_raise
            # Structure A is a single loan, so count loan principal
            committed = self.total_loan_principal
            funded = committed
        else:
            plan = self.structure_b
            target = plan.total_raise
            # Structure B combines DSCR loan + investor notes
            dscr_loans = self.get_loans_by_type(LoanType.DSCR)
            dscr_total = money(
                sum((l.principal for l in dscr_loans), ZERO)
            )
            investor_total = self.total_investor_funded
            committed = dscr_total + investor_total
            funded = committed

        remaining = (target - committed).quantize(CENTS)
        pct_complete = (
            (committed / target * Decimal("100"))
            if target > ZERO
            else ZERO
        ).quantize(Decimal("0.01"))

        return {
            "structure": plan.label,
            "target": target,
            "committed": committed,
            "funded": funded,
            "remaining": remaining,
            "pct_complete": pct_complete,
        }

    def select_structure(
        self, structure: CapitalStructureType
    ) -> None:
        """Set the active capital structure (A or B)."""
        self.active_structure = structure

    # -- Summary --------------------------------------------------------------

    def summary(self) -> dict:
        """Return a complete summary of the capital raise status."""
        return {
            "property": {
                "name": self.property.name,
                "address": self.property.full_address,
                "total_budget": self.property.total_budget,
                "spent_to_date": self.property.spent_to_date,
                "remaining_budget": self.property.remaining_budget,
                "current_loan": self.property.current_loan_amount,
                "arv_base": self.property.arv_base,
                "arv_with_patio": self.property.arv_with_patio,
                "deadline": self.property.deadline.isoformat(),
            },
            "structure_a": self.raise_progress(
                CapitalStructureType.A_SINGLE_REFI
            ),
            "structure_b": self.raise_progress(
                CapitalStructureType.B_SPLIT_REFI_INVESTOR
            ),
            "investors": {
                "count": len(self.investors),
                "total_committed": self.total_investor_committed,
                "total_funded": self.total_investor_funded,
            },
            "loans": {
                "count": len(self.loans),
                "total_principal": self.total_loan_principal,
                "total_annual_debt_service": self.total_annual_debt_service,
            },
            "active_structure": (
                self.active_structure.value
                if self.active_structure
                else None
            ),
        }

    def investor_summary(self) -> list[dict]:
        """Return a list of investor summaries for display."""
        result = []
        for inv in self.investors.values():
            funded = money(
                sum(
                    (
                        i.amount
                        for i in self.investments
                        if i.investor_id == inv.investor_id
                    ),
                    ZERO,
                )
            )
            result.append({
                "investor_id": inv.investor_id,
                "name": inv.name,
                "tier": inv.tier.value,
                "annual_rate": inv.annual_rate,
                "committed": inv.committed_amount,
                "funded": funded,
                "annual_debt_service": inv.annual_debt_service,
                "monthly_debt_service": inv.monthly_debt_service,
            })
        return result

    def loan_summary(self) -> list[dict]:
        """Return a list of loan summaries for display."""
        result = []
        for loan in self.loans:
            result.append({
                "loan_id": loan.loan_id,
                "loan_type": loan.loan_type.value,
                "lender_name": loan.lender_name,
                "principal": loan.principal,
                "annual_rate": loan.annual_rate,
                "term_years": loan.term_years,
                "amortization_years": loan.amortization_years,
                "monthly_payment": loan.monthly_payment,
                "annual_debt_service": loan.annual_debt_service,
                "structure": loan.structure.value,
                "status": loan.status,
            })
        return result
