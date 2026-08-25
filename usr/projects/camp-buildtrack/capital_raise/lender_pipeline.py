"""
Lender Pipeline for Camp BuildTrack.

Tracks DSCR lender outreach, term sheet management, and pipeline status.
Target lenders: Corridor Funding, Casa Lending, RCN Capital.
Goal: Term sheets within 10 business days, docs by month-end, close aligned
with CO issuance + Class 1 move-in (Dec 1, 2026).
Security: First-lien Deed of Trust on completed property.
Underwriting basis: 'bricks and dirt' (SFR comps), not business value.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from .models import LenderStatus, money, pct, ZERO, CENTS


# --------------------------------------------------------------------------- #
# Target lenders                                                               #
# --------------------------------------------------------------------------- #

PRIORITY_LENDERS = [
    "Corridor Funding",
    "Casa Lending",
    "RCN Capital",
]

# Timeline targets
TERM_SHEET_TARGET_DAYS = 10       # business days from first contact
DOCS_OPEN_TARGET = "month-end"   # docs opened by month-end
CLOSE_TARGET_DATE = date(2026, 12, 1)

# Underwriting basis
UNDERWRITING_BASIS = "bricks and dirt"  # SFR comps, not business value/goodwill
SECURITY_TYPE = "First-lien Deed of Trust on completed property"


# --------------------------------------------------------------------------- #
# Lender pipeline dataclass                                                    #
# --------------------------------------------------------------------------- #

@dataclass
class LenderContact:
    """Represents a single lender in the outreach pipeline."""

    lender_id: str
    lender_name: str
    priority: int = 1            # 1 = highest priority
    contact_name: str = ""
    contact_email: str = ""
    contact_phone: str = ""
    website: str = ""
    status: LenderStatus = LenderStatus.NOT_CONTACTED
    first_contact_date: Optional[date] = None
    term_sheet_received_date: Optional[date] = None
    notes: str = ""

    # Term sheet details (filled when received)
    proposed_rate: Optional[Decimal] = None
    proposed_loan_amount: Optional[Decimal] = None
    proposed_ltv: Optional[Decimal] = None
    proposed_amortization: int = 30
    proposed_term_years: int = 30
    proposed_monthly_payment: Optional[Decimal] = None
    fees_points: Optional[Decimal] = None
    term_sheet_expiry: Optional[date] = None

    @property
    def is_priority(self) -> bool:
        """True if this lender is in the priority list."""
        return self.lender_name in PRIORITY_LENDERS

    @property
    def days_since_contact(self) -> int | None:
        """Business days since first contact (None if not contacted)."""
        if self.first_contact_date is None:
            return None
        return (date.today() - self.first_contact_date).days

    @property
    def term_sheet_overdue(self) -> bool:
        """True if term sheet is expected but not received within target."""
        if self.first_contact_date is None:
            return False
        if self.status.value in (
            LenderStatus.TERM_SHEET_RECEIVED.value,
            LenderStatus.UNDERWRITING.value,
            LenderStatus.COMMITTED.value,
            LenderStatus.CLOSED.value,
        ):
            return False
        target = self.first_contact_date + timedelta(
            days=TERM_SHEET_TARGET_DAYS + 4  # add 4 weekend days approx
        )
        return date.today() > target

    @property
    def rate_in_range(self) -> bool:
        """True if proposed rate is in the 8-10% target range."""
        if self.proposed_rate is None:
            return False
        return Decimal("8") <= self.proposed_rate <= Decimal("10")

    @property
    def status_label(self) -> str:
        """Human-readable status label."""
        labels = {
            LenderStatus.NOT_CONTACTED: "Not Contacted",
            LenderStatus.CONTACTED: "Contacted",
            LenderStatus.TERM_SHEET_RECEIVED: "Term Sheet Received",
            LenderStatus.UNDERWRITING: "Underwriting",
            LenderStatus.COMMITTED: "Committed",
            LenderStatus.CLOSED: "Closed",
            LenderStatus.DECLINED: "Declined",
        }
        return labels.get(self.status, str(self.status))


# --------------------------------------------------------------------------- #
# Lender Pipeline Manager                                                      #
# --------------------------------------------------------------------------- #

class LenderPipeline:
    """Manages the DSCR lender outreach pipeline.

    Tracks all lender contacts, term sheets, and pipeline progress against
    the target timeline (term sheets in 10 business days, docs by month-end,
    close by Dec 1, 2026).
    """

    def __init__(self) -> None:
        self.lenders: dict[str, LenderContact] = {}
        self._init_priority_lenders()

    def _init_priority_lenders(self) -> None:
        """Pre-populate the three priority DSCR lenders."""
        for i, name in enumerate(PRIORITY_LENDERS, 1):
            lender = LenderContact(
                lender_id=f"lender_{i:02d}",
                lender_name=name,
                priority=i,
            )
            self.lenders[lender.lender_id] = lender

    # -- CRUD ----------------------------------------------------------------

    def add_lender(self, lender: LenderContact) -> None:
        """Add a lender to the pipeline."""
        self.lenders[lender.lender_id] = lender

    def get_lender(self, lender_id: str) -> Optional[LenderContact]:
        """Retrieve a lender by ID."""
        return self.lenders.get(lender_id)

    def find_by_name(self, name: str) -> Optional[LenderContact]:
        """Find a lender by name (case-insensitive)."""
        lower = name.lower()
        for lender in self.lenders.values():
            if lender.lender_name.lower() == lower:
                return lender
        return None

    def remove_lender(self, lender_id: str) -> None:
        """Remove a lender from the pipeline."""
        self.lenders.pop(lender_id, None)

    # -- Status updates ------------------------------------------------------

    def mark_contacted(
        self,
        lender_id: str,
        contact_date: Optional[date] = None,
        notes: str = "",
    ) -> None:
        """Mark a lender as contacted."""
        lender = self._require(lender_id)
        lender.status = LenderStatus.CONTACTED
        lender.first_contact_date = contact_date or date.today()
        if notes:
            lender.notes = notes

    def record_term_sheet(
        self,
        lender_id: str,
        proposed_rate: Decimal | float | str | int,
        proposed_loan_amount: Decimal | float | str | int,
        proposed_ltv: Decimal | float | str | int,
        amortization: int = 30,
        term_years: int = 30,
        fees_points: Optional[Decimal | float | str | int] = None,
        expiry_date: Optional[date] = None,
        notes: str = "",
    ) -> None:
        """Record a received term sheet from a lender."""
        lender = self._require(lender_id)
        lender.status = LenderStatus.TERM_SHEET_RECEIVED
        lender.term_sheet_received_date = date.today()
        lender.proposed_rate = Decimal(str(proposed_rate))
        lender.proposed_loan_amount = money(proposed_loan_amount)
        lender.proposed_ltv = Decimal(str(proposed_ltv))
        lender.proposed_amortization = amortization
        lender.proposed_term_years = term_years
        if fees_points is not None:
            lender.fees_points = Decimal(str(fees_points))
        lender.term_sheet_expiry = expiry_date
        if notes:
            lender.notes = notes
        # Calculate monthly payment
        principal = lender.proposed_loan_amount
        rate = pct(proposed_rate)
        n = Decimal(amortization * 12)
        if rate == ZERO:
            lender.proposed_monthly_payment = (principal / n).quantize(CENTS)
        else:
            factor = (Decimal("1") + rate) ** n
            num = principal * rate * factor
            den = factor - Decimal("1")
            lender.proposed_monthly_payment = (
                num / den
            ).quantize(CENTS)

    def advance_status(self, lender_id: str) -> None:
        """Advance a lender to the next pipeline stage."""
        lender = self._require(lender_id)
        order = [
            LenderStatus.NOT_CONTACTED,
            LenderStatus.CONTACTED,
            LenderStatus.TERM_SHEET_RECEIVED,
            LenderStatus.UNDERWRITING,
            LenderStatus.COMMITTED,
            LenderStatus.CLOSED,
        ]
        try:
            idx = order.index(lender.status)
            if idx < len(order) - 1:
                lender.status = order[idx + 1]
        except ValueError:
            pass  # DECLINED is not in the progression

    def decline(self, lender_id: str, reason: str = "") -> None:
        """Mark a lender as declined."""
        lender = self._require(lender_id)
        lender.status = LenderStatus.DECLINED
        if reason:
            lender.notes = reason

    # -- Pipeline queries -----------------------------------------------------

    @property
    def total_lenders(self) -> int:
        return len(self.lenders)

    @property
    def active_lenders(self) -> list[LenderContact]:
        """Lenders that are not declined or closed."""
        return [
            l for l in self.lenders.values()
            if l.status not in (LenderStatus.DECLINED, LenderStatus.CLOSED)
        ]

    @property
    def term_sheets_received(self) -> list[LenderContact]:
        """Lenders that have submitted term sheets."""
        return [
            l for l in self.lenders.values()
            if l.status in (
                LenderStatus.TERM_SHEET_RECEIVED,
                LenderStatus.UNDERWRITING,
                LenderStatus.COMMITTED,
                LenderStatus.CLOSED,
            )
        ]

    @property
    def best_term_sheet(self) -> Optional[LenderContact]:
        """Return the lender with the best (lowest) rate among term sheets."""
        sheets = [
            l for l in self.term_sheets_received
            if l.proposed_rate is not None
        ]
        if not sheets:
            return None
        return min(sheets, key=lambda l: l.proposed_rate)

    @property
    def overdue_lenders(self) -> list[LenderContact]:
        """Lenders past the term sheet target window."""
        return [l for l in self.lenders.values() if l.term_sheet_overdue]

    # -- Summary --------------------------------------------------------------

    def pipeline_summary(self) -> dict:
        """Return a summary of the entire lender pipeline."""
        status_counts: dict[str, int] = {}
        for lender in self.lenders.values():
            label = lender.status_label
            status_counts[label] = status_counts.get(label, 0) + 1

        return {
            "total_lenders": self.total_lenders,
            "active_lenders": len(self.active_lenders),
            "term_sheets_received": len(self.term_sheets_received),
            "overdue_lenders": len(self.overdue_lenders),
            "status_counts": status_counts,
            "target_term_sheet_days": TERM_SHEET_TARGET_DAYS,
            "close_target_date": CLOSE_TARGET_DATE.isoformat(),
            "underwriting_basis": UNDERWRITING_BASIS,
            "security_type": SECURITY_TYPE,
            "best_rate": (
                str(self.best_term_sheet.proposed_rate)
                if self.best_term_sheet
                else None
            ),
            "best_lender": (
                self.best_term_sheet.lender_name
                if self.best_term_sheet
                else None
            ),
        }

    def lender_detail_summary(self) -> list[dict]:
        """Return detailed info for each lender for display."""
        result = []
        for lender in sorted(
            self.lenders.values(), key=lambda l: l.priority
        ):
            result.append({
                "lender_id": lender.lender_id,
                "lender_name": lender.lender_name,
                "priority": lender.priority,
                "status": lender.status_label,
                "is_priority": lender.is_priority,
                "first_contact": (
                    lender.first_contact_date.isoformat()
                    if lender.first_contact_date
                    else None
                ),
                "days_since_contact": lender.days_since_contact,
                "term_sheet_overdue": lender.term_sheet_overdue,
                "proposed_rate": lender.proposed_rate,
                "proposed_loan_amount": lender.proposed_loan_amount,
                "proposed_ltv": lender.proposed_ltv,
                "proposed_amortization": lender.proposed_amortization,
                "proposed_monthly_payment": lender.proposed_monthly_payment,
                "rate_in_range": lender.rate_in_range,
                "fees_points": lender.fees_points,
                "term_sheet_expiry": (
                    lender.term_sheet_expiry.isoformat()
                    if lender.term_sheet_expiry
                    else None
                ),
                "notes": lender.notes,
            })
        return result

    # -- Internal helpers ----------------------------------------------------

    def _require(self, lender_id: str) -> LenderContact:
        lender = self.lenders.get(lender_id)
        if lender is None:
            raise KeyError(f"Lender {lender_id} not found")
        return lender