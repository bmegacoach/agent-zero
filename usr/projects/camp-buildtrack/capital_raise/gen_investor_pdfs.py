#!/usr/bin/env python3
"""Generate corrected investor PDFs for CAMP BuildTrack / 4821 Briscoe.

Capital-stack correction:
  - Product 1: Institutional DSCR lenders (7-10%) fund real-estate
    construction / rehab / refinancing. After Tech Camp 1 (SFR rehab) and the
    4-plex new construction are complete, DSCR lenders fund the whole portfolio
    at the lowest available rates.
  - Product 2: The private sponsor network (website / marketplace) funds
    campers and the CoachAI Tech Camp program. The 18% First Founders rate is a
    ONE-TIME offer for Tech Camp 1 (Briscoe) only. Every future camp uses 10%.
    This is NOT real-estate debt and is NOT secured by the property.

Oversubscription of the sponsor offer is acceptable.
"""
import os
from fpdf import FPDF

OUT = "/a0/usr/projects/camp-buildtrack/documents"
FONT_DIR = "/usr/share/fonts/truetype/liberation"

FONT_PATHS = {
    "": os.path.join(FONT_DIR, "LiberationSans-Regular.ttf"),
    "B": os.path.join(FONT_DIR, "LiberationSans-Bold.ttf"),
    "I": os.path.join(FONT_DIR, "LiberationSans-Italic.ttf"),
    "BI": os.path.join(FONT_DIR, "LiberationSans-BoldItalic.ttf"),
}