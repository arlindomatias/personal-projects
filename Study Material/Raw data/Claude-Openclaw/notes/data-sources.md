# Data sources for the running example

**Decision (author, 2026-11-11): World Bank Open Data — health indicators from World Development Indicators (WDI, source id 2).**
The data is aggregated by country and year, with no personal data. Language priority: Bash > Python > R.

## Terms (read 2026-11-11)

Pages read in full: https://data.worldbank.org/summary-terms-of-use and https://datacatalog.worldbank.org/public-licenses

- Default license: CC BY 4.0 plus additional terms. Commercial use is explicitly allowed ("for commercial or noncommercial purposes").
- Required attribution format: "The World Bank: Dataset name: Data source (if known)." It must follow each dataset's metadata. Sub-licensees must get the same requirement, which can be met by giving the terms-of-use URL.
- Must not imply World Bank endorsement and must not use its name or logo in connection with the use.
- Third-party data may have additional terms, which are stated in the dataset or indicator metadata. **Check each indicator.**
- Mandatory dispute-resolution clause: mediation, then arbitration.
- Use via the World Bank APIs is expressly permitted.
- **Not yet read:** the controlling agreement https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets. Read it before publishing data in the repository.

## Candidate indicators — per-indicator license (API metadata, 2026-11-11)

Method: `curl "https://api.worldbank.org/v2/sources/2/series/<ID>/metadata?format=json"` (fields `License_Type` and `License_URL`).

| ID | Indicator | Original source | License |
|----|-----------|-----------------|---------|
| SP.DYN.LE00.IN | Life expectancy at birth, total (years) | UN Population Division (WPP), NSOs | CC BY-4.0 ✅ |
| SH.IMM.MEAS | Immunization, measles (% of children ages 12-23 months) | WHO, UNICEF | CC BY-4.0 ✅ |
| SH.MED.PHYS.ZS | Physicians (per 1,000 people) | — | CC BY-4.0 ✅ |
| SH.XPD.CHEX.GD.ZS | Current health expenditure (% of GDP) | WHO Global Health Expenditure Database | ⏳ not verified (API returned an empty body) |
| SH.DYN.MORT | Mortality rate, under-5 (per 1,000 live births) | UN IGME (UNICEF, WHO, WB, UNPD) | ⏳ not verified (API returned an empty body) |
| SH.TBS.INCD | Incidence of tuberculosis (per 100,000 people) | — | ⏳ not verified (request timed out) |

Note: the life expectancy metadata says annual WPP series are interpolated from 5-year data. This limitation is worth discussing in the analysis chapters.
