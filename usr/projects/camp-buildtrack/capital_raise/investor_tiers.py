"""
Investor tier definitions and rate management for Camp BuildTrack.

CRITICAL BUSINESS RULES:
    - FIRST_FOUNDERS (18% annual): Briscoe-only, one-time offer. After Briscoe
      this tier NEVER appears again.  No future camp may offer 18%.
    - PRIVATE_INVESTORS (10% annual): Standard rate for all future Tech Camps.
    - DSCR_LENDER (8-10%): Institutional DSCR lenders (Corridor Funding, Casa
      Lending, RCN Capital).  Rate is negotiated, target 8-10% range.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .models import InvestorTier, money, pct, ZERO


# --------------------------------------------------------------------------- #
# Tier rate constants                                                          #
# --------------------------------------------------------------------------- #

# First Founders: 18% annual — Briscoe only, one-time
FIRST_FOUNDERS_RATE = pct("18")
FIRST_FOUNDERS_RATE_PCT = Decimal("18")

# Private Investors: 10% annual — standard for all future camps
PRIVATE_INVESTORS_RATE = pct("10")
PRIVATE_INVESTORS_RATE_PCT = Decimal("10")

# DSCR Lender: target 8-10% range, negotiated with specific lender
DSCR_LENDER_RATE_LOW = pct("8")
DSCR_LENDER_RATE_HIGH = pct("10")
DSCR_LENDER_RATE_LOW_PCT = Decimal("8")
DSCR_LENDER_RATE_HIGH_PCT = Decimal("10")
DSCR_LENDER_DEFAULT_RATE = pct("9")  # midpoint assumption for planning

# Mapping for quick lookup
TIER_RATES: dict[InvestorTier, Decimal] = {
    InvestorTier.FIRST_FOUNDERS: FIRST_FOUNDERS_RATE,
    InvestorTier.PRIVATE_INVESTORS: PRIVATE_INVESTORS_RATE,
    InvestorTier.DSCR_LENDER: DSCR_LENDER_DEFAULT_RATE,
}

# Human-readable tier names
TIER_LABELS: dict[InvestorTier, str] = {
    InvestorTier.FIRST_FOUNDERS: "First Founders (18% — Briscoe only, one-time)",
    InvestorTier.PRIVATE_INVESTORS: "Private Investors (10% — standard, all future camps)",
    InvestorTier.DSCR_LENDER: "DSCR Lender (8-10% — institutional, negotiated)",
}

# --------------------------------------------------------------------------- #
# Rate retrieval                                                                #
# --------------------------------------------------------------------------- #


def get_tier_rate(tier: InvestorTier) -> Decimal:
    """Return the default annual rate (as a Decimal fraction) for a tier.

    Args:
        tier: The InvestorTier to look up.

    Returns:
        Decimal annual rate (e.g. Decimal('0.18') for 18%).
    """
    return TIER_RATES.get(tier, ZERO)


def get_tier_rate_pct(tier: InvestorTier) -> Decimal:
    """Return the default annual rate as a whole-number percentage.

    Args:
        tier: The InvestorTier to look up.

    Returns:
        Decimal percentage (e.g. Decimal('18') for 18%).
    """
    rate = get_tier_rate(tier)
    return (rate * Decimal("100")).quantize(Decimal("0.01"))


def get_tier_label(tier: InvestorTier) -> str:
    """Return a human-readable label for the tier."""
    return TIER_LABELS.get(tier, tier.value)


# --------------------------------------------------------------------------- #
# DSCR lender rate helpers                                                      #
# --------------------------------------------------------------------------- #


def dscr_rate_is_in_range(rate: Decimal | float | str | int) -> bool:
    """Check whether a DSCR lender rate falls within the target 8-10% range.

    Args:
        rate: The proposed annual rate as a percentage (e.g. 8.5 for 8.5%).

    Returns:
        True if the rate is between 8% and 10% inclusive.
    """
    r = Decimal(str(rate))
    return DSCR_LENDER_RATE_LOW_PCT <= r <= DSCR_LENDER_RATE_HIGH_PCT


def get_dscr_debt_service(
    loan_amount: Decimal | float | str | int,
    annual_rate_pct: Decimal | float | str | int,
) -> Decimal:
    """Calculate annual debt service for a DSCR loan.

    Uses interest-only for DSCR qualification purposes (most DSCR lenders
    qualify on interest-only or 30-year amortisation; this returns
    interest-only which is the conservative qualification basis).

    Args:
        loan_amount: Principal amount in dollars.
        annual_rate_pct: Annual interest rate as a percentage (e.g. 9 for 9%).

    Returns:
        Annual interest-only debt service in dollars.
    """
    principal = money(loan_amount)
    rate = pct(annual_rate_pct)
    return (principal * rate).quantize(Decimal("0.01"))


# --------------------------------------------------------------------------- #
# Business rule enforcement                                                     #
# --------------------------------------------------------------------------- #

# Track whether the First Founders tier has been used (Briscoe).
# In a production system this would be persisted; for the module it's
# tracked in-memory and via the LongTermRaise planner.
_first_founders_used = False
_first_founders_property: Optional[str] = None


def mark_first_founders_used(property_name: str = "4821 Briscoe St") -> None:
    """Record that the First Founders (18%) tier has been used for Briscoe.

    This is a one-time, irreversible action.  After calling this, any attempt
    to create a First Founders investment for a different property will raise
    a ValueError.

    Args:
        property_name: The property where First Founders was offered.
    """
    global _first_founders_used, _first_founders_property
    _first_founders_used = True
    _first_founders_property = property_name


def is_first_founders_available() -> bool:
    """Return True if the 18% First Founders tier has NOT yet been used."""
    return not _first_founders_used


def validate_tier_for_property(
    tier: InvestorTier,
    property_name: str,
    is_briscoe: bool = False,
) -> None:
    """Validate that a tier is allowed for the given property.

    Enforces the critical business rule: First Founders (18%) may only be
    used on the Briscoe property, and only once.  After Briscoe, any attempt
    to use the First Founders tier raises ValueError.

    Args:
        tier: The InvestorTier to validate.
        property_name: Name of the property seeking investment.
        is_briscoe: True if this is the Briscoe property.

    Raises:
        ValueError: If the tier is not allowed for this property.
    """
    if tier == InvestorTier.FIRST_FOUNDERS:
        if _first_founders_used and _first_founders_property != property_name:
            raise ValueError(
                "First Founders (18%) tier has already been used for "
                f"{_first_founders_property}. This tier is Briscoe-only and "
                "one-time. Use PRIVATE_INVESTORS (10%) for all future camps."
            )
        if not is_briscoe and not _first_founders_used:
            raise ValueError(
                "First Founders (18%) tier is only available for the Briscoe "
                "property. All future camps must use PRIVATE_INVESTORS (10%)."
            )
        if _first_founders_used and _first_founders_property == property_name:
            # Already used on Briscoe — can't offer twice
            raise ValueError(
                "First Founders (18%) has already been offered for Briscoe. "
                "This is a one-time tier and cannot be offered again."
            )
    # PRIVATE_INVESTORS and DSCR_LENDER are always valid


def validate_rate_for_tier(
    tier: InvestorTier,
    rate_pct: Decimal | float | str | int,
) -> None:
    """Validate that a proposed rate is appropriate for the tier.

    Args:
        tier: The InvestorTier.
        rate_pct: Proposed annual rate as a percentage (e.g. 10 for 10%).

    Raises:
        ValueError: If the rate doesn't match the tier's rules.
    """
    r = Decimal(str(rate_pct))

    if tier == InvestorTier.FIRST_FOUNDERS:
        if r != FIRST_FOUNDERS_RATE_PCT:
            raise ValueError(
                f"First Founders rate must be exactly {FIRST_FOUNDERS_RATE_PCT}%. "
                f"Got {r}%.")
    elif tier == InvestorTier.PRIVATE_INVESTORS:
        if r != PRIVATE_INVESTORS_RATE_PCT:
            raise ValueError(
                f"Private Investors rate must be exactly "
                f"{PRIVATE_INVESTORS_RATE_PCT}%. Got {r}%.")
    elif tier == InvestorTier.DSCR_LENDER:
        if not dscr_rate_is_in_range(r):
            raise ValueError(
                f"DSCR lender rate must be between {DSCR_LENDER_RATE_LOW_PCT}% "
                f"and {DSCR_LENDER_RATE_HIGH_PCT}%. Got {r}%.")


# --------------------------------------------------------------------------- #
# Tier summary (for reporting)                                                  #
# --------------------------------------------------------------------------- #


def tier_summary() -> list[dict[str, str]]:
    """Return a summary list of all investor tiers for display.

    Returns:       List of dicts with keys: tier, label, rate_pct, description.
    """
    return [
        {
            "tier": InvestorTier.FIRST_FOUNDERS.value,
            "label": "First Founders",
            "rate_pct": f"{FIRST_FOUNDERS_RATE_PCT}%",
            "description": (
                "Briscoe-only, one-time offer. After Briscoe this tier "
                "never appears again."
            ),
        },
        {
            "tier": InvestorTier.PRIVATE_INVESTORS.value,
            "label": "Private Investors",
            "rate_pct": f"{PRIVATE_INVESTORS_RATE_PCT}%",
            "description": "Standard rate for all future Tech Camps.",
        },
        {
            "tier": InvestorTier.DSCR_LENDER.value,
            "label": "DSCR Lender",
            "rate_pct": f"{DSCR_LENDER_RATE_LOW_PCT}-{DSCR_LENDER_RATE_HIGH_PCT}%",
            "description": (
                "Institutional DSCR lenders (Corridor Funding, Casa Lending, "
                "RCN Capital). Rate negotiated, target 8-10% range."
            ),
        },
    ]
