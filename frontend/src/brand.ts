/**
 * Central brand configuration for Shree Jay Ganesh Enterprises.
 * Update values here — they propagate to login page, sidebar, and PDF headers automatically.
 * The supplied company logo is served from /brand-logo.png.
 */
export const BRAND = {
  name: "Shree Jay Ganesh Enterprises",
  address: "A/P-AWASARI BK TAL-AMBEGAON DIST-PUNE",
  gstin: "27AAQPW5306B1ZK",
  /** Path served from /public — falls back to SVG in BrandLogo component if file is absent */
  logoSrc: "/brand-logo.png",
} as const;
