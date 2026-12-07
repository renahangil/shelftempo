# Online Retail II data contract

This contract defines the first local dataset release. The daily demand proxy
is the gross number of eligible merchandise units sold. The workbook records
transactions and supplies no inventory or availability history. The UCI
dictionary defines invoice numbers beginning with `C` as cancellations.
[UCI data dictionary][uci] · [Data attribution](../data-attribution.md)

## Source identity and overlap

- Verify the workbook SHA-256 and record the source URL, original retrieval
  date if known, local verification date, parser version, and contract and
  pipeline revisions in the manifest. Record header names, row counts, and
  timestamp bounds by sheet. Assign every input row its sheet name and
  one-based Excel row number before parsing or filtering.
- Read both sheets using their complete eight-column schema. Parse dates as
  recorded retailer-local timestamps and derive calendar dates without a time
  zone conversion. Keep original stock codes for lineage. Normalize working
  codes as text by trimming whitespace and uppercasing letters. Preserve
  leading zeroes present in text codes. Convert an integral numeric cell to
  ordinary decimal text. Apply the same normalization to invoice identifiers.
- For this workbook, compare the multisets of all eight parsed values in both
  sheets from December 1 through December 9, 2010, inclusive. Require 22,523
  matching occurrences per sheet with zero unmatched occurrences. Keep the
  occurrences in `Year 2009-2010` and account for the matching occurrences in
  `Year 2010-2011` as overlap copies. Stop the batch if the verified workbook
  identity or overlap assertion fails.
- Keep repeated lines within the retained data. The source provides no
  invoice-line identifier to distinguish repeated purchases of the same item
  from duplicate records. Report identical-row candidates and their units
  without collapsing their multiplicity.

## Transaction eligibility

A merchandise code matches `^[0-9]{5}[A-Z]*$` or is one of the verified
exceptions below. The exceptions occur on priced positive lines with physical
product descriptions in this workbook. Use exact matches for exceptions.

```text
DCGS0003 DCGS0004 DCGS0037 DCGS0041 DCGS0044 DCGS0058
DCGS0062 DCGS0066N DCGS0068 DCGS0069 DCGS0070 DCGS0072
DCGS0075 DCGS0076 DCGSSBOY DCGSSGIRL PADS SP1002
```

After overlap reconciliation, assign each retained line to the first matching
rule in the table. Parsed quantity must be an integer. Price must be a finite
number. Missing, malformed, or unsupported values go to quarantine when a rule
requires the value. Missing customer ID or description alone does not make a
line ineligible.

| Condition | Disposition | Effect on daily metrics |
| --- | --- | --- |
| Missing or invalid date, stock code, invoice, quantity, or price | Quarantine with a reason | Excluded |
| Code is `ADJUST` or `ADJUST2` | Explicit adjustment | Excluded |
| Code is `AMAZONFEE`, `B`, `BANK CHARGES`, `C2`, `D`, `DOT`, `M`, `POST`, `S`, `TEST001`, `TEST002`, or matches `^GIFT_0001_[0-9]+$` | Non-merchandise or non-sale line | Excluded |
| Code is outside the verified merchandise patterns, or invoice does not match `^C?[0-9]{6}$` | Quarantine with a reason | Excluded |
| Merchandise line on a `C` invoice with negative quantity | Cancellation | Report its absolute units in the audit |
| Other merchandise line on a `C` invoice | Quarantine the sign conflict | Excluded |
| Merchandise line on a regular invoice with positive quantity and positive price | Eligible sale | Add quantity to `units_sold` |
| Merchandise line on a regular invoice with positive quantity and zero price | Zero-price line | Excluded from paid sales |
| Remaining merchandise line | Quarantine unresolved negative quantities, zero quantities, or invalid prices | Excluded |

The source cannot establish that a cancellation or negative adjustment
resulted in a physical return. Publish `units_returned` as the count of
independently identified physical returns. For this workbook the count is
zero because there is no verified return indicator. Document that limitation
with the release and reconcile cancellation units separately in the audit.
Sales units are gross, with cancellations and adjustments excluded from the
sum.

Choose the product label from the most frequent nonblank text description on
eligible sale lines after trimming and collapsing whitespace. Break ties by
ascending Unicode code-point order. Use the stock code as the fallback label.
Keep invoice and customer identifiers out of the serving schema.

## Daily coverage

Use the dates from a SKU's first through last eligible sale as its observed
span. A SKU with one eligible sale date has a one-day span. Build one row for
each date inside the span. A covered date meets both conditions below.

- It is strictly inside the workbook's overall first and last source dates.
  These two boundary dates are treated as partial.
- At least one eligible sale for any SKU appears in the workbook on that
  date. This is evidence of retailer activity used as a coverage assumption.

Preserve observed eligible units for reconciliation on any date, including
partial boundary days. Within a SKU's span, a covered day with no eligible
sale for that SKU receives zero units under this assumption. Days with no
retailer activity and partial boundary days have `is_covered = false`.
Keep their calendar positions and withhold their values as demand
observations. A replay must preserve elapsed calendar time across gaps.
Do not create calendar rows outside the span or produce a sales series for a
SKU with no eligible sale. Retailer activity cannot establish that any
individual SKU was in stock, including on days assigned zero sales.

| Example | Stored result |
| --- | --- |
| A SKU sells 4 paid units on a covered day | `units_sold = 4`, `is_covered = true` |
| A different SKU sells on an interior day within the selected SKU's span | If the selected SKU has no eligible sales that day, store zero and mark the day covered |
| No SKU has an eligible sale on an interior day within the span | Store zero and mark the day unavailable |
| A SKU sells 3 eligible units on the workbook's last day | Preserve 3 units and mark the day unavailable for replay |
| A day precedes the SKU's first eligible sale | No calendar row |

## Reconciliation before publication

- Reconcile the 1,067,371 workbook rows to 22,523 overlap copies and 1,044,848
  retained rows. Count retained rows by disposition and reason. Reconcile
  signed quantities by disposition and report unparseable quantities
  separately. Keep row-level quarantine and provenance local.
- Sum gross eligible units separately from cancellation units. Independently
  compare the gross totals from retained lines, daily aggregates, and serving
  by SKU and date, including observed units on unavailable boundary days.
  Require unique release, SKU, and date keys and nonnegative serving counts.
- Report covered observed SKU-days, covered zero-filled SKU-days, and
  unavailable SKU-days. Verify that generated calendar rows contribute zero
  units and that a covered zero and an unavailable zero remain distinguishable
  through the serving schema.
- Verify the same business rows on repeat imports. Recheck these rules with
  the input and contract revisions recorded in the manifest before activating
  a candidate release.

[uci]: https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii
