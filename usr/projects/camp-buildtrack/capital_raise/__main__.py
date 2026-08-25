#!/usr/bin/env python3
"""
CLI entry point for the Camp BuildTrack Capital Raise module.

Usage:
    python -m capital_raise              # Print full dashboard report
    python -m capital_raise --json       # Print JSON summary
    python -m capital_raise --draw       # Generate draw request markdown
    python -m capital_raise --help        # Show help

Python 3.12+, stdlib only.
"""

from __future__ import annotations

import sys
import json

from .dashboard import CapitalRaiseDashboard
from .draw_request import generate_briscoe_draw_request
from .dscr_calculator import build_briscoe_scenarios, DSCRAnalysis
from .capital_raise_tracker import build_briscoe_property, build_structure_a_plan, build_structure_b_plan, CapitalRaiseTracker
from .lender_pipeline import LenderPipeline
from .long_term_raise import LongTermRaise
from .investor_tiers import mark_first_founders_used


def _build_dashboard() -> CapitalRaiseDashboard:
    """Build a fully populated dashboard with Briscoe data."""
    # Property and structures
    property_info = build_briscoe_property()
    struct_a = build_structure_a_plan()
    struct_b = build_structure_b_plan()
    tracker = CapitalRaiseTracker(property_info, struct_a, struct_b)

    # DSCR analysis with pre-built scenarios
    scenarios = build_briscoe_scenarios()
    dscr = DSCRAnalysis(scenarios)

    # Lender pipeline (pre-populated with priority lenders)
    lenders = LenderPipeline()

    # Long-term raise (empty for now, ready for future camps)
    long_term = LongTermRaise()

    return CapitalRaiseDashboard(
        tracker=tracker,
        dscr_analysis=dscr,
        lender_pipeline=lenders,
        long_term_raise=long_term,
    )


def main() -> int:
    """Main CLI entry point."""
    args = sys.argv[1:]

    if "--help" in args or "-h" in args:
        print_help()
        return 0

    if "--draw" in args:
        # Generate and print a draw request markdown document
        output_path = None
        if "--output" in args:
            idx = args.index("--output")
            if idx + 1 < len(args):
                output_path = args[idx + 1]

        md = generate_briscoe_draw_request(draw_number=1, output_path=output_path)
        print(md)
        if output_path:
            print(f"\n--- Draw request written to {output_path} ---")
        return 0

    # Build the dashboard
    dashboard = _build_dashboard()

    if "--json" in args:
        summary = dashboard.json_summary()
        print(json.dumps(summary, indent=2, default=str))
        return 0

    # Default: print full text report
    print(dashboard.full_report())
    return 0


def print_help() -> None:
    """Print CLI help text."""
    print(
        "Camp BuildTrack Capital Raise Module\n"
        "=====================================\n"
        "\n"
        "Usage:\n"
        "  python -m capital_raise              Print full dashboard report\n"
        "  python -m capital_raise --json        Print JSON summary\n"
        "  python -m capital_raise --draw       Generate draw request markdown\n"
        "  python -m capital_raise --draw --output FILE.md  Write draw to file\n"
        "  python -m capital_raise --help        Show this help\n"
        "\n"
        "Modules:\n"
        "  models              Core data classes\n"
        "  investor_tiers      18% First Founders, 10% Private, DSCR rates\n"
        "  capital_raise_tracker  Structure A vs B tracking\n"
        "  dscr_calculator     NOI, DSCR, LTV calculations with scenarios\n"
        "  lender_pipeline     DSCR lender outreach and term sheet management\n"
        "  draw_request        Markdown construction draw request generator\n"
        "  long_term_raise     Multi-property raise for future Tech Camps\n"
        "  dashboard           Unified summary reporting\n"
    )


if __name__ == "__main__":
    sys.exit(main())
