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
      "(Good Cause Eviction) and selected Article 7 sections (notices, roommates, subletting, retaliation, " +
      "receipts, fees, habitability, and more); Real Property Actions and Proceedings Law §§ 711, 749, 753, 768, 853.",
  },
  {
    name: "New York City Administrative Code",
    publisher: "American Legal Publishing, NYC Administrative Code online edition",
    url: "https://codelibrary.amlegal.com/codes/newyorkcity/latest/overview",
    asOf: "current through Local Law 2026/171, enacted November 21, 2026",
    covers:
      "Housing Maintenance Code (heat, hot water, repairs, mold, pests, painting, pets, window guards, " +
      "cooling), Rent Stabilization Law §§ 26-501 to 26-517, unlawful eviction §§ 26-521 to 26-523, " +
      "and the FARE Act broker-fee rules §§ 20-699.20 to 20-699.24.",
  },
] as const;

export const NOT_COVERED = [
  "Court decisions (case law), which often decide how these statutes apply",
  "Regulations such as the Rent Stabilization Code (9 NYCRR) and agency rules",
  "NYC rent control, the NYC Human Rights Law (including source-of-income discrimination), and public housing (NYCHA) rules",
  "Federal law, and laws of places outside New York City",
  "Changes to the law after the dates above",
];

/** Label for a citation link, based on where it points. */
export function publisherFor(url: string): string {
  if (url.includes("nysenate.gov")) return "Official text: NY State Senate";
  if (url.includes("amlegal.com")) return "NYC Administrative Code (American Legal Publishing)";
  return "Source";
}
