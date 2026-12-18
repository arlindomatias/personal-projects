# New Species Specifications
This directory contains procedural definitions for new species to be added to the Paludarium.
Each file contains the parameters required by the `creatures` and `behavior` modules.

## Integration Guide
To add a species from this folder:
1. Copy the definition into `src/aquarium/core/species.py`.
2. If specific behavior overrides are needed, add them to the respective behavior package's configuration.
3. Update the `Species` list in `src/aquarium/core/species.py`.

## Current Species
All four are in the shop since 2026-12-18. `aquarium/src/aquarium/core/species.py` is the source of
truth: sizes, proportions and colours there were corrected to the real animals and differ from these files.

- Amano Shrimp (Shrimp, Large, Bottom Dweller, Grazer)
- Java loach (Fish, Bottom Dweller, Elongated)
- Glass Catfish (Fish, Transparent, Large)
- Goldstripe rasbora (Fish, Schooling, Golden)
