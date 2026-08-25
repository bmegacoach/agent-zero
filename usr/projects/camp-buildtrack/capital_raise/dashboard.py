"""
Dashboard for Camp BuildTrack Capital Raise.

Provides unified summary reporting across all capital-raise modules:
tracker, DSCR analysis, lender pipeline, and long-term raise.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .models import money, ZERO, CENTS
from .capital_raise_tracker import CapitalRaiseTracker
from .dscr_calculator import DSCRAnalysis, build_briscoe_scenarios
from .lender_pipeline import LenderPipeline
from .investor_tiers import tier_summary, is_first_founders_available
from .long_term_raise import LongTermRaise


class CapitalRaiseDashboard:
    """Unified dashboard for the Camp BuildTrack capital raise.

    Aggregates data from all modules into a single report:
    - Property status (budget, spent, remaining, ARV)
    - Capital structure A vs B comparison
    - DSCR/NOI scenario analysis
    - Lender pipeline status
    - Investor tier summary
    - Long-term raise portfolio
    """

    def __init__(
        self,
        tracker: Optional[CapitalRaiseTracker] = None,
        dscr_analysis: Optional[DSCRAnalysis] = None,
        lender_pipeline: Optional[LenderPipeline] = None,
        long_term_raise: Optional[LongTermRaise] = None,
    ) -> None:
        self.tracker = tracker or CapitalRaiseTracker()
        self.dscr = dscr_analysis or DSCRAnalysis()
        self.lenders = lender_pipeline or LenderPipeline()
        self.long_term = long_term_raise or LongTermRaise()

    # -- Full report ---------------------------------------------------------

    def full_report(self) -> str:
        """Generate a complete text dashboard report.

        Returns a formatted string suitable for CLI output.
        """
        sections = [
            self._header(),
            self._property_status(),
            self._capital_structures(),
            self._dscr_analysis(),
            self._lender_pipeline(),
            self._investor_tiers(),
            self._long_term_raise(),
            self._footer(),
        ]
        return "\n\n".join(sections)

    def _header(self) -> str:
        return (
            "=" * 72
            + "\n  CAMP BUILDTRACK - CAPITAL RAISE DASHBOARD\n"
            + "  4821 Briscoe St, Houston, TX 77033\n"
            + "=" * 72
        )

    def _property_status(self) -> str:
        p = self.tracker.property
        return (
            "--- PROPERTY STATUS ---\n"
            f"  Address:       {p.full_address}\n"
            f"  Total Budget:  ${p.total_budget:,.2f}\n"
            f"  Spent to Date: ${p.spent_to_date:,.2f} "
            f"({p.pct_budget_spent:.1f}%)\n"
            f"  Remaining:     ${p.remaining_budget:,.2f} "
            f"({p.pct_budget_remaining:.1f}%)\n"
            f"  Current Loan:  ${p.current_loan_amount:,.2f}\n"
            f"  ARV (base):    ${p.arv_base:,.2f}\n"
            f"  ARV (patio):   ${p.arv_with_patio:,.2f}\n"
            f"  Deadline:      {p.deadline.isoformat()}"
        )

    def _capital_structures(self) -> str:
        prog_a = self.tracker.raise_progress(
            self.tracker.structure_a.structure_type
        )
        prog_b = self.tracker.raise_progress(
            self.tracker.structure_b.structure_type
        )
        comp = self.dscr.compare_structures()
        sa = comp["structure_a"]
        sb = comp["structure_b"]
        lines = [
            "--- CAPITAL STRUCTURES ---",
            "",
            "  STRUCTURE A: Single $480K Refinance",
            f"    Total Raise:     ${prog_a['target']:,.2f}",
            f"    Committed:       ${prog_a['committed']:,.2f}",
            f"    Remaining:       ${prog_a['remaining']:,.2f}",
            f"    % Complete:      {prog_a['pct_complete']:.1f}%",
            f"    LTV (base ARV):  {sa['ltv_base']:.1f}%",
            f"    LTV (patio ARV): {sa['ltv_with_patio']:.1f}%",
            f"    DS @ 9%:         ${sa['annual_debt_service_9pct']:,.2f}/yr",
            f"    DSCR (downside): {sa['dscr_downside_mid_9pct']:.1f}x",
            f"    DSCR (upside):   {sa['dscr_upside_mid_9pct']:.1f}x",
            "",
            "  STRUCTURE B: Split Refi + Investor Notes",
            f"    DSCR Loan:       ${sb['dscr_loan']:,.2f}",
            f"    Investor Notes:  ${sb['investor_notes']:,.2f}",
            f"    Total Debt:       ${sb['total_debt']:,.2f}",
            f"    DSCR LTV:         {sb['dscr_ltv']:.1f}%",
            f"    Total LTV:        {sb['total_ltv']:.1f}%",
            f"    DS @ 9% (DSCR):   ${sb['dscr_loan_annual_ds_9pct']:,.2f}/yr",
            f"    DSCR (downside):  {sb['dscr_downside_mid_9pct']:.1f}x",
            f"    DSCR (upside):    {sb['dscr_upside_mid_9pct']:.1f}x",
            "",
            "  Uses of Funds (both structures):",
            f"    Retire debt:     ${self.tracker.structure_a.debt_retired:,.2f}",
            f"    Finish rehab:    ${self.tracker.structure_a.rehab_funding:,.2f}",
            f"    Launch capital:  ${self.tracker.structure_a.launch_capital:,.2f}",
        ]
        return "\n".join(lines)

    def _dscr_analysis(self) -> str:
        scenarios = self.dscr.scenarios
        lines = ["--- DSCR / NOI SCENARIOS ---"]
        for s in scenarios:
            lines.append("")
            lines.append(f"  {s.scenario_name}")
            lines.append(f"    Gross Revenue:  {s.gross_revenue_range}")
            lines.append(f"    NOI:           {s.noi_range}")
            lines.append(f"    DSCR:          {s.dscr_range}")
            lines.append(f"    Basis:         {s.basis}")
        # Max loan analysis
        max_loan = self.dscr.max_loan_analysis()
        lines.append("")
        lines.append("  Max Loan at 1.25x DSCR, 9% rate:")
        for scenario_key, data in max_loan.items():
            lines.append(
                f"    {scenario_key}: "
                f"${data['max_loan_low']:,.0f} - "
                f"${data['max_loan_high']:,.0f} "
                f"(mid: ${data['max_loan_mid']:,.0f})"
            )
        return "\n".join(lines)

    def _lender_pipeline(self) -> str:
        summary = self.lenders.pipeline_summary()
        lines = [
            "--- LENDER PIPELINE ---",
            f"  Total Lenders:      {summary['total_lenders']}",
            f"  Active:             {summary['active_lenders']}",
            f"  Term Sheets:        {summary['term_sheets_received']}",
            f"  Overdue:            {summary['overdue_lenders']}",
            f"  Best Rate:          {summary.get('best_rate', 'N/A')}".rstrip("None"),
            f"  Best Lender:        {summary.get('best_lender', 'N/A')}",
            f"  Target (term sheet): {summary['target_term_sheet_days']} business days",
            f"  Close Target:       {summary['close_target_date']}",
            f"  Underwriting:       {summary['underwriting_basis']}",
            f"  Security:           {summary['security_type']}",
            "",
            "  Lender Details:",
        ]
        for ld in self.lenders.lender_detail_summary():
            rate_str = (
                f"{ld['proposed_rate']}%" if ld["proposed_rate"] else "--"
            )
            lines.append(
                f"    [{ld['priority']}] {ld['lender_name']}: "
                f"{ld['status']} | Rate: {rate_str}"
            )
        return "\n".join(lines)

    def _investor_tiers(self) -> str:
        tiers = tier_summary()
        lines = [
            "--- INVESTOR TIERS ---",
            f"  First Founders Available: {is_first_founders_available()}",
            "",
        ]
        for t in tiers:
            lines.append(f"  {t['label']}: {t['rate_pct']}")
            lines.append(f"    {t['description']}")
        # Current investors
        inv_summary = self.tracker.investor_summary()
        lines.append("")
        lines.append(f"  Current Investors: {len(inv_summary)}")
        for inv in inv_summary:
            lines.append(
                f"    {inv['name']} ({inv['tier']}): "
                f"${inv['committed']:,.0f} committed, "
                f"${inv['funded']:,.0f} funded, "
                f"{float(inv['annual_rate'])*100:.0f}% rate"
            )
        return "\n".join(lines)

    def _long_term_raise(self) -> str:
        portfolio = self.long_term.portfolio_summary()
        lines = [
            "--- LONG-TERM RAISE (Future Tech Camps) ---",
            f"  Total Future Camps:  {portfolio['total_camps']}",
            f"  Total Target Raise:  ${portfolio['total_target_raise']:,.2f}",
            f"  Total Funded:        ${portfolio['total_funded']:,.2f}",
            f"  Standard Rate:       {portfolio['standard_rate']}",
            f"  First Founders:      {portfolio['first_founders_note']}",
        ]
        for camp in portfolio.get("camps", []):
            lines.append("")
            lines.append(
                f"  {camp['camp_name']} ({camp['camp_id']}): "
                f"{camp['status']}"
            )
            lines.append(f"    Target: ${camp['target_raise']:,.0f}")
            lines.append(f"    Funded: ${camp['funded']:,.0f} ({camp['pct_complete']:.1f}%)")
            lines.append(f"    Rate:  {camp['standard_rate_pct']}% standard")
        return "\n".join(lines)

    def _footer(self) -> str:
        return "=" * 72 + "\n  End of Dashboard Report\n" + "=" * 72

    # -- JSON summary (for programmatic use) ---------------------------------

    def json_summary(self) -> dict:
        """Return a machine-readable summary dict."""
        comp = self.dscr.compare_structures()
        return {
            "property": {
                "name": self.tracker.property.name,
                "address": self.tracker.property.full_address,
                "budget": str(self.tracker.property.total_budget),
                "spent": str(self.tracker.property.spent_to_date),
                "remaining": str(self.tracker.property.remaining_budget),
                "arv_base": str(self.tracker.property.arv_base),
                "arv_patio": str(self.tracker.property.arv_with_patio),
                "deadline": self.tracker.property.deadline.isoformat(),
            },
            "structure_a": self.tracker.raise_progress(
                self.tracker.structure_a.structure_type
            ),
            "structure_b": self.tracker.raise_progress(
                self.tracker.structure_b.structure_type
            ),
            "dscr_comparison": comp,
            "lender_pipeline": self.lenders.pipeline_summary(),
            "long_term": self.long_term.portfolio_summary(),
            "first_founders_available": is_first_founders_available(),
        }
