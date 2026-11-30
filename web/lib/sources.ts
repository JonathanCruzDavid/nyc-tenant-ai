// Where the law text comes from, and how current it is.
// Update these when the corpus is re-ingested (python -m tenant_ai.ingest).

export const DATA_SOURCES = [
  {
    name: "New York State statutes",
    publisher: "New York State Senate, Open Legislation API",
    url: "https://legislation.nysenate.gov",
    asOf: "retrieved November 30, 2026",
    covers:
      "General Obligations Law §§ 7-101 to 7-109 (security deposits); Real Property Law Article 6-A " +
      "(Good Cause Eviction) and selected Article 7 sections (renewal and non-renewal notices, roommates, " +
      "subletting, retaliation, rent receipts, fees, habitability, bed bugs, and more); Real Property " +
      "Actions and Proceedings Law §§ 711, 749, 753, 768, 853 (eviction notices, lockouts).",
  },
] as const;

export const NOT_COVERED = [
  "New York City local laws: the Housing Maintenance Code (heat, hot water, repairs, mold), the NYC Rent " +
    "Stabilization Law, and the FARE Act (broker fees). These aren't included yet.",
  "Court decisions (case law), which often decide how these statutes apply",
  "Regulations such as the Rent Stabilization Code (9 NYCRR) and agency rules",
  "Rent control, the NYC Human Rights Law (including source-of-income discrimination), and public housing (NYCHA) rules",
  "Federal law",
  "Changes to the law after the date above",
];

/** Label for a citation link, based on where it points. */
export function publisherFor(url: string): string {
  if (url.includes("nysenate.gov")) return "Official text: NY State Senate";
  return "Source";
}
