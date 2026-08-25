"""
DSCR / NOI / LTV calculator for Camp BuildTrack.

Computes Debt Service Coverage Ratio, Net Operating Income, and Loan-to-Value
under downside (Case A — HUD transitional housing comps) and upside
(Case B — operator pro forma) scenarios.

All calculations use Decimal for precision.  No external dependencies.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from .models import (
    FinancialScenario,
    ScenarioType,
    money,
    pct,
    ZERO,
    CENTS,
)


# --------------------------------------------------------------------------- #
# Pre-built scenarios for 4821 Briscoe St                                    #
# --------------------------------------------------------------------------- #


def build_briscoe_scenarios() -> list[FinancialScenario]:
    """Return the two pre-built DSCR/NOI scenarios for 4821 Briscoe St.

    Case A (Downside): Based on HUD transitional housing comps.
        - Gross Revenue: $201,000 - $350,000
        - NOI: $101,000 - $175,000
        - DSCR: 2.2x - 3.8x
        - Basis: $23-$40/day/unit, 24 units in 12 rooms

    Case B (Upside): Based on operator pro forma.
        - Gross Revenue: $876,000
        - NOI: $438,000
        - DSCR: 9.5x
        - Basis: $100/day/unit

    Returns:
        List of two FinancialScenario objects (downside, upside).
    """
    downside = FinancialScenario(
        scenario_name="Case A - Downside (HUD Transitional Housing Comps)",
        scenario_type=ScenarioType.DOWNSIDE,
        gross_revenue_low=money(201_000),
        gross_revenue_high=money(350_000),
        noi_low=money(101_000),
        noi_high=money(175_000),
        dscr_low=Decimal("2.2"),
        dscr_high=Decimal("3.8"),
        basis="$23-$40/day/unit, 24 units in 12 rooms",
        units=24,
        rooms=12,
        description=(
            "Conservative estimate based on HUD transitional housing "
            "comparable properties. Uses $23-$40/day/unit with 24 units "
            "across 12 rooms."
        ),
    )

    upside = FinancialScenario(
        scenario_name="Case B - Upside (Operator Pro Forma)",
        scenario_type=ScenarioType.UPSIDE,
        gross_revenue_low=money(876_000),
        gross_revenue_high=money(876_000),
        noi_low=money(438_000),
        noi_high=money(438_000),
        dscr_low=Decimal("9.5"),
        dscr_high=Decimal("9.5"),
        basis="$100/day/unit",
        units=24,
        rooms=12,
        description=(
            "Operator pro forma based on $100/day/unit. This is the "
            "aggressive case assuming full occupancy at market rates."
        ),
    )

    return [downside, upside]


# --------------------------------------------------------------------------- #
# LTV calculations                                                              #
# --------------------------------------------------------------------------- #


def calculate_ltv(
    loan_amount: Decimal | float | str | int,
    property_value: Decimal | float | str | int,
) -> Decimal:
    """Calculate Loan-to-Value ratio as a percentage.

    Args:
        loan_amount: Total loan amount in dollars.
        property_value: Appraised or after-repair value in dollars.

    Returns:
        LTV as a percentage (e.g. Decimal('68.30') for 68.30%).

    Raises:
        ValueError: If property_value is zero or negative.
    """
    loan = money(loan_amount)
    value = money(property_value)
    if value <= ZERO:
        raise ValueError(f"Property value must be positive, got {value}")
    return (loan / value * Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def calculate_ltv_for_structure_a(
    refi_amount: Decimal | float | str | int = 480_000,
    arv_base: Decimal | float | str | int = 702_800,
    arv_with_patio: Decimal | float | str | int = 755_400,
) -> dict[str, Decimal]:
    """Calculate LTV for Structure A (single $480K refinance).

    Returns dict with ltv_base, ltv_with_patio, refi_amount, arv_base, arv_with_patio.
    """
    refi = money(refi_amount)
    base = money(arv_base)
    patio = money(arv_with_patio)
    return {
        "refi_amount": refi,
        "arv_base": base,
        "arv_with_patio": patio,
        "ltv_base": calculate_ltv(refi, base),
        "ltv_with_patio": calculate_ltv(refi, patio),
    }


def calculate_ltv_for_structure_b(
    dscr_loan_amount: Decimal | float | str | int = 285_000,
    investor_note_amount: Decimal | float | str | int = 195_000,
    arv_base: Decimal | float | str | int = 702_800,
) -> dict[str, Decimal]:
    """Calculate LTV for Structure B (split refi + investor notes).

    Returns dict with dscr_loan_amount, investor_note_amount, total_debt,
    arv_base, dscr_ltv, total_ltv.
    """
    dscr = money(dscr_loan_amount)
    notes = money(investor_note_amount)
    arv = money(arv_base)
    total_debt = dscr + notes
    return {
        "dscr_loan_amount": dscr,
        "investor_note_amount": notes,
        "total_debt": total_debt,
        "arv_base": arv,
        "dscr_ltv": calculate_ltv(dscr, arv),
        "total_ltv": calculate_ltv(total_debt, arv),
    }


# --------------------------------------------------------------------------- #
# NOI and DSCR calculations                                                     #
# --------------------------------------------------------------------------- #


def calculate_noi(
    gross_revenue: Decimal | float | str | int,
    operating_expenses: Decimal | float | str | int = ZERO,
    vacancy_rate_pct: Decimal | float | str | int = 5,
    expense_ratio_pct: Decimal | float | str | int = 50,
) -> Decimal:
    """Calculate Net Operating Income.

    NOI = Gross Revenue * (1 - vacancy rate) - Operating Expenses.
    If operating_expenses is zero, expense_ratio_pct estimates expenses
    as a percentage of effective gross revenue.
    """
    gr = money(gross_revenue)
    vacancy = pct(vacancy_rate_pct)
    expense_ratio = pct(expense_ratio_pct)
    effective_gross_revenue = (gr * (Decimal("1") - vacancy)).quantize(CENTS)
    if money(operating_expenses) > ZERO:
        opex = money(operating_expenses)
    else:
        opex = (effective_gross_revenue * expense_ratio).quantize(CENTS)
    noi = (effective_gross_revenue - opex).quantize(CENTS)
    return noi if noi > ZERO else ZERO


def calculate_dscr(
    noi: Decimal | float | str | int,
    annual_debt_service: Decimal | float | str | int,
) -> Decimal:
    """Calculate Debt Service Coverage Ratio.

    DSCR = NOI / Annual Debt Service.
    Lenders typically require minimum 1.20x to 1.25x.
    """
    net_op_income = money(noi)
    debt_service = money(annual_debt_service)
    if debt_service <= ZERO:
        raise ValueError(
            f"Annual debt service must be positive, got {debt_service}"
        )
    return (net_op_income / debt_service).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def calculate_max_loan_for_dscr(
    noi: Decimal | float | str | int,
    target_dscr: Decimal | float | str | int = 1.25,
    annual_rate_pct: Decimal | float | str | int = 9,
) -> Decimal:
    """Calculate the maximum loan amount supportable at a target DSCR.

    Uses interest-only: Max DS = NOI / target_DSCR, Max Loan = Max DS / rate.
    """
    net_op_income = money(noi)
    dscr_target = Decimal(str(target_dscr))
    rate = pct(annual_rate_pct)
    if rate == ZERO:
        return ZERO
    max_debt_service = (net_op_income / dscr_target).quantize(CENTS)
    max_loan = (max_debt_service / rate).quantize(CENTS)
    return max_loan


# --------------------------------------------------------------------------- #
# Scenario analysis                                                            #
# --------------------------------------------------------------------------- #


class DSCRAnalysis:
    """Complete DSCR analysis for the Briscoe property.

    Combines scenarios, LTV, and debt service into a single analysis object.
    """

    def __init__(
        self,
        scenarios: Optional[list[FinancialScenario]] = None,
        refi_amount: Decimal | float | str | int = 480_000,
        dscr_loan_amount: Decimal | float | str | int = 285_000,
        investor_note_amount: Decimal | float | str | int = 195_000,
        arv_base: Decimal | float | str | int = 702_800,
        arv_with_patio: Decimal | float | str | int = 755_400,
    ) -> None:
        self.scenarios = scenarios if scenarios else build_briscoe_scenarios()
        self.refi_amount = money(refi_amount)
        self.dscr_loan_amount = money(dscr_loan_amount)
        self.investor_note_amount = money(investor_note_amount)
        self.arv_base = money(arv_base)
        self.arv_with_patio = money(arv_with_patio)

    def _build_rate_scenarios(
        self, principal: Decimal
    ) -> dict:
        """Build DSCR results at 8%, 9%, 10% for the given principal."""
        rate_scenarios = {}
        for rate_pct in [8, 9, 10]:
            rate_key = f"{rate_pct}%"
            annual_ds = (principal * pct(rate_pct)).quantize(CENTS)
            dscr_results = {}
            for scenario in self.scenarios:
                mid_noi = (
                    (scenario.noi_low + scenario.noi_high) / 2
                ).quantize(CENTS)
                dscr_results[scenario.scenario_type.value] = {
                    "dscr_low": calculate_dscr(scenario.noi_low, annual_ds),
                    "dscr_high": calculate_dscr(scenario.noi_high, annual_ds),
                    "dscr_mid": calculate_dscr(mid_noi, annual_ds),
                    "noi_low": scenario.noi_low,
                    "noi_high": scenario.noi_high,
                    "annual_debt_service": annual_ds,
                }
            rate_scenarios[rate_key] = {
                "annual_debt_service": annual_ds,
                "monthly_debt_service": (
                    annual_ds / Decimal("12")
                ).quantize(CENTS),
                "scenarios": dscr_results,
            }
        return rate_scenarios

    def structure_a_summary(self) -> dict:
        """Return a complete summary of Structure A (single $480K refi)."""
        ltv = calculate_ltv_for_structure_a(
            self.refi_amount, self.arv_base, self.arv_with_patio
        )
        return {
            "structure": "A - Single $480K Refinance",
            "refi_amount": self.refi_amount,
            "ltv_base": ltv["ltv_base"],
            "ltv_with_patio": ltv["ltv_with_patio"],
            "arv_base": self.arv_base,
            "arv_with_patio": self.arv_with_patio,
            "amortization_years": 30,
            "rate_scenarios": self._build_rate_scenarios(self.refi_amount),
        }

    def structure_b_summary(self) -> dict:
        """Return a complete summary of Structure B (split refi + investor notes)."""
        ltv = calculate_ltv_for_structure_b(
            self.dscr_loan_amount,
            self.investor_note_amount,
            self.arv_base,
        )
        rate_scenarios = self._build_rate_scenarios(self.dscr_loan_amount)

        # Combined DSCR including investor note debt service (10% rate)
        investor_rate_pct = 10
        investor_annual_ds = (
            self.investor_note_amount * pct(investor_rate_pct)
        ).quantize(CENTS)
        dscr_annual_ds_9 = (
            self.dscr_loan_amount * pct(9)
        ).quantize(CENTS)
        total_ds = dscr_annual_ds_9 + investor_annual_ds
        combined_dscr = {}
        for scenario in self.scenarios:
            mid_noi = (
                (scenario.noi_low + scenario.noi_high) / 2
            ).quantize(CENTS)
            combined_dscr[scenario.scenario_type.value] = {
                "total_annual_debt_service": total_ds,
                "dscr_low": calculate_dscr(scenario.noi_low, total_ds),
                "dscr_high": calculate_dscr(scenario.noi_high, total_ds),
                "dscr_mid": calculate_dscr(mid_noi, total_ds),
            }

        return {
            "structure": (
                "B - Split Refi ($285K DSCR) + Investor Notes ($195K)"
            ),
            "dscr_loan_amount": self.dscr_loan_amount,
            "investor_note_amount": self.investor_note_amount,
            "total_debt": ltv["total_debt"],
            "dscr_ltv": ltv["dscr_ltv"],
            "total_ltv": ltv["total_ltv"],
            "arv_base": self.arv_base,
            "rate_scenarios": rate_scenarios,
            "combined_dscr_with_investor_notes": combined_dscr,
            "investor_note_annual_ds": investor_annual_ds,
            "investor_note_rate_pct": investor_rate_pct,
        }

    def compare_structures(self) -> dict:
        """Return a side-by-side comparison of Structure A vs B."""
        summary_a = self.structure_a_summary()
        summary_b = self.structure_b_summary()
        downside = next(
            s for s in self.scenarios
            if s.scenario_type == ScenarioType.DOWNSIDE
        )
        upside = next(
            s for s in self.scenarios
            if s.scenario_type == ScenarioType.UPSIDE
        )
        mid_noi_downside = (
            (downside.noi_low + downside.noi_high) / 2
        ).quantize(CENTS)
        mid_noi_upside = (
            (upside.noi_low + upside.noi_high) / 2
        ).quantize(CENTS)
        ds_a_9 = (self.refi_amount * pct(9)).quantize(CENTS)
        ds_b_9 = (self.dscr_loan_amount * pct(9)).quantize(CENTS)
        return {
            "structure_a": {
                "total_debt": self.refi_amount,
                "ltv_base": summary_a["ltv_base"],
                "ltv_with_patio": summary_a["ltv_with_patio"],
                "dscr_downside_mid_9pct": calculate_dscr(
                    mid_noi_downside, ds_a_9
                ),
                "dscr_upside_mid_9pct": calculate_dscr(
                    mid_noi_upside, ds_a_9
                ),
                "annual_debt_service_9pct": ds_a_9,
            },
            "structure_b": {
                "dscr_loan": self.dscr_loan_amount,
                "investor_notes": self.investor_note_amount,
                "total_debt": summary_b["total_debt"],
                "dscr_ltv": summary_b["dscr_ltv"],
                "total_ltv": summary_b["total_ltv"],
                "dscr_downside_mid_9pct": calculate_dscr(
                    mid_noi_downside, ds_b_9
                ),
                "dscr_upside_mid_9pct": calculate_dscr(
                    mid_noi_upside, ds_b_9
                ),
                "dscr_loan_annual_ds_9pct": ds_b_9,
            },
            "midpoint_noi": {
                "downside": mid_noi_downside,
                "upside": mid_noi_upside,
            },
        }

    def max_loan_analysis(
        self,
        target_dscr: Decimal | float | str | int = 1.25,
        rate_pct: Decimal | float | str | int = 9,
    ) -> dict:
        """Calculate the maximum loan amount at a target DSCR for each scenario."""
        results = {}
        for scenario in self.scenarios:
            mid_noi = (
                (scenario.noi_low + scenario.noi_high) / 2
            ).quantize(CENTS)
            results[scenario.scenario_type.value] = {
                "noi_low": scenario.noi_low,
                "noi_high": scenario.noi_high,
                "noi_mid": mid_noi,
                "max_loan_low": calculate_max_loan_for_dscr(
                    scenario.noi_low, target_dscr, rate_pct
                ),
                "max_loan_high": calculate_max_loan_for_dscr(
                    scenario.noi_high, target_dscr, rate_pct
                ),
                "max_loan_mid": calculate_max_loan_for_dscr(
                    mid_noi, target_dscr, rate_pct
                ),
                "target_dscr": Decimal(str(target_dscr)),
                "rate_pct": Decimal(str(rate_pct)),
            }
        return results
