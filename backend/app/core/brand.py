"""
Central brand configuration for Shree Jay Ganesh Enterprises.

Import BRAND wherever company identity is needed (PDF headers, email templates, etc.).
Updating values here propagates everywhere — do not duplicate these strings inline.
"""

BRAND: dict = {
    "name": "Shree Jay Ganesh Enterprises",
    "address": "A/P-AWASARI BK TAL-AMBEGAON DIST-PUNE",
    "gstin": "27AAQPW5306B1ZK",
    "for_line": "FOR M/S SHREE JAY GANESH ENTERPRISES",
    # Path relative to the backend root; PDF service resolves it at runtime.
    "logo_path": "uploads/brand-logo.png",
}
