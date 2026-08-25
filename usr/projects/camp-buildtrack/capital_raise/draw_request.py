"""
Draw Request generator for Camp BuildTrack.

Generates markdown-formatted construction draw request documents for the
Briscoe property. Pre-populates known spend categories (demo, foundation,
permits, site prep) and supports adding new draw items.

Python 3.12+, stdlib only.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from .models import (
    DrawItem,
    DrawSchedule,
    DrawStatus,
    money,
    ZERO,
    CENTS,
)


# --------------------------------------------------------------------------- #
# Pre-built budget categories for 4821 Briscoe St                             #
# --------------------------------------------------------------------------- #

# Known spent categories and amounts ($45K total spent)
KNOWN_SPENT_CATEGORIES = [
    {
        "item_id": "demo",
        "description": "Demolition and debris removal",
        "category": "demo",
        "budgeted_amount": 15_000,
        "spent_to_date": 15_000,
    },
    {
        "item_id": "foundation",
        "description": "Foundation repair and leveling",
        "category": "foundation",
        "budgeted_amount": 18_000,
        "spent_to_date": 18_000,
    },
    {
        "item_id": "permits",
        "description": "Building permits and city fees",
        "category": "permits",
        "budgeted_amount": 5_000,
        "spent_to_date": 5_000,
    },
    {
        "item_id": "site_prep",
        "description": "Site preparation and cleanup",
        "category": "site_prep",
        "budgeted_amount": 7_000,
        "spent_to_date": 7_000,
    },
]

# Remaining budget categories ($110K remaining)
REMAINING_BUDGET_CATEGORIES = [
    {
        "item_id": "framing",
        "description": "Framing and structural work",
        "category": "framing",
        "budgeted_amount": 25_000,
    },
    {
        "item_id": "roofing",
        "description": "Roofing and weatherproofing",
        "category": "roofing",
        "budgeted_amount": 15_000,
    },
    {
        "item_id": "electrical",
        "description": "Electrical rough-in and fixtures",
        "category": "electrical",
        "budgeted_amount": 18_000,
    },
    {
        "item_id": "plumbing",
        "description": "Plumbing rough-in and fixtures",
        "category": "plumbing",
        "budgeted_amount": 12_000,
    },
    {
        "item_id": "hvac",
        "description": "HVAC installation",
        "category": "hvac",
        "budgeted_amount": 15_000,
    },
    {
        "item_id": "finishes",
        "description": "Drywall, paint, and interior finishes",
        "category": "finishes",
        "budgeted_amount": 15_000,
    },
    {
        "item_id": "patio",
        "description": "Covered patio (optional ARV upside)",
        "category": "patio",
        "budgeted_amount": 10_000,
    },
]


def build_briscoe_draw_schedule(draw_number: int = 1) -> DrawSchedule:
    """Build a pre-populated draw schedule for 4821 Briscoe St.

    Includes all budget categories with known spent amounts for completed
    work and zero requested for remaining categories.

    Args:
        draw_number: The draw sequence number (default 1).

    Returns:
        A DrawSchedule with all line items populated.
    """
    schedule = DrawSchedule(
        draw_id=f"draw_{draw_number:03d}",
        property_name="4821 Briscoe St",
        property_address="4821 Briscoe St, Houston, TX 77033",
        draw_number=draw_number,
        request_date=date.today(),
        status=DrawStatus.DRAFT,
    )

    # Add known spent categories
    for cat in KNOWN_SPENT_CATEGORIES:
        item = DrawItem(
            item_id=cat["item_id"],
            description=cat["description"],
            category=cat["category"],
            budgeted_amount=money(cat["budgeted_amount"]),
            spent_to_date=money(cat["spent_to_date"]),
            requested_amount=ZERO,
        )
        schedule.add_item(item)

    # Add remaining budget categories (not yet started)
    for cat in REMAINING_BUDGET_CATEGORIES:
        item = DrawItem(
            item_id=cat["item_id"],
            description=cat["description"],
            category=cat["category"],
            budgeted_amount=money(cat["budgeted_amount"]),
            spent_to_date=ZERO,
            requested_amount=ZERO,
        )
        schedule.add_item(item)

    return schedule


class DrawRequestGenerator:
    """Generates markdown draw request documents for the Briscoe property.

    Usage:
        gen = DrawRequestGenerator()
        md = gen.generate_markdown(draw_schedule)
    """

    def __init__(self, property_name: str = "4821 Briscoe St") -> None:
        self.property_name = property_name

    def generate_markdown(
        self,
        schedule: Optional[DrawSchedule] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """Generate a complete markdown draw request document.

        Args:
            schedule: DrawSchedule to render. If None, uses default Briscoe.
            output_path: If provided, also writes the markdown to this file.

        Returns:
            The complete markdown document as a string.
        """
        if schedule is None:
            schedule = build_briscoe_draw_schedule()

        lines: list[str] = []
        lines.append(self._header(schedule))
        lines.append("")
        lines.append(self._property_section(schedule))
        lines.append("")
        lines.append(self._summary_section(schedule))
        lines.append("")
        lines.append(self._items_table(schedule))
        lines.append("")
        lines.append(self._status_section(schedule))
        lines.append("")
        lines.append(self._signatures_section(schedule))
        lines.append("")

        md = "\n".join(lines)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(md)

        return md

    def _header(self, s: DrawSchedule) -> str:
        return (
            f"# Draw Request #{s.draw_number:03d}\n"
            f"**Draw ID:** {s.draw_id}  \n"
            f"**Date:** {s.request_date.isoformat()}  \n"
            f"**Status:** {s.status.value.upper()}"
        )

    def _property_section(self, s: DrawSchedule) -> str:
        return (
            f"## Property Information\n"
            f"| Field | Value |\n"
            f"|-------|-------|\n"
            f"| Property Name | {s.property_name} |\n"
            f"| Address | {s.property_address} |\n"
            f"| Draw Number | {s.draw_number} |\n"
            f"| Request Date | {s.request_date.isoformat()} |\n"
            f"| Total Budget | ${s.total_budget:,.2f} |\n"
            f"| Spent to Date (prior draws) | ${s.total_spent_prior:,.2f} |\n"
            f"| Current Request | ${s.total_requested:,.2f} |\n"
            f"| Total Committed | ${s.total_committed:,.2f} |\n"
            f"| % Budget Used | {s.pct_of_budget_used:.1f}% |"
        )

    def _summary_section(self, s: DrawSchedule) -> str:
        remaining = (s.total_budget - s.total_committed).quantize(CENTS)
        pct_remaining = (
            Decimal("100") - s.pct_of_budget_used
        ).quantize(Decimal("0.01"))
        return (
            f"## Financial Summary\n"
            f"| Metric | Amount |\n"
            f"|--------|--------|\n"
            f"| Total Budget | ${s.total_budget:,.2f} |\n"
            f"| Spent to Date | ${s.total_spent_prior:,.2f} |\n"
            f"| This Draw Request | ${s.total_requested:,.2f} |\n"
            f"| Total Committed | ${s.total_committed:,.2f} |\n"
            f"| Remaining Budget | ${remaining:,.2f} |\n"
            f"| % Budget Used | {s.pct_of_budget_used:.1f}% |\n"
            f"| % Budget Remaining | {pct_remaining:.1f}% |"
        )

    def _items_table(self, s: DrawSchedule) -> str:
        header = (
            "## Line Items\n"
            "| # | Category | Description | Budget | Spent | "
            "Requested | Remaining | % Complete | Vendor | Over? |\n"
            "|---|----------|-------------|--------|-------|"
            "-----------|-----------|------------|--------|-------|\n"
        )
        rows = []
        for i, item in enumerate(s.items, 1):
            if item.percentage_complete > ZERO:
                pct_str = f"{item.percentage_complete * 100:.0f}%"
            else:
                pct_str = "--"
            over = "[WARN] YES" if item.over_budget else "[OK] No"
            rows.append(
                f"| {i} | {item.category} | {item.description} | "
                f"${item.budgeted_amount:,.2f} | "
                f"${item.spent_to_date:,.2f} | "
                f"${item.requested_amount:,.2f} | "
                f"${item.remaining_budget:,.2f} | "
                f"{pct_str} | "
                f"{item.vendor or '--'} | "
                f"{over} |"
            )
        return header + "\n".join(rows)

    def _status_section(self, s: DrawSchedule) -> str:
        status_emoji = {
            DrawStatus.DRAFT: "[DRAFT]",
            DrawStatus.SUBMITTED: "[SUBMITTED]",
            DrawStatus.APPROVED: "[APPROVED]",
            DrawStatus.FUNDED: "[FUNDED]",
            DrawStatus.REJECTED: "[REJECTED]",
        }
        emoji = status_emoji.get(s.status, "[DRAFT]")
        return (
            f"## Status\n"
            f"{emoji} **Current Status:** {s.status.value.upper()}\n"
            f"**Reviewer:** {s.reviewer or '--'}\n"
            f"**Notes:** {s.notes or '--'}"
        )

    def _signatures_section(self, s: DrawSchedule) -> str:
        return (
            f"## Approvals and Signatures\n"
            f"| Role | Name | Signature | Date |\n"
            f"|------|------|-----------|------|\n"
            f"| Requested By | | | |\n"
            f"| Reviewed By | {s.reviewer or ''} | | |\n"
            f"| Approved By | | | |\n"
            f"| Funded By | | | |\n"
            f"\n---\n"
            f"*Generated by Camp BuildTrack Capital Raise Module*\n"
            f"*Property: 4821 Briscoe St, Houston, TX 77033*\n"
            f"*Deadline: December 1, 2026*"
        )


def generate_briscoe_draw_request(
    draw_number: int = 1,
    output_path: Optional[str] = None,
) -> str:
    """Convenience function to generate a Briscoe draw request document.

    Args:
        draw_number: Draw sequence number.
        output_path: If provided, writes markdown to this file path.

    Returns:
        Complete markdown draw request document.
    """
    schedule = build_briscoe_draw_schedule(draw_number)
    gen = DrawRequestGenerator()
    return gen.generate_markdown(schedule, output_path)
