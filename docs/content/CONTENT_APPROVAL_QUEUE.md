# Content Approval Queue

Proposed changes are **not applied**. Each item needs HouseThat approval.

| ID | Affected record | Existing value | Proposed value | Reason | Supporting source | Approval |
|---|---|---|---|---|---|---|
| A001 | Project `etyrhtehy` RERA | (blank) | Keep blank until official number provided; optionally move to draft/pending if marketing implies registration | Compliance — do not invent RERA | No portal verification on file | Required |
| A002 | Project `live-lose` RERA | (blank) | Keep blank until official number provided; optionally move to draft/pending if marketing implies registration | Compliance — do not invent RERA | No portal verification on file | Required |
| A003 | Project `prestige-bougainvillea-gardens-sector-150-noida` RERA | (blank) | Keep blank until official number provided; optionally move to draft/pending if marketing implies registration | Compliance — do not invent RERA | No portal verification on file | Required |
| A004 | Project `prestige-vihar` RERA | (blank) | Keep blank until official number provided; optionally move to draft/pending if marketing implies registration | Compliance — do not invent RERA | No portal verification on file | Required |
| A005 | Project `test-green-residency` placements | home_featured, home_launches, home_catalog, properties, builder, sector | Disable homepage placements (`home_featured`/`home_launches`/`home_catalog`) | Likely test/placeholder inventory on homepage | DB name/builder heuristics; no external brochure cited | Required |
| A006 | Project `test-green-residency` RERA | (blank) | Keep blank until official number provided; optionally move to draft/pending if marketing implies registration | Compliance — do not invent RERA | No portal verification on file | Required |
| A007 | Project `cassandra-ashley` placements | home_catalog, properties, builder, sector | Disable homepage placements (`home_featured`/`home_launches`/`home_catalog`) | Likely test/placeholder inventory on homepage | DB name/builder heuristics; no external brochure cited | Required |
| A008 | Builder `b-live` | is_published=True | Unpublish or rename after confirming not production builder | Lorem/test-like name | Name heuristic only | Required |
| A009 | Builder `prestige-group` about | length 0 | Draft about from official developer site/brochure (not invented) | Profile incomplete | Need official source URL/PDF from team | Required |
| A010 | Builder `prob-b` | is_published=True | Unpublish or rename after confirming not production builder | Lorem/test-like name | Name heuristic only | Required |
| A011 | Builder `test-developer` | is_published=True | Unpublish or rename after confirming not production builder | Lorem/test-like name | Name heuristic only | Required |
| A012 | Location `sector-150` Sector CMS | empty about/CMS | Either supply verified sector copy or remove homepage featured until ready | Featured with empty CMS | No verified sector copy in DB | Required |
| A013 | Location `sector-99-noida` Sector CMS | empty about/CMS | Either supply verified sector copy or remove homepage featured until ready | Featured with empty CMS | No verified sector copy in DB | Required |
| A014 | Web story `prestige-sector-150-noida-a-new-chapter-in-luxury-living` claims | published luxury/location narrative | Editorial review for accuracy; mark indicative where needed | Compliance / marketing accuracy | Existing story body in CRM | Required |
| A015 | Article `fddfbffbvd` | draft junk title | Keep unpublished or delete after approval | Non-content placeholder | Obvious test title | Required |
| A016 | CompanyPage legal | privacy_len=0 terms_len=0 | Legal counsel draft only; do not auto-generate | Legal compliance | None in DB | Required |
| A017 | Testimonials module | 0 records | Keep empty; collect genuine reviews later | Trust — no fake testimonials | Count=0 | Required before any publish |
| A018 | AmenityCatalog | 0 catalog rows (project kinds exist) | Optionally seed catalog names to match existing kinds — no project reassignment without source | Consistency | project_amenity kind counts in audit JSON | Required |

**Total queued proposals:** 18

Stop condition met: queue ready; **no proposed content changes were applied.**
