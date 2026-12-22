# Data attribution

The files in `data/raw/` come from **World Bank Open Data**. They are distributed under the
[Creative Commons Attribution 4.0 International License (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/),
subject to the World Bank Terms of Use for Datasets:
https://www.worldbank.org/ext/en/legal/terms-conditions/datasets

- The World Bank: World Development Indicators: Life expectancy at birth, total (years) (SP.DYN.LE00.IN). Data source: UN Population Division, World Population Prospects; national statistical offices.
- The World Bank: World Development Indicators: Immunization, measles (% of children ages 12-23 months) (SH.IMM.MEAS). Data source: WHO and UNICEF.
- The World Bank: World Development Indicators: Physicians (per 1,000 people) (SH.MED.PHYS.ZS).
- The World Bank: Country metadata (region and income level), World Bank API v2.

**Changes made:** the data was retrieved from the World Bank API v2 (JSON) on 2026-11-11, for the years 2000–2023, and converted to CSV with `jq`. The columns are `country_name,iso3,year,value`, and missing values are written as `""`. `countries.csv` keeps only `iso3,name,region,income_level`. No values were altered.

This project is not affiliated with, sponsored or endorsed by The World Bank.

Anyone who redistributes these files must keep this attribution and the link to the terms of use above.
