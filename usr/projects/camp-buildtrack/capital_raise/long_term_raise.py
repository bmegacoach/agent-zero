"""
Long-Term Capital Raise for Camp BuildTrack.

Manages multi-property capital raises across future Tech Camps.

CRITICAL RULE: After Briscoe, the 18% First Founders tier is NEVER offered
again. All future camps use the 10% Private Investors standard rate.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Optional

from .models import (
    Investment,
    Investor,
    InvestorTier,
    PropertyInfo,
    money,
    pct,
    ZERO,
    CENTS,
)
from .investor_tiers import (
    PRIVATE_INVESTORS_RATE,
    PRIVATE_INVESTORS_RATE_PCT,
    get_tier_rate,
    is_first_founders_available,
    mark_first_founders_used,
    validate_tier_for_property,
    validate_rate_for_tier,
)


# --------------------------------------------------------------------------- #
# Future camp property record                                                  #
# --------------------------------------------------------------------------- #

@dataclass
class FutureCamp:
    """Represents a future Tech Camp property for capital raise purposes."""

    camp_id: str
    name: str
    address: str
    city: str = "Houston"
    state: str = "TX"
    zip_code: str = ""
    target_raise: Decimal = ZERO
    arv_estimate: Decimal = ZERO
    construction_budget: Decimal = ZERO
    deadline: Optional[date] = None
    status: str = "planned"  # planned, active, funded, complete
    notes: str = ""

    @property
    def full_address(self) -> str:
        return f"{self.address}, {self.city}, {self.state} {self.zip_code}".strip()

    @property
    def standard_rate(self) -> Decimal:
        """All future camps use the 10% standard rate."""
        return PRIVATE_INVESTORS_RATE

    @property
    def standard_rate_pct(self) -> Decimal:
        return PRIVATE_INVESTORS_RATE_PCT


# --------------------------------------------------------------------------- #
# Long-Term Raise Manager                                                       #
# --------------------------------------------------------------------------- #

class LongTermRaise:
    """Manages capital raises across multiple future Tech Camp properties.

    Enforces the critical business rule: 18% First Founders is Briscoe-only
    and one-time. All future camps use 10% Private Investors rate.

    Usage:
        ltr = LongTermRaise()
        ltr.add_future_camp("camp_02", "Tech Camp 2", "123 Main St")
        ltr.add_camp_investment("camp_02", "inv_01", "Alice", 50_000)
    """

    def __init__(self, briscoe_property_name: str = "4821 Briscoe St") -> None:
        self.briscoe_name = briscoe_property_name
        self.future_camps: dict[str, FutureCamp] = {}
        self.camp_investors: dict[str, list[Investor]] = {}
        self.camp_investments: dict[str, list[Investment]] = {}

    # -- Camp management -----------------------------------------------------

    def add_future_camp(
        self,
        camp_id: str,
        name: str,
        address: str,
        city: str = "Houston",
        state: str = "TX",
        zip_code: str = "",
        target_raise: Decimal | float | str | int = ZERO,
        arv_estimate: Decimal | float | str | int = ZERO,
        construction_budget: Decimal | float | str | int = ZERO,
        deadline: Optional[date] = None,
        notes: str = "",
    ) -> FutureCamp:
        """Add a future Tech Camp property to the raise pipeline.

        All future camps automatically use the 10% standard rate.
        The 18% First Founders tier is never available for future camps.
        """
        camp = FutureCamp(
            camp_id=camp_id,
            name=name,
            address=address,
            city=city,
            state=state,
            zip_code=zip_code,
            target_raise=money(target_raise),
            arv_estimate=money(arv_estimate),
            construction_budget=money(construction_budget),
            deadline=deadline,
            notes=notes,
        )
        self.future_camps[camp_id] = camp
        self.camp_investors[camp_id] = []
        self.camp_investments[camp_id] = []
        return camp

    def get_camp(self, camp_id: str) -> Optional[FutureCamp]:
        """Retrieve a future camp by ID."""
        return self.future_camps.get(camp_id)

    def remove_camp(self, camp_id: str) -> None:
        """Remove a future camp and all associated investors/investments."""
        self.future_camps.pop(camp_id, None)
        self.camp_investors.pop(camp_id, None)
        self.camp_investments.pop(camp_id, None)

    def update_camp_status(self, camp_id: str, status: str) -> None:
        """Update a camp's status (planned, active, funded, complete)."""
        camp = self.future_camps.get(camp_id)
        if camp:
            camp.status = status

    # -- Investor management --------------------------------------------------

    def add_camp_investor(
        self,
        camp_id: str,
        investor_id: str,
        name: str,
        committed_amount: Decimal | float | str | int = ZERO,
        contact_email: str = "",
        contact_phone: str = "",
        notes: str = "",
    ) -> Investor:
        """Add an investor to a future camp.

        CRITICAL: This enforces the 10% standard rate. The 18% First Founders
        tier is automatically rejected for all future camps.

        Raises:
            ValueError: If someone tries to use the First Founders tier.
            KeyError: If camp_id is not found.
        """
        if camp_id not in self.future_camps:
            raise KeyError(f"Camp {camp_id} not found")

        camp = self.future_camps[camp_id]

        # Enforce: future camps ONLY use PRIVATE_INVESTORS (10%)
        # First Founders (18%) is NEVER available for future camps
        tier = InvestorTier.PRIVATE_INVESTORS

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
        self.camp_investors[camp_id].append(investor)
        return investor

    def add_camp_investment(
        self,
        camp_id: str,
        investment_id: str,
        investor_name: str,
        amount: Decimal | float | str | int,
        term_months: int = 60,
        notes: str = "",
    ) -> Investment:
        """Record a funded investment into a future camp.

        All investments use the 10% standard rate automatically.
        """
        if camp_id not in self.future_camps:
            raise KeyError(f"Camp {camp_id} not found")

        camp = self.future_camps[camp_id]
        rate = PRIVATE_INVESTORS_RATE

        # Create a pseudo investor if not already exists
        investor_id = f"{camp_id}_{investment_id}"
        existing = None
        for inv in self.camp_investors[camp_id]:
            if inv.name == investor_name:
                existing = inv
                break
        if existing is None:
            existing = self.add_camp_investor(
                camp_id=camp_id,
                investor_id=investor_id,
                name=investor_name,
                committed_amount=amount,
            )

        investment = Investment(
            investment_id=investment_id,
            investor_id=existing.investor_id,
            property_name=camp.name,
            amount=money(amount),
            tier=InvestorTier.PRIVATE_INVESTORS,
            annual_rate=rate,
            term_months=term_months,
            funded_date=date.today(),
            notes=notes,
        )
        self.camp_investments[camp_id].append(investment)
        return investment

    # -- Attempting 18% on a future camp (blocked) ---------------------------

    def attempt_first_founders_on_future_camp(
        self,
        camp_id: str,
    ) -> str:
        """Demonstrate that 18% First Founders is blocked for future camps.

        Returns an error message explaining why this is not allowed.
        This method exists to make the business rule explicit and testable.
        """
        if camp_id not in self.future_camps:
            return f"Camp {camp_id} not found"

        if is_first_founders_available():
            return (
                "First Founders (18%) is still available but ONLY for the "
                "Briscoe property. Future camps must use the 10% standard rate."
            )

        return (
            "BLOCKED: First Founders (18%) has already been used for Briscoe. "
            "This tier is one-time only. All future camps use the 10% "
            "Private Investors standard rate. 18% will NEVER be offered again."
        )

    # -- Progress tracking ----------------------------------------------------

    def camp_raise_progress(self, camp_id: str) -> dict:
        """Return raise progress for a specific camp."""
        if camp_id not in self.future_camps:
            raise KeyError(f"Camp {camp_id} not found")

        camp = self.future_camps[camp_id]
        investors = self.camp_investors.get(camp_id, [])
        investments = self.camp_investments.get(camp_id, [])

        committed = money(
            sum((inv.committed_amount for inv in investors), ZERO)
        )
        funded = money(sum((inv.amount for inv in investments), ZERO))

        target = camp.target_raise
        remaining = (target - funded).quantize(CENTS)
        pct_complete = (
            (funded / target * Decimal("100")) if target > ZERO else ZERO
        ).quantize(Decimal("0.01"))

        annual_debt_service = money(
            sum((inv.annual_interest for inv in investments), ZERO)
        )

        return {
            "camp_id": camp_id,
            "camp_name": camp.name,
            "address": camp.full_address,
            "target_raise": target,
            "committed": committed,
            "funded": funded,
            "remaining": remaining,
            "pct_complete": pct_complete,
            "investor_count": len(investors),
            "investment_count": len(investments),
            "annual_debt_service": annual_debt_service,
            "standard_rate_pct": PRIVATE_INVESTORS_RATE_PCT,
            "status": camp.status,
        }

    # -- Portfolio summary ----------------------------------------------------

    def portfolio_summary(self) -> dict:
        """Return a summary of all future camps in the raise pipeline."""
        camps = []
        total_target = ZERO
        total_funded = ZERO
        total_committed = ZERO
        total_annual_ds = ZERO

        for camp_id in self.future_camps:
            progress = self.camp_raise_progress(camp_id)
            camps.append(progress)
            total_target += progress["target_raise"]
            total_funded += progress["funded"]
            total_committed += progress["committed"]
            total_annual_ds += progress["annual_debt_service"]

        return {
            "total_camps": len(self.future_camps),
            "total_target_raise": money(total_target),
            "total_committed": money(total_committed),
            "total_funded": money(total_funded),
            "total_annual_debt_service": money(total_annual_ds),
            "standard_rate": f"{PRIVATE_INVESTORS_RATE_PCT}%",
            "first_founders_available": is_first_founders_available(),
            "first_founders_note": (
                "18% First Founders is Briscoe-only, one-time. "
                "Never available for future camps."
            ),
            "camps": camps,
        }

    def camp_detail_summary(self, camp_id: str) -> dict:
        """Return detailed investor and investment info for a specific camp."""
        if camp_id not in self.future_camps:
            raise KeyError(f"Camp {camp_id} not found")

        camp = self.future_camps[camp_id]
        investors = self.camp_investors.get(camp_id, [])
        investments = self.camp_investments.get(camp_id, [])

        investor_list = []
        for inv in investors:
            inv_funded = money(
                sum(
                    (i.amount for i in investments if i.investor_id == inv.investor_id),
                    ZERO,
                )
            )
            investor_list.append({
                "investor_id": inv.investor_id,
                "name": inv.name,
                "tier": inv.tier.value,
                "rate_pct": PRIVATE_INVESTORS_RATE_PCT,
                "committed": inv.committed_amount,
                "funded": inv_funded,
                "annual_debt_service": inv.annual_debt_service,
                "monthly_debt_service": inv.monthly_debt_service,
            })

        return {
            "camp_id": camp_id,
            "camp_name": camp.name,
            "address": camp.full_address,
            "status": camp.status,
            "target_raise": camp.target_raise,
            "arv_estimate": camp.arv_estimate,
            "construction_budget": camp.construction_budget,
            "standard_rate_pct": PRIVATE_INVESTORS_RATE_PCT,
            "investors": investor_list,
            "investment_count": len(investments),
        }
