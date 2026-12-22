#!/usr/bin/env bash
# Print a short summary of a World Bank indicator CSV with the columns
# country_name,iso3,year,value.
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <indicator.csv>" >&2
  exit 1
fi

file="$1"
if [[ ! -r "$file" ]]; then
  echo "error: cannot read '$file'" >&2
  exit 1
fi

# Fields are counted from the end of the line: country names may contain
# commas (e.g. "Korea, Rep."), but iso3, year and value never do.
# LC_ALL=C keeps a dot as the decimal separator regardless of the user's locale.
LC_ALL=C awk -F, -v file="$file" '
  NR == 1 { next }
  {
    gsub(/"/, "")
    rows++
    iso3 = $(NF - 2); year = $(NF - 1); value = $NF
    if (iso3 == "") no_code++; else codes[iso3] = 1
    if (value == "") missing++
    if (min_year == "" || year < min_year) min_year = year
    if (max_year == "" || year > max_year) max_year = year
  }
  END {
    n = 0; for (c in codes) n++
    printf "File:               %s\n", file
    printf "Rows:               %d\n", rows
    printf "Entities (ISO3):    %d\n", n
    printf "Rows without ISO3:  %d\n", no_code
    printf "Years:              %s-%s\n", min_year, max_year
    printf "Missing values:     %d (%.1f%%)\n", missing, 100 * missing / rows
  }
' "$file"
