# ADR-015: Savings Rows Are Closed Months

## Status

Accepted

## Date

2026-12-05

## Context

`monthly_savings` labelled each row with the month of the balance photo that ends it. Users take the photo after payday, at the start of the month, so the 1 December photo (which measures November: November's payslip, November's spending) showed up as "December". Income and cash were already measured over the same span (ADR-011), so the figures were right but read one month late: a December that had not finished looked closed, the year totals ran from December to November, and notes about a November trip appeared under December.

Payslips also arrive later than the money: the salary is in the account on the 1st, the PDF a few weeks after. Until it is recorded the month has its savings (from the photos) but an income short by a whole net payslip, so its estimated spending came out far too low or negative.

## Decision

- **The row is the month its photo closes** (`closed_month` in `reports/services.py`): a photo taken on the 1st–10th (`CLOSING_PHOTO_LAST_DAY`, a constant rather than a setting) closes the previous month; a later one closes its own month. When several photos close the same month, the last one wins. Cash, money invested and income keep being measured between consecutive photos, so only the label changes; `snapshot_date` says which photo closed the row and notes go to the month their photo closes.
- **`months_covered`**: months since the previous row (>1 when a photo was skipped). The average per month in the stats divides by months, not rows.
- **`payroll_status`**: compares the row's regular (MONTHLY) payslips with the months covered, once the previous row had one. Savings stay as computed in every case.
  - `PENDING` while the closing photo is at most `PAYSLIP_GRACE_DAYS` (45) old: most likely the PDF has not arrived. `estimated_spending` is `null` and `provisional_spending` shows the spending as if the last regular net had been paid again, labelled as provisional and kept out of averages and totals (`annual_savings` sets `spending_incomplete`).
  - `NOT_RECORDED` afterwards: the month is taken as one without salary (unemployment) and the spending is computed with the income there is, labelled so that a forgotten payslip still stands out. Everything is recomputed on each request, so recording a payslip late fixes the month.
  - A per-month "no salary" switch was rejected (one more thing to remember and store); so was hiding the spending for good, which would block months of unemployment forever.
- **`open_month`**: the month after the last closed one, if it has started; it has no row and no figures until its photo exists.
- `annual_savings` groups the same closed months: 2026 = January–December 2026, closed by the early-January 2027 photo; `months_count` counts months covered. The year's patrimony is read at the month of the closing photo.

## Consequences

- Row labels move one month earlier for users who photograph at the start of the month, and the yearly totals shift accordingly (a year now ends with December). Nothing is stored differently; no migration.
- A month with a late payslip shows "payslip missing" and a provisional figure instead of a misleading spending, and fills in once the payslip is recorded; months without salary get their real spending after 45 days.
- A photo taken between the 11th and the end of the month closes that month; users who photograph mid-month see their rows labelled by that month, as before.
