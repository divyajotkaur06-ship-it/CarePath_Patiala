# Hospital Import Report

- Run ID: 1  |  Status: **SUCCESS**  |  Started (UTC): 2026-11-02T15:17:17.102262+00:00
- Source: `Patiala_Hospitals_Verified.xlsx` (sheet `Patiala Hospitals`), SHA-256 `6f99f182e9d92af4399cb2c778d262826614145587bb7636c58694006c76430f`

## Counts

| Metric | Value |
|---|---|
| total_source_rows | 75 |
| blank_rows_skipped | 1 |
| rows_without_name_skipped | 0 |
| hospitals_in_file | 74 |
| hospitals_created | 74 |
| hospitals_updated | 0 |
| hospitals_unchanged | 0 |
| hospitals_skipped_manual_edit | 0 |
| categories_normalized | 29 |
| unknown_categories | 1 |
| missing_specialty | 1 |
| no_specific_specialty_linked | 2 |
| multispeciality_flagged | 15 |
| missing_address | 1 |
| missing_telephone | 0 |
| valid_source_urls | 19 |
| source_values_not_url | 1 |
| without_source_url | 55 |
| canonical_specialties_linked | 30 |
| hospital_specialty_links | 200 |
| warning_count | 13 |
| info_count | 3 |

## Category distribution

| Category | Hospitals |
|---|---|
| Government | 6 |
| Private | 67 |
| Unknown | 1 |

## Locality (derived from address text only)

| Locality | Hospitals |
|---|---|
| Patiala | 67 |
| Rajpura | 4 |
| Not stated | 1 |
| Samana | 1 |
| Nabha | 1 |

## Canonical specialty coverage

| Specialty slug | Hospitals |
|---|---|
| general-medicine | 25 |
| general-surgery | 23 |
| obstetrics-gynaecology | 15 |
| orthopaedics | 15 |
| dentistry | 14 |
| paediatrics | 12 |
| emergency-trauma | 11 |
| urology | 11 |
| ophthalmology | 10 |
| cardiology | 7 |
| critical-care | 7 |
| neonatology | 7 |
| neurology | 5 |
| dermatology | 4 |
| ent | 4 |
| nephrology | 4 |
| neurosurgery | 4 |
| oncology | 4 |
| plastic-surgery | 3 |
| pulmonology | 3 |
| fertility-ivf | 2 |
| gastroenterology | 2 |
| anaesthesiology | 1 |
| ayurveda | 1 |
| cardiothoracic-vascular-surgery | 1 |
| diabetes-care | 1 |
| laboratory-services | 1 |
| physiotherapy | 1 |
| psychiatry-mental-health | 1 |
| rheumatology | 1 |

## Warnings and notes

| Severity | Code | Row | Field | Message | Raw value |
|---|---|---|---|---|---|
| WARNING | INVALID_CATEGORY | 9 | category | Category value is not a recognised Government/Private value; stored as Unknown with the raw value preserved. | Rajindra Hospital, Patiala+B9 |
| INFO | BROAD_SPECIALTY_ONLY | 17 | specialties | Only a broad 'multispeciality' description is given; no specific departments could be linked. | multispeciality  |
| WARNING | SOURCE_NOT_URL | 19 | verification_source | Verification source is not a web URL; no link will be shown. | Arihant hospital |
| WARNING | MISSING_SPECIALTY | 24 | specialties | Specialty/services text is blank. |   |
| WARNING | UNUSUAL_PHONE_FORMAT | 27 | telephone | Telephone '0175222711' has 10 digits; stored exactly as found. | 0175222711 |
| INFO | ADDRESS_LABEL_REMOVED | 33 | address | Leading 'Address' label removed from the address text. | Address\nRamnagar, Rajpura, Patiala, Punjab |
| WARNING | PHONE_LEADING_ZERO_POSSIBLY_LOST | 33 | telephone | Telephone '1762520000' was stored as a number in the workbook; a leading 0 (STD code) may have been lost in the source. Stored exactly as found. | 1762520000 |
| WARNING | MISSING_ADDRESS | 34 | address | Address is missing; shown as 'Not listed' in the app. |  |
| WARNING | UNUSUAL_PHONE_FORMAT | 47 | telephone | Telephone '93577770999' has 11 digits; stored exactly as found. | 93577770999 |
| WARNING | PHONE_LEADING_ZERO_POSSIBLY_LOST | 49 | telephone | Telephone '1755018665' was stored as a number in the workbook; a leading 0 (STD code) may have been lost in the source. Stored exactly as found. | 1755018665 |
| WARNING | PHONE_LEADING_ZERO_POSSIBLY_LOST | 58 | telephone | Telephone '176522237' was stored as a number in the workbook; a leading 0 (STD code) may have been lost in the source. Stored exactly as found. | 176522237 |
| WARNING | PHONE_LEADING_ZERO_POSSIBLY_LOST | 60 | telephone | Telephone '1752218800' was stored as a number in the workbook; a leading 0 (STD code) may have been lost in the source. Stored exactly as found. | 1752218800 |
| WARNING | PINCODE_ADDRESS_MISMATCH | 76 | pincode | Address text contains PIN 147002 but the Pincode column says 147001. Both preserved; not auto-corrected. | Railway Station, Gurdwara,Dukhniwaran Sahib Road, Opposite State Collage Of Educatuion, Near Parssey Road,, Patiala, Punjab, 147002 |
| WARNING | SHARED_TELEPHONE | 45 | telephone | Telephone 9779092255 is listed for more than one hospital (rows 45, 56). | 9779092255 |
| WARNING | SHARED_TELEPHONE | 56 | telephone | Telephone 9779092255 is listed for more than one hospital (rows 45, 56). | 9779092255 |
| INFO | BLANK_ROW_SKIPPED | 63 |  | Completely blank row skipped. |  |
