# ADR-016: Editing Records from the MCP and Change History

## Status

Accepted

## Date

2026-12-05

## Context

The AI assistant could create records but not fix them: a dividend recorded with the wrong withholding, an interest without its average balance or a note on the wrong balance snapshot had to be corrected by the user in the app. Editing through an assistant needs safeguards: the user must see exactly what changes before it is saved, an edit of an operation can change the cost and realized P&L of a position, and mistakes (by the user or the assistant) must be traceable. Deleting stays out of the assistant's reach.

## Decision

### Edit tools in two steps

- `fintrack_update_transaction`, `_dividend`, `_interest`, `_other_income`, `_account_snapshot`, `_payroll`, `_rental_expense`: one record per call, partial update (only the fields given; `""` clears a field that can be empty).
- `apply=false` (default) reads the record and returns `changes` (`{field: {current, new}}`, numbers compared as numbers) and warnings, saving nothing. `apply=true` PATCHes only the changed fields and returns the record `before` and `after`. The server instructions require showing every change as current → new and a clear confirmation before `apply=true`.
- Net amounts are never recalculated (broker and payslip figures are authoritative): when gross, withholdings or commission no longer add up to the net, a warning asks for the real figure.
- No delete tool and no soft delete: deletions stay in the app (where they are logged, see below).

### Position preview of an operation

`POST /api/transactions/{id}/preview-update/` validates the partial update with the normal serializer, saves it inside `atomic()` and always rolls it back. It returns, for the asset (and the new asset if it changes), quantity, cost, average cost and realized P&L before and after with the portfolio method and, when different, the fiscal method, the sales whose result changes and warnings for sales that would exceed the shares held. It calls `serializer.save()` directly, so it never invalidates caches nor writes a change record. A WRITE token is needed (it is a POST), as for any edit.

### Snapshots

Saving a snapshot already sets the account's balance to its latest snapshot; the view also re-syncs it after an edit, and re-syncs the old account when a snapshot moves to another one. The MCP reads monthly savings before and after applying and returns `savings_changes` (months whose cash, real savings or estimated spending change, with the difference) plus the account balance before and after.

### Change history

- `core.ChangeRecord` (owner, model label, object id, UPDATE/DELETE, source WEB/MCP, token name, `changed_at`, `changes`): an update stores `{field: [before, after]}`; a deletion the whole record, so it can be recreated by hand.
- Written by `OwnedByUserMixin` for viewsets with `change_history = True` (the seven models above), whatever the client — web or token. Overwriting a snapshot through `update_or_create` (balances form, `bulk-snapshot`) and the payroll bulk delete log too. Backup restores do not.
- Read only through `GET /api/change-history/` and the MCP tool `fintrack_list_changes`; no screen in the app (decided with the user).
- Retention: `CHANGE_HISTORY_RETENTION_DAYS` (environment, default 1825 = 5 years, 0 keeps everything), purged by a daily Celery task and by `manage.py purge_change_history [--days N]`.
- Part of the JSON backup (`change_history`) and of the import wipe.

### Token rule fixed

`POST /api/payrolls/bulk-delete/` let a WRITE token delete payslips, breaking "tokens never delete". `ApiTokenAuthentication` now also refuses POST delete actions (`delete_actions`).

## Consequences

- The assistant can fix figures with the user watching each change, and every change is traceable for five years.
- The preview replays the user's whole portfolio twice per method; acceptable for a personal tracker.
- New financial viewsets must set `change_history = True` to be logged.
