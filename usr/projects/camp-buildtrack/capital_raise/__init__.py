"""
Camp BuildTrack Capital Raise Module.

A comprehensive fundraising and capital raise management system for the
4821 Briscoe St residential rehab project in Houston, TX.

Modules:
    models              - Core data classes (Investor, Loan, Draw, etc.)
    investor_tiers      - 18% First Founders, 10% Private, DSCR rates
    capital_raise_tracker - Structure A vs B tracking
    dscr_calculator     - NOI, DSCR, LTV calculations with scenarios
    lender_pipeline     - DSCR lender outreach and term sheet management
    draw_request        - Markdown construction draw request generator
    long_term_raise     - Multi-property raise for future Tech Camps
    dashboard           - Unified summary reporting

Usage:
    from capital_raise import CapitalRaiseDashboard
    dashboard = CapitalRaiseDashboard()
    print(dashboard.full_report())

Python 3.12+, stdlib only.
"""

from __future__ import annotations

# Core models
from .models import (
    CapitalStructurePlan,
    CapitalStructureType,
    DrawItem,
    DrawSchedule,
    DrawStatus,
    FinancialScenario,
    Investment,
    Investor,
    InvestorTier,
    Loan,
    LoanType,
    LenderStatus,
    ScenarioType,
    PropertyInfo,
    money,
    pct,
    ZERO,
    CENTS,
)

# Investor tier management
from .investor_tiers import (
    FIRST_FOUNDERS_RATE,
    FIRST_FOUNDERS_RATE_PCT,
    PRIVATE_INVESTORS_RATE,
    PRIVATE_INVESTORS_RATE_PCT,
    DSCR_LENDER_RATE_LOW,
    DSCR_LENDER_RATE_HIGH,
    DSCR_LENDER_DEFAULT_RATE,
    get_tier_rate,
    get_tier_rate_pct,
    get_tier_label,
    dscr_rate_is_in_range,
    get_dscr_debt_service,
    mark_first_founders_used,
    is_first_founders_available,
    validate_tier_for_property,
    validate_rate_for_tier,
    tier_summary,
)

# DSCR calculator
from .dscr_calculator import (
    DSCRAnalysis,
    build_briscoe_scenarios,
    calculate_ltv,
    calculate_ltv_for_structure_a,
    calculate_ltv_for_structure_b,
    calculate_noi,
    calculate_dscr,
    calculate_max_loan_for_dscr,
)

# Capital raise tracker
from .capital_raise_tracker import (
    CapitalRaiseTracker,
    build_briscoe_property,
    build_structure_a_plan,
    build_structure_b_plan,
)

# Lender pipeline
from .lender_pipeline import (
    LenderContact,
    LenderPipeline,
    PRIORITY_LENDERS,
    UNDERWRITING_BASIS,
    SECURITY_TYPE,
    CLOSE_TARGET_DATE,
    TERM_SHEET_TARGET_DAYS,
)

# Draw request
from .draw_request import (
    DrawRequestGenerator,
    build_briscoe_draw_schedule,
    generate_briscoe_draw_request,
)

# Long-term raise
from .long_term_raise import (
    FutureCamp,
    LongTermRaise,
)

# Dashboard
from .dashboard import CapitalRaiseDashboard

__version__ = "1.0.0"

__all__ = [
    # Models
    "CapitalStructurePlan",
    "CapitalStructureType",
    "DrawItem",
    "DrawSchedule",
    "DrawStatus",
    "FinancialScenario",
    "Investment",
    "Investor",
    "InvestorTier",
    "Loan",
    "LoanType",
    "LenderStatus",
    "ScenarioType",
    "PropertyInfo",
    "money",
    "pct",
    "ZERO",
    "CENTS",
    # Investor tiers
    "FIRST_FOUNDERS_RATE",
    "FIRST_FOUNDERS_RATE_PCT",
    "PRIVATE_INVESTORS_RATE",
    "PRIVATE_INVESTORS_RATE_PCT",
    "DSCR_LENDER_RATE_LOW",
    "DSCR_LENDER_RATE_HIGH",
    "DSCR_LENDER_DEFAULT_RATE",
    "get_tier_rate",
    "get_tier_rate_pct",
    "get_tier_label",
    "dscr_rate_is_in_range",
    "get_dscr_debt_service",
    "mark_first_founders_used",
    "is_first_founders_available",
    "validate_tier_for_property",
    "validate_rate_for_tier",
    "tier_summary",
    # DSCR calculator
    "DSCRAnalysis",
    "build_briscoe_scenarios",
    "calculate_ltv",
    "calculate_ltv_for_structure_a",
    "calculate_ltv_for_structure_b",
    "calculate_noi",
    "calculate_dscr",
    "calculate_max_loan_for_dscr",
    # Capital raise tracker
    "CapitalRaiseTracker",
    "build_briscoe_property",
    "build_structure_a_plan",
    "build_structure_b_plan",
    # Lender pipeline
    "LenderContact",
    "LenderPipeline",
    "PRIORITY_LENDERS",
    "UNDERWRITING_BASIS",
    "SECURITY_TYPE",
    "CLOSE_TARGET_DATE",
    "TERM_SHEET_TARGET_DAYS",
    # Draw request
    "DrawRequestGenerator",
    "build_briscoe_draw_schedule",
    "generate_briscoe_draw_request",
    # Long-term raise
    "FutureCamp",
    "LongTermRaise",
    # Dashboard
    "CapitalRaiseDashboard",
]
