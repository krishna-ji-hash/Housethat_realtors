# Homepage Placement Plan (Recommendations Only)

**No placements were changed.** Approval required before CRM updates.

## Current enabled placements by section

### `builder` (3)
- Test Green Residency (`test-green-residency`) priority=1 status=published
- Prestige Bougainvillea Gardens, Sector 150 Noida (`prestige-bougainvillea-gardens-sector-150-noida`) priority=104 status=published
- test project noida (`cassandra-ashley`) priority=104 status=published

### `home_catalog` (3)
- Test Green Residency (`test-green-residency`) priority=1 status=published
- Prestige Bougainvillea Gardens, Sector 150 Noida (`prestige-bougainvillea-gardens-sector-150-noida`) priority=102 status=published
- test project noida (`cassandra-ashley`) priority=102 status=published

### `home_featured` (3)
- Test Green Residency (`test-green-residency`) priority=1 status=published
- Prestige Bougainvillea Gardens, Sector 150 Noida (`prestige-bougainvillea-gardens-sector-150-noida`) priority=100 status=published
- Prestige vihar (`prestige-vihar`) priority=100 status=published

### `home_launches` (2)
- Test Green Residency (`test-green-residency`) priority=1 status=published
- Prestige vihar (`prestige-vihar`) priority=100 status=published

### `properties` (4)
- Test Green Residency (`test-green-residency`) priority=1 status=published
- Prestige Bougainvillea Gardens, Sector 150 Noida (`prestige-bougainvillea-gardens-sector-150-noida`) priority=103 status=published
- Prestige vihar (`prestige-vihar`) priority=103 status=published
- test project noida (`cassandra-ashley`) priority=103 status=published

### `sector` (4)
- Test Green Residency (`test-green-residency`) priority=1 status=published
- Prestige Bougainvillea Gardens, Sector 150 Noida (`prestige-bougainvillea-gardens-sector-150-noida`) priority=105 status=published
- Prestige vihar (`prestige-vihar`) priority=105 status=published
- test project noida (`cassandra-ashley`) priority=105 status=published

## Recommended placement matrix

| Project | Existing enabled | Recommended | Priority | Reason | Pub status | Approval |
|---|---|---|---|---|---|---|
| Hyacinth Alston | — | properties, sector (+ builder if profile ready); avoid featured until verified | 50–100 | Published but incomplete media/RERA/description risk | published | **Yes** |
| Live | — | none on homepage (properties only if retained for QA) | n/a | Name/builder/location looks like test or placeholder inventory | published | **Yes** |
| Prestige Bougainvillea Gardens, Sector 150 Noida | home_featured, home_catalog, properties, builder, sector | home_featured, properties, builder, sector | 10–20 | Most complete real inventory candidate; still needs RERA verification | published | **Yes** |
| Prestige vihar | home_featured, home_launches, properties, sector | properties, sector (+ builder if profile ready); avoid featured until verified | 50–100 | Published but incomplete media/RERA/description risk | published | **Yes** |
| Test Green Residency | home_featured, home_launches, home_catalog, properties, builder, sector | none on homepage (properties only if retained for QA) | n/a | Name/builder/location looks like test or placeholder inventory | published | **Yes** |
| test project noida | home_catalog, properties, builder, sector | none on homepage (properties only if retained for QA) | n/a | Name/builder/location looks like test or placeholder inventory | published | **Yes** |

## Empty / risk sections
- `home_launches` currently includes test-like projects — clear after approval.
- Do not invent rent/pre-launch inventory to fill empty public filters.
- Testimonials: **0 records** — keep empty-state hidden (existing behaviour).
