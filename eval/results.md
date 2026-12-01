## Accuracy per field

| field | correct |
|---|---|
| supplier_name | 10 / 10 |
| invoice_number | 10 / 10 |
| invoice_date | 10 / 10 |
| currency | 10 / 10 |
| total | 10 / 10 |
| tax_amount | 10 / 10 |
| line_items | 10 / 10 |
| status | 10 / 10 |

## Mismatches

None.

## Rejected invoices

- invoice_04.txt: Line items plus tax (4439.00) do not add up to the stated total (4539.00).
- invoice_07.txt: Invoice date is not a valid date.
- invoice_09.txt: Required field missing: invoice number.

## Cost per document (list-price equivalent, USD)

| file | input | output | cost |
|---|---|---|---|
| invoice_01.txt | 481 | 268 | $0.000522 |
| invoice_02.txt | 452 | 257 | $0.000499 |
| invoice_03.txt | 479 | 281 | $0.000541 |
| invoice_04.txt | 456 | 213 | $0.000434 |
| invoice_05.txt | 448 | 253 | $0.000491 |
| invoice_06.txt | 446 | 303 | $0.000566 |
| invoice_07.txt | 450 | 197 | $0.000408 |
| invoice_08.txt | 378 | 152 | $0.000323 |
| invoice_09.txt | 419 | 196 | $0.000399 |
| invoice_10.txt | 469 | 258 | $0.000504 |
| **average** | | | **$0.000469** |
| **total** | | | **$0.004687** |
