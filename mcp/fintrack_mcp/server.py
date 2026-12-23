"""Fintrack MCP server: lets an AI assistant review and add records in a self-hosted Fintrack.

Runs locally over stdio and talks to the Fintrack REST API with a personal
access token (Fintrack → Settings → AI access). What the assistant may do is
bounded by the token: READ tokens only read; WRITE tokens can also create
records. No token can delete data or touch account settings.
"""

from __future__ import annotations

import logging
import os
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from .client import FintrackClient, FintrackError
from .insights import investment_flows, other_income_totals, payroll_summary

INSTRUCTIONS = """\
Fintrack is the user's personal finance tracker: investments (stocks, ETFs, funds, crypto), cash accounts,
dividends, interests, payslips, savings goals and real estate. Amounts are money in the asset's or account's
currency (check fintrack_get_settings for the base currency); quantities are shares.

Where to look:
- Investments now: fintrack_get_portfolio (positions, cost, value, unrealized P&L, weight; realized sales on request).
  How a position was built: fintrack_get_position_history. Money put in per month / asset / type:
  fintrack_get_investment_flows (e.g. "how much did I invest in the S&P 500" → group_by="asset", search="S&P").
  Before selling: fintrack_simulate_sale (lots out, gain to declare, Spanish tax estimate, two-month rule);
  offsetting this year's gains with losses: fintrack_get_loss_harvesting.
  How well it did: fintrack_get_returns (annualized money-weighted return of the portfolio and each asset, and the
  same money in an index ETF — "would an index fund have done better?"). History missing before the first
  snapshot: fintrack_preview_history_rebuild, then fintrack_rebuild_history once the user agrees.
- Income: fintrack_get_payroll_summary (per year: gross, net, social security, effective IRPF, bonus and its share
  of the fixed salary) and fintrack_list_payrolls for single payslips. Payroll types: MONTHLY (regular salary),
  BONUS (pagas extra, variable, incentives), ATRASOS (back pay / regularizations), OTHER (settlements, severance).
  Dividends: fintrack_list_dividends; interests: fintrack_list_interests; tax view: fintrack_get_year_summary and
  fintrack_get_tax_declaration. Money received outside payslips (rent, freelance, side jobs, gifts):
  fintrack_list_other_income.
- Savings: fintrack_get_monthly_savings / fintrack_get_annual_savings. Real savings = change in cash + money newly
  invested (investment cost delta), so investing does not count as spending. Each month/year also carries its income
  (net payslips, other income, net dividends and interests) and estimated_spending = income − real savings.
  Each row is the month its balance photo closes (a photo on the 1st–10th closes the previous month). A month
  with payroll_status PENDING has no spending yet (only a provisional_spending assuming the last net); after 45
  days a month without payslip is NOT_RECORDED and computed with the income there is.
  Before saying savings "don't add up" with the salary, add other income. Goals: fintrack_list_savings_goals.
- Accounts and balance history: fintrack_list_accounts, fintrack_list_account_snapshots. Net worth over time:
  fintrack_get_net_worth_evolution. Real estate and mortgages: fintrack_list_properties. Renting out a property
  (Spain): fintrack_get_rental_summary gives leases, rent, expenses, the taxable net rent and an income-tax estimate
  up to today and projected to year end; record rent with fintrack_record_rent_payment and costs with
  fintrack_create_rental_expense.

Rules:
- Positions, costs and P&L come from Fintrack's own FIFO/LIFO/WAC engine with stock splits applied: report them as
  given rather than recomputing.
- Assets and accounts can be referenced by ticker, name or id.
- Write tools create real records. Always show the user exactly what you are about to record and get their
  confirmation first. Nothing can be deleted through this server: deletions are done by the user in the app.
- Editing (fintrack_update_transaction, _dividend, _interest, _other_income, _account_snapshot, _payroll,
  _rental_expense) always takes two steps. First call it with apply=false (the default): nothing is saved. Show the
  user every change as "current value → new value" (plus the position impact and warnings it returns) and ask for
  confirmation. Only after a clear yes call it again with the same values and apply=true. One record per call; never
  apply edits the user has not seen. Every edit and deletion (app or token) is kept in fintrack_list_changes.
- Net amounts are never recalculated when editing: if gross, withholding or commission change, ask the user for the
  net from the broker or payslip instead of computing it.
- Figures come from the user's broker or bank statements: record them as given and never fill a missing figure with
  an estimate. When one is missing, ask the user.
- fintrack_create_dividend, fintrack_create_interest and fintrack_create_other_income do not create a record that
  looks like one already there (same asset and payment date; same account and an overlapping period; same
  description, type and month). They return it as `duplicate_of` instead: show it to the user, and only if they say
  it is a different record call again with allow_duplicate=true.
- Interests: from the broker's interest report take the period, gross, withholding and net, and ask the user for the
  average balance of the period (`balance`); Fintrack uses it to show the rate earned. Never derive it from the
  interest rate (Trade Republic's monthly interest also includes the money-market fund's dividend, whose yield the
  report does not give) nor from balance snapshots. If the user does not know it, record the interest without it;
  the response lists the account's snapshots in the period only as a reference for the user.
- New assets (fintrack_create_asset) need the Yahoo Finance ticker for automatic prices (e.g. APC.F Frankfurt,
  VWCE.DE Xetra); check it with the user. fintrack_update_asset changes only the fields given.
- "These are my balances today / on the 1st": fintrack_record_account_balances saves one snapshot per account on that
  date (replacing one already there; its note is kept unless a new one is given, "" clears it) and returns the
  previous balance of each so you can show the change.
- Dividend drafts are suggestions detected from Yahoo Finance: the ex-dividend date is not the payment date and
  amounts are in the quote currency, so ask the user for the figures from their broker before accepting one.
- For opinions or recommendations you need the user's profile (horizon, risk tolerance, goals, emergency fund,
  preferences): use the one saved from earlier sessions if your client keeps memory, and ask only for what is
  missing. Never ask for figures Fintrack has (salary, savings, balances). This is analysis of the user's own data,
  not regulated advice.
"""

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
# Overwrites existing values (asset fields, the snapshot of the same account and date) but never deletes a record
EDIT = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False)

SPLIT_PAYMENT_WINDOW_DAYS = 120

UUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
DEFAULT_LIMIT = 50
MAX_LIMIT = 200

Limit = Annotated[int, Field(ge=1, le=MAX_LIMIT, description="Items per page (1-200).")]
Page = Annotated[int, Field(ge=1, description="Page number, starting at 1.")]
DateStr = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Date as YYYY-MM-DD.")]
Money = Annotated[str, Field(description='Decimal amount as a string, e.g. "12.50".')]
AssetRef = Annotated[str, Field(description="Asset ticker (e.g. AAPL, BY6.F), name or id.")]
AccountRef = Annotated[str, Field(description="Account name or id.")]
AssetType = Literal["STOCK", "ETF", "FUND", "CRYPTO"]
PriceMode = Literal["AUTO", "MANUAL"]
OtherIncomeCategory = Literal["RENTAL", "SELF_EMPLOYMENT", "SIDE_JOB", "GIFT", "OTHER"]
RentalExpenseCategory = Literal[
    "TAXES", "COMMUNITY", "INSURANCE", "REPAIRS", "FINANCING", "UTILITIES", "SERVICES", "IMPROVEMENT", "OTHER"
]
PropertyRef = Annotated[str, Field(description="Property name or id.")]
AllowDuplicate = Annotated[
    bool,
    Field(
        description="Create it even if a similar record exists. Only after the user confirms that the existing one "
        "(returned as duplicate_of) is a different record."
    ),
]
Country = Annotated[str | None, Field(description="ISO 3166-1 alpha-2 code, e.g. US, ES, IE.")]


class AccountBalance(BaseModel):
    account: AccountRef
    balance: Money
    note: str | None = Field(
        default=None, description='Note; omit to keep the one already on that date, "" removes it.'
    )


def _country(value: str | None, field: str) -> str | None:
    value = (value or "").strip().upper()
    if value and not re.fullmatch(r"[A-Z]{2}", value):
        raise ToolError(f'"{field}" must be a two-letter country code such as US or ES, got {value!r}.')
    return value or None


def _decimal(value: str | None, field: str) -> str | None:
    if value is None or value == "":
        return None
    try:
        number = Decimal(str(value).replace(",", "."))
    except InvalidOperation as exc:
        raise ToolError(f'"{field}" must be a number, got {value!r}.') from exc
    if not number.is_finite():
        raise ToolError(f'"{field}" must be a number, got {value!r}.')
    return format(number, "f")  # plain notation: 0.00000001, never 1E-8


QTY_DECIMALS = 8  # Fintrack stores quantities with up to 8 decimals (1 satoshi = 0.00000001 BTC)


def _quantity(value: str | None, field: str) -> str | None:
    """Like _decimal, but refuses more decimals than Fintrack stores instead of letting it round."""
    result = _decimal(value, field)
    if result is None:
        return None
    number = Decimal(result).normalize()  # "0.50000000000" is 0.5: trailing zeros are not decimals
    if -number.as_tuple().exponent > QTY_DECIMALS:
        raise ToolError(f'"{field}" has more than {QTY_DECIMALS} decimals ({value!r}); Fintrack stores up to 8.')
    return format(number, "f")


def _today() -> str:
    return date.today().isoformat()


def _days_between(start: str, end: str) -> int:
    return (date.fromisoformat(end[:10]) - date.fromisoformat(start[:10])).days


def _duplicate(existing: dict[str, Any], why: str) -> dict[str, Any]:
    """Answer of a create tool that did not create anything because a matching record is already there."""
    return {
        "created": False,
        "duplicate_of": existing,
        "message": f"Not created: {why}. Show it to the user; if it is a different record, call again with "
        "allow_duplicate=true.",
    }


def _month_range(day: str) -> tuple[str, str]:
    d = date.fromisoformat(day)
    first = d.replace(day=1)
    nxt = (first + timedelta(days=32)).replace(day=1)
    return first.isoformat(), (nxt - timedelta(days=1)).isoformat()


def _page(data: Any, page: int, limit: int) -> dict[str, Any]:
    """Normalise a DRF page into the MCP pagination shape."""
    if isinstance(data, list):
        return {"total": len(data), "page": 1, "has_more": False, "items": data}
    return {
        "total": data.get("count"),
        "page": page,
        "page_size": limit,
        "has_more": bool(data.get("next")),
        "items": data.get("results", []),
    }


# ------------------------------------------------------------------ editing helpers

Apply = Annotated[
    bool,
    Field(
        description="false (default): only preview — returns each field's current and new value and saves nothing. "
        "true: save it, only after showing the preview to the user and getting their confirmation."
    ),
]
RecordId = Annotated[str, Field(pattern=r"^[0-9a-fA-F-]{36}$", description="Id of the record (from the list tools).")]
Edit = Annotated[str | None, Field(description="New value; omit to keep it.")]
EditClearable = Annotated[str | None, Field(description='New value; omit to keep it, "" clears it.')]
EditQuantity = Annotated[
    str | None, Field(description='New quantity, up to 8 decimals (e.g. "0.0124615"); omit to keep it.')
]
EditDate = Annotated[str | None, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="New date, YYYY-MM-DD.")]

CHANGE_MODELS = {
    "transaction": "transactions.Transaction",
    "dividend": "transactions.Dividend",
    "interest": "transactions.Interest",
    "other_income": "transactions.OtherIncome",
    "account_snapshot": "assets.AccountSnapshot",
    "payroll": "payroll.Payroll",
    "rental_expense": "realestate.RentalExpense",
}
RecordType = Literal[
    "transaction", "dividend", "interest", "other_income", "account_snapshot", "payroll", "rental_expense"
]


def _same(current: Any, new: Any) -> bool:
    """Equal values, comparing numbers as numbers ("8.5" == "8.50")."""
    if current is None or new is None:
        return current == new
    try:
        return Decimal(str(current)) == Decimal(str(new))
    except InvalidOperation:
        return str(current) == str(new)


def _money_edit(proposed: dict[str, Any], field: str, value: str | None, clearable: bool = False) -> None:
    """Add a numeric field to the change: omitted keeps it, "" clears it (only where it can be empty)."""
    if value is None:
        return
    if value.strip() == "":
        if not clearable:
            raise ToolError(f'"{field}" cannot be empty.')
        proposed[field] = None
        return
    proposed[field] = _decimal(value, field)


def _text_edit(proposed: dict[str, Any], field: str, value: str | None, required: bool = False) -> None:
    if value is None:
        return
    if required and not value.strip():
        raise ToolError(f'"{field}" cannot be empty.')
    proposed[field] = value.strip()


def _net_warning(record: dict[str, Any], deductions: tuple[str, ...], label: str) -> list[str]:
    """Net is never recalculated: warn when it no longer equals gross minus the deductions."""
    try:
        expected = Decimal(str(record["gross"])) - sum(
            (Decimal(str(record.get(f) or 0)) for f in deductions), Decimal("0")
        )
        net = Decimal(str(record["net"]))
    except (InvalidOperation, KeyError, TypeError):
        return []
    if expected != net:
        return [
            f"{label}: net {net} is not gross − {' − '.join(deductions)} = {expected}. Net is never recalculated; "
            "check it with the user (the broker's or payslip figure is the right one)."
        ]
    return []


def _savings_changes(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Monthly-savings rows whose cash, real savings or estimated spending differ after an edit."""
    old = {m["month"]: m for m in before}
    out = []
    for month in sorted({m["month"] for m in before} | {m["month"] for m in after}):
        b, a = old.get(month), next((m for m in after if m["month"] == month), None)
        row: dict[str, Any] = {"month": month}
        for field in ("cash_end", "real_savings", "estimated_spending"):
            vb, va = (b or {}).get(field), (a or {}).get(field)
            if not _same(vb, va):
                delta = None
                if vb is not None and va is not None:
                    delta = str(Decimal(str(va)) - Decimal(str(vb)))
                row[field] = {"before": vb, "after": va, "change": delta}
        if len(row) > 1:
            out.append(row)
    return out


def create_server(client: FintrackClient) -> MCPServer:
    mcp = MCPServer("fintrack_mcp", instructions=INSTRUCTIONS)

    async def call(method: str, path: str, **kwargs: Any) -> Any:
        try:
            return await getattr(client, method)(path, **kwargs)
        except FintrackError as exc:
            raise ToolError(str(exc)) from exc

    async def resolve_asset(ref: str) -> dict[str, Any]:
        ref = ref.strip()
        if UUID_RE.match(ref):
            return await call("get", f"assets/{ref}/")
        data = await call("get", "assets/", params={"search": ref, "page_size": MAX_LIMIT})
        rows = data["results"] if isinstance(data, dict) else data
        low = ref.lower()
        for key in ("ticker", "name"):
            exact = [a for a in rows if (a.get(key) or "").lower() == low]
            if len(exact) == 1:
                return exact[0]
        if len(rows) == 1:
            return rows[0]
        if not rows:
            raise ToolError(f'No asset matches "{ref}". Use fintrack_list_assets to see the available ones.')
        options = ", ".join(f"{a['name']} ({a.get('ticker') or 'no ticker'})" for a in rows[:10])
        raise ToolError(f'"{ref}" matches several assets: {options}. Use the exact ticker or the id.')

    async def fetch_all(path: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Every row of a paginated list endpoint."""
        rows: list[dict[str, Any]] = []
        page = 1
        while True:
            data = await call("get", path, params={**(params or {}), "page": page, "page_size": 1000})
            if isinstance(data, list):
                return data
            rows.extend(data.get("results", []))
            if not data.get("next"):
                return rows
            page += 1

    async def list_accounts() -> list[dict[str, Any]]:
        data = await call("get", "accounts/", params={"page_size": MAX_LIMIT})
        return data["results"] if isinstance(data, dict) else data

    def match_account(rows: list[dict[str, Any]], ref: str) -> dict[str, Any]:
        ref = ref.strip()
        matches = [a for a in rows if a["id"] == ref or a["name"].lower() == ref.lower()]
        if not matches:
            matches = [a for a in rows if ref.lower() in a["name"].lower()]
        if len(matches) == 1:
            return matches[0]
        names = ", ".join(a["name"] for a in rows)
        if not matches:
            raise ToolError(f'No account matches "{ref}". Accounts: {names}.')
        raise ToolError(f'"{ref}" matches several accounts. Accounts: {names}.')

    async def resolve_account(ref: str) -> dict[str, Any]:
        return match_account(await list_accounts(), ref)

    async def set_manual_price(asset: dict[str, Any], price: str) -> dict[str, Any]:
        return await call("post", f"assets/{asset['id']}/set-price/", json={"price": _decimal(price, "price")})

    # ------------------------------------------------------------------ read

    @mcp.tool(annotations=READ)
    async def fintrack_get_portfolio(
        include_realized_sales: Annotated[bool, Field(description="Also return every realized sale.")] = False,
    ) -> dict[str, Any]:
        """Current portfolio: totals, open positions (quantity, cost, value, unrealized P&L, weight) and cash
        accounts. Optionally the realized sales with their gains."""
        data = await call("get", "portfolio/")
        if not include_realized_sales:
            data.pop("realized_sales", None)
        return data

    @mcp.tool(annotations=READ)
    async def fintrack_get_returns(
        benchmark: Annotated[
            Literal["msci_world", "sp500", "all_world", "none"],
            Field(description="Index to compare with (accumulating EUR ETF), or none."),
        ] = "msci_world",
    ) -> dict[str, Any]:
        """Annualized money-weighted return (XIRR) of the whole portfolio and of every asset ever held (closed ones
        too), with money put in, money taken out (sales, net dividends), value today and total gain. `reliable` is
        false for less than a year of history (annualizing a few months exaggerates). The benchmark replays the same
        buys and sales in an index ETF on the same days; compare its xirr_pct and total_gain with the portfolio's.
        benchmark.series has both over time (weekly up to two years, then month ends): contributed (money in minus
        sales), portfolio (snapshot value + dividends collected, null before the first snapshot) and benchmark."""
        return await call("get", "portfolio/returns/", params={"benchmark": benchmark})

    @mcp.tool(annotations=READ)
    async def fintrack_preview_history_rebuild() -> dict[str, Any]:
        """What rebuilding the portfolio history would add (writes nothing). Fintrack only has daily portfolio
        snapshots from the day it started taking them; the rebuild fills the earlier trading days (and gaps) from
        the operations and Yahoo closes: days to add, first/last date, the lowest unrealized % among them, which
        assets have no Yahoo history (valued at their last operation price) and whether the retention purge would
        delete them. Use it when the equity chart or the index comparison starts later than the first purchase."""
        return await call("get", "portfolio/rebuild-history/")

    @mcp.tool(annotations=READ)
    async def fintrack_simulate_sale(
        asset: AssetRef,
        quantity: Annotated[
            str, Field(description="Shares to sell, up to 8 decimals, e.g. '10', '2.5' or '0.0124615'.")
        ],
        price: Annotated[str | None, Field(description="Sale price per share; default the current price.")] = None,
        commission: Annotated[str | None, Field(description="Sale commission in the asset's currency.")] = None,
    ) -> dict[str, Any]:
        """What-if sale (records nothing): which lots would go out with the user's fiscal cost method (FIFO by
        default, mandatory in Spain), proceeds, cost and the gain to declare. For Spain, `tax` estimates the extra
        income tax this sale adds to the year (savings scale, counting this year's realized gains, dividends and
        interests; ignores losses carried over) and flags the two-month rule when the sale is a loss."""
        a = await resolve_asset(asset)
        params = {"asset_id": a["id"], "quantity": _quantity(quantity, "quantity")}
        if price is not None:
            params["price"] = _decimal(price, "price")
        if commission is not None:
            params["commission"] = _decimal(commission, "commission")
        return await call("get", "portfolio/simulate-sale/", params=params)

    @mcp.tool(annotations=READ)
    async def fintrack_get_loss_harvesting(
        assets: Annotated[
            list[str] | None,
            Field(description="Assets (ticker or name) to evaluate selling together; omit to only list candidates."),
        ] = None,
    ) -> dict[str, Any]:
        """Tax-loss harvesting this year (records nothing): positions that would be sold at a loss today (whole
        position, current price, fiscal cost method). For Spain, each one's tax saving, the most the year can give
        (`max_saving`) and, for the given assets together, the saving and where the loss goes (this year's gains,
        up to 25 % of dividends and interests, rest carried forward 4 years) plus the two-month rule per asset.
        A loss never lowers the tax on salary."""
        params = {}
        if assets:
            ids = [(await resolve_asset(ref))["id"] for ref in assets]
            params["selected"] = ",".join(ids)
        return await call("get", "portfolio/loss-harvesting/", params=params)

    @mcp.tool(annotations=READ)
    async def fintrack_list_assets(
        search: Annotated[str | None, Field(description="Filter by name or ticker.")] = None,
        limit: Limit = DEFAULT_LIMIT,
        page: Page = 1,
    ) -> dict[str, Any]:
        """List assets (stocks, ETFs, funds, crypto) with ticker, type, currency, current price and countries."""
        data = await call("get", "assets/", params={"search": search, "page": page, "page_size": limit})
        return _page(data, page, limit)

    @mcp.tool(annotations=READ)
    async def fintrack_list_accounts() -> dict[str, Any]:
        """List accounts (brokers, checking, savings, deposits) with type, currency and balance."""
        data = await call("get", "accounts/", params={"page_size": MAX_LIMIT})
        return _page(data, 1, MAX_LIMIT)

    @mcp.tool(annotations=READ)
    async def fintrack_get_position_history(asset: AssetRef) -> dict[str, Any]:
        """Every operation and stock split of one asset in date order, with the shares held after each step.
        Use it to explain how the current quantity was reached or to reconcile with the broker."""
        a = await resolve_asset(asset)
        history = await call("get", f"assets/{a['id']}/position-history/")
        return {"asset": {"id": a["id"], "name": a["name"], "ticker": a.get("ticker")}, **history}

    @mcp.tool(annotations=READ)
    async def fintrack_list_transactions(
        search: Annotated[str | None, Field(description="Filter by asset name or ticker.")] = None,
        type: Annotated[Literal["BUY", "SELL", "GIFT"] | None, Field(description="Operation type.")] = None,
        from_date: Annotated[str | None, Field(description="From date, YYYY-MM-DD.")] = None,
        to_date: Annotated[str | None, Field(description="To date, YYYY-MM-DD.")] = None,
        account: Annotated[str | None, Field(description="Account name or id.")] = None,
        limit: Limit = DEFAULT_LIMIT,
        page: Page = 1,
    ) -> dict[str, Any]:
        """List buy/sell/gift operations, newest first. Each one includes split_factor: shares today =
        quantity × split_factor when later splits apply."""
        account_id = (await resolve_account(account))["id"] if account else None
        params = {
            "search": search,
            "type": type,
            "from_date": from_date,
            "to_date": to_date,
            "account_id": account_id,
            "page": page,
            "page_size": limit,
        }
        return _page(await call("get", "transactions/", params=params), page, limit)

    @mcp.tool(annotations=READ)
    async def fintrack_list_dividends(
        year: Annotated[int | None, Field(description="Payment year.")] = None,
        search: Annotated[str | None, Field(description="Filter by asset name or ticker.")] = None,
        limit: Limit = DEFAULT_LIMIT,
        page: Page = 1,
    ) -> dict[str, Any]:
        """List recorded dividends, newest first: date, asset, shares, gross, withholding at source (tax), domestic
        retention (domestic_tax, e.g. the Spanish 19 %), net and rate (tax over gross)."""
        params = {"year": year, "search": search, "page": page, "page_size": limit}
        return _page(await call("get", "dividends/", params=params), page, limit)

    @mcp.tool(annotations=READ)
    async def fintrack_list_interests(
        year: Annotated[int | None, Field(description="Year of the period end.")] = None,
        search: Annotated[str | None, Field(description="Filter by account name.")] = None,
        limit: Limit = DEFAULT_LIMIT,
        page: Page = 1,
    ) -> dict[str, Any]:
        """List interest income from accounts: period, gross, withholding and net."""
        params = {"year": year, "search": search, "page": page, "page_size": limit}
        return _page(await call("get", "interests/", params=params), page, limit)

    @mcp.tool(annotations=READ)
    async def fintrack_list_other_income(
        year: Annotated[int | None, Field(description="Year of the income date.")] = None,
        category: Annotated[OtherIncomeCategory | None, Field(description="Only this type.")] = None,
        search: Annotated[str | None, Field(description="Text in the description or notes.")] = None,
    ) -> dict[str, Any]:
        """Money received outside payslips, dividends and interests: rent, self-employment, side jobs, gifts or
        other. Each row has date, type, description, amount received and account. Returns the rows plus totals per
        type and per month. It is real money for savings and spending, not a tax figure (the tax views ignore it)."""
        rows = await fetch_all("other-incomes/", {"year": year, "category": category, "search": search})
        return {"items": rows, **other_income_totals(rows)}

    @mcp.tool(annotations=READ)
    async def fintrack_get_year_summary() -> dict[str, Any]:
        """Year-by-year fiscal summary: dividends, interests, realized gains and payroll totals.

        payroll_gross here is the taxable base (base IRPF when the payslip has it, otherwise gross), so it can differ
        from the gross in fintrack_get_payroll_summary."""
        return {"years": await call("get", "reports/year-summary/")}

    @mcp.tool(annotations=READ)
    async def fintrack_get_net_worth_evolution() -> dict[str, Any]:
        """Monthly net worth split into cash and investments. Cash comes from account balance snapshots (months
        before the first snapshot show 0 cash, not a real zero) minus the money moved into investments after the
        month's photo, so a purchase is never counted as cash and investment at once; cash_snapshot is the raw
        photo. The current month values investments today."""
        return {"months": await call("get", "reports/patrimonio-evolution/")}

    @mcp.tool(annotations=READ)
    async def fintrack_get_invested_capital_evolution() -> dict[str, Any]:
        """Money invested (cost of the open positions, user's cost method) at the end of every month from the first
        operation to today. delta is the change in the month: buys add their cost, sales remove the cost of the lots
        sold; bought and sold split it (delta = bought - sold), so a sale shows even in a month with larger buys.
        market_value is what those positions were worth that month (its last portfolio snapshot, today for the
        current month; null before the history starts): market_value - cost is the gain or loss on the money
        invested then. The last month equals the portfolio's total_cost."""
        return {"months": await call("get", "reports/investment-cost-evolution/")}

    @mcp.tool(annotations=READ)
    async def fintrack_get_tax_declaration(year: Annotated[int, Field(description="Fiscal year.")]) -> dict[str, Any]:
        """Tax-declaration helper for the user's fiscal country (Spain: Renta Web boxes for employment income,
        interests, dividends, double-taxation deduction and capital gains)."""
        return await call("get", "reports/tax-declaration/", params={"year": year})

    @mcp.tool(annotations=READ)
    async def fintrack_list_pending_reviews() -> dict[str, Any]:
        """Items waiting for the user's decision: dividend drafts detected from Yahoo that are due (paid already or
        payment date unknown) and detected stock splits. upcoming_dividends are announced dividends not paid yet
        (pay_date ahead): what is coming and when, to review once paid."""
        params = {"status": "PENDING", "page_size": MAX_LIMIT}
        drafts = await call("get", "dividend-suggestions/", params={**params, "timing": "due"})
        upcoming = await call("get", "dividend-suggestions/", params={**params, "timing": "upcoming"})
        splits = await call("get", "splits/", params={"status": "PENDING", "page_size": MAX_LIMIT})
        return {
            "dividend_drafts": _page(drafts, 1, MAX_LIMIT)["items"],
            "upcoming_dividends": _page(upcoming, 1, MAX_LIMIT)["items"],
            "splits": _page(splits, 1, MAX_LIMIT)["items"],
        }

    @mcp.tool(annotations=READ)
    async def fintrack_check_dividend_shares(
        asset: Annotated[str | None, Field(description="Limit to one asset (ticker, name or id).")] = None,
    ) -> dict[str, Any]:
        """Find dividends whose recorded share count differs from the shares the operations give on that date.
        A mismatch usually means a missing or wrong operation (e.g. a gift or fractional buy never recorded).
        Dividends paid shortly after a split on the pre-split shares are listed apart as explained_by_split."""
        params: dict[str, Any] = {"page_size": 1000}
        if asset:
            a = await resolve_asset(asset)
            params["asset_id"] = a["id"]
        dividends = _page(await call("get", "dividends/", params=params), 1, 1000)["items"]
        by_asset: dict[str, list[dict[str, Any]]] = {}
        for d in dividends:
            if d.get("shares"):
                by_asset.setdefault(d["asset"], []).append(d)

        mismatches, explained = [], []
        for asset_id, rows in by_asset.items():
            events = (await call("get", f"assets/{asset_id}/position-history/"))["events"]
            for d in rows:
                held = Decimal("0")
                before_splits: list[tuple[str, Decimal]] = []  # (split date, shares held just before it)
                for e in events:  # events are in date order
                    if e["date"] > d["date"]:
                        break
                    if e["kind"] == "SPLIT":
                        if e.get("status") == "APPLIED":
                            before_splits.append((e["date"], held))
                            held = Decimal(e["quantity_after"])
                    else:
                        held = Decimal(e["quantity_after"])
                shares = Decimal(d["shares"])
                if abs(shares - held) <= Decimal("0.0001"):
                    continue
                row = {
                    "asset": d.get("asset_name"),
                    "ticker": d.get("asset_ticker"),
                    "dividend_date": d["date"],
                    "dividend_shares": d["shares"],
                    "shares_from_operations": format(held, "f"),
                    "difference": format(shares - held, "f"),
                }
                # Recorded on the payment date, but entitlement was fixed at the ex-date, which can fall before a
                # split (e.g. BYD 2025: ex-date and 3:1 split on 10 June, paid on pre-split shares in July)
                split = next(
                    (
                        (sd, q)
                        for sd, q in reversed(before_splits)
                        if _days_between(sd, d["date"]) <= SPLIT_PAYMENT_WINDOW_DAYS
                        and abs(shares - q) <= Decimal("0.0001")
                    ),
                    None,
                )
                if split:
                    explained.append({**row, "reason": f"paid on the shares held before the split of {split[0]}"})
                else:
                    mismatches.append(row)
        mismatches.sort(key=lambda m: (m["asset"] or "", m["dividend_date"]))
        return {
            "checked_dividends": sum(len(r) for r in by_asset.values()),
            "mismatches": mismatches,
            "explained_by_split": explained,
        }

    @mcp.tool(annotations=READ)
    async def fintrack_get_settings() -> dict[str, Any]:
        """User settings: base currency, cost-basis methods (portfolio and fiscal), gift cost mode, rounding and
        fiscal country."""
        return await call("get", "settings/")

    @mcp.tool(annotations=READ)
    async def fintrack_list_payrolls(
        year: Annotated[int | None, Field(description="Year of the period end.")] = None,
        month: Annotated[int | None, Field(ge=1, le=12, description="Month of the period end.")] = None,
        payroll_type: Annotated[
            Literal["MONTHLY", "BONUS", "ATRASOS", "OTHER"] | None,
            Field(description="MONTHLY salary, BONUS (extra pays, variable), ATRASOS (back pay), OTHER."),
        ] = None,
        limit: Limit = DEFAULT_LIMIT,
        page: Page = 1,
    ) -> dict[str, Any]:
        """List payslips, newest first: period, type, employer, gross, social security, IRPF withheld and rate, net."""
        params = {
            "year": year,
            "month": month,
            "payroll_type": payroll_type,
            "page": page,
            "page_size": limit,
            "ordering": "-period_end",
        }
        return _page(await call("get", "payrolls/", params=params), page, limit)

    @mcp.tool(annotations=READ)
    async def fintrack_get_payroll_summary(
        from_year: Annotated[int | None, Field(description="First year to include.")] = None,
        to_year: Annotated[int | None, Field(description="Last year to include.")] = None,
    ) -> dict[str, Any]:
        """Income from payslips per year: gross, net, social security, IRPF withheld and effective rate, totals by
        type (MONTHLY / BONUS / ATRASOS / OTHER), bonus amount and bonus as % of the fixed monthly salary."""
        years = payroll_summary(await fetch_all("payrolls/"))
        years = [
            y
            for y in years
            if (from_year is None or y["year"] >= from_year) and (to_year is None or y["year"] <= to_year)
        ]
        return {"years": years}

    @mcp.tool(annotations=READ)
    async def fintrack_get_monthly_savings(
        from_month: Annotated[str | None, Field(pattern=r"^\d{4}-\d{2}$", description="First month, YYYY-MM.")] = None,
        to_month: Annotated[str | None, Field(pattern=r"^\d{4}-\d{2}$", description="Last month, YYYY-MM.")] = None,
    ) -> dict[str, Any]:
        """Savings per closed month. Each row's `month` is the month its balance photo CLOSES, not the photo's month:
        a photo taken on the 1st–10th closes the previous month (the 1 Dec photo → row 2026-11), a later one its own
        month; `snapshot_date` is that photo. A row has cash at the photo and its change, money newly invested up to
        that date (investment cost delta), real savings = cash change + invested, the income received since the
        previous row's photo (income_payroll = net payslips, income_other = other income, income_investment = net
        dividends and interests, income_total) and estimated_spending = income_total − real_savings (approximate).
        payroll_status: OK; PENDING = no regular payslip recorded yet and the photo is under 45 days old (the PDF
        usually arrives later): savings are right, estimated_spending is null and provisional_spending assumes the
        last monthly net was paid again — present it as provisional, never as the month's spending, and never add it
        to averages; NOT_RECORDED = still no payslip after 45 days (no salary that month, e.g. unemployment, or
        forgotten): estimated_spending is computed with the income there is — ask the user which it is.
        months_covered > 1 = photos were skipped and the row spans several months. open_month = the month still
        waiting for its photo (no figures yet). Notes (`comments`) belong to the month their photo closes.
        Includes stats (average per month, best and worst row)."""
        return await call("get", "reports/monthly-savings/", params={"from": from_month, "to": to_month})

    @mcp.tool(annotations=READ)
    async def fintrack_get_annual_savings() -> dict[str, Any]:
        """Savings per year over the same closed months (2026 = January–December 2026, closed by the photo of early
        January 2027; the current year only has the months closed so far, see months_count): total real savings,
        cash change, money invested, year-end balances, income (net payslips, other income, dividends and interests,
        total_income) and total_estimated_spending. spending_incomplete = some month's payslip is PENDING, so its
        spending is left out of the total."""
        return {"years": await call("get", "reports/annual-savings/")}

    @mcp.tool(annotations=READ)
    async def fintrack_get_investment_flows(
        group_by: Annotated[
            Literal["month", "asset", "type"], Field(description="Group by month, asset or asset type.")
        ] = "month",
        from_date: Annotated[str | None, Field(description="From date, YYYY-MM-DD.")] = None,
        to_date: Annotated[str | None, Field(description="To date, YYYY-MM-DD.")] = None,
        asset: Annotated[str | None, Field(description="Only this asset (ticker, name or id).")] = None,
        search: Annotated[
            str | None, Field(description='Only assets whose name or ticker contains this text, e.g. "S&P 500".')
        ] = None,
    ) -> dict[str, Any]:
        """Money invested over time: bought, sold and net invested per month, asset or asset type, with totals and
        the average monthly net investment. Answers "how much do I invest each month" or "how much have I put into
        the S&P 500" (search by name; check the matched assets in the result)."""
        params: dict[str, Any] = {"from_date": from_date, "to_date": to_date, "search": search}
        if asset:
            params["search"] = None
            asset_id = (await resolve_asset(asset))["id"]
        else:
            asset_id = None
        transactions = await fetch_all("transactions/", params)
        if asset_id:
            transactions = [t for t in transactions if t["asset"] == asset_id]
        assets = {a["id"]: a for a in await fetch_all("assets/")}
        return investment_flows(transactions, assets, group_by)

    @mcp.tool(annotations=READ)
    async def fintrack_list_account_snapshots(
        account: AccountRef,
        from_date: Annotated[str | None, Field(description="From date, YYYY-MM-DD.")] = None,
        to_date: Annotated[str | None, Field(description="To date, YYYY-MM-DD.")] = None,
    ) -> dict[str, Any]:
        """Balance history of one account (one row per recorded snapshot), newest first."""
        acc = await resolve_account(account)
        rows = await fetch_all("account-snapshots/", {"account": acc["id"], "ordering": "-date"})
        rows = [r for r in rows if (not from_date or r["date"] >= from_date) and (not to_date or r["date"] <= to_date)]
        return {"account": acc["name"], "snapshots": rows}

    @mcp.tool(annotations=READ)
    async def fintrack_list_savings_goals(
        include_projection: Annotated[bool, Field(description="Also project when each goal is reached.")] = True,
    ) -> dict[str, Any]:
        """Savings goals (target, deadline, what they are measured against) with conservative / average /
        optimistic projections of when they are reached."""
        goals = await fetch_all("savings-goals/")
        if include_projection:
            for g in goals:
                g["projection"] = await call("get", f"savings-goals/{g['id']}/projection/")
        return {"goals": goals}

    @mcp.tool(annotations=READ)
    async def fintrack_list_properties() -> dict[str, Any]:
        """Real estate: current value, purchase price, net equity and mortgage as of today.

        mortgage_status is NONE, ACTIVE or FINISHED (paid off, early amortizations included); use it or
        has_active_mortgage to know whether there is debt — has_mortgage only means mortgage data exists.
        outstanding_balance and current_monthly_payment are today's values; months_paid counts payments made (it
        stops when the mortgage ends) and months_elapsed the calendar months since the start; monthly_payment is
        the original payment; mortgage_end_date is when the last payment falls (or fell); extra_amortizations is the
        sum of early repayments."""
        return {"properties": await fetch_all("properties/")}

    async def resolve_property(ref: str) -> dict[str, Any]:
        ref = ref.strip()
        rows = await fetch_all("properties/")
        matches = [p for p in rows if p["id"] == ref or p["name"].lower() == ref.lower()]
        if not matches:
            matches = [p for p in rows if ref.lower() in p["name"].lower()]
        if len(matches) == 1:
            return matches[0]
        names = ", ".join(p["name"] for p in rows) or "none"
        if not matches:
            raise ToolError(f'No property matches "{ref}". Properties: {names}.')
        raise ToolError(f'"{ref}" matches several properties. Properties: {names}.')

    @mcp.tool(annotations=READ)
    async def fintrack_get_rental_summary(
        year: Annotated[int | None, Field(description="Fiscal year; the current one if omitted.")] = None,
    ) -> dict[str, Any]:
        """Rented properties in a year (Spanish tax rules): leases, months without a recorded payment and two
        scenarios, to_date and projected (rest of the year from the lease and last year's recurring costs). Each has
        the inputs (rent, expenses, depreciation base, reduction %, payslip base) and the result: net rent,
        reduction, reduced net rent (what goes to the tax return), empty-days imputation, estimated extra income tax
        (approximate combined scale on top of the payslip base) and cash_result = rent − expenses paid − tax.
        Report the figures as given and present the tax as an estimate (regional scales differ)."""
        params = {"year": year} if year else None
        return await call("get", "rental/overview/", params=params)

    # ---------------------------------------------------------------- prompts

    @mcp.prompt(title="Monthly review")
    def fintrack_monthly_review(month: str = "") -> str:
        """Review a month: savings, investments made, income and anything pending."""
        target = month or "the last complete month"
        return (
            f"Do my monthly financial review for {target} using Fintrack. Cover: savings that month and versus my "
            "average (fintrack_get_monthly_savings), what I invested and in what (fintrack_get_investment_flows), "
            "payslips received (fintrack_list_payrolls), dividends and interests received, how the portfolio moved, "
            "and anything waiting for review (fintrack_list_pending_reviews). Finish with three short takeaways."
        )

    @mcp.prompt(title="Payroll and bonus review")
    def fintrack_payroll_review(year: str = "") -> str:
        """Income review from payslips: salary, bonus, IRPF and year-over-year change."""
        target = f"for {year}" if year else "for the last full year"
        return (
            f"Analyse my payslips {target} with Fintrack (fintrack_get_payroll_summary, fintrack_list_payrolls). "
            "Give gross and net income, fixed salary vs bonus (amount and % of the fixed salary), effective IRPF, "
            "social security, change versus the previous year, and anything unusual (back pay, settlements, "
            "missing months)."
        )

    @mcp.prompt(title="Portfolio analysis")
    def fintrack_portfolio_analysis() -> str:
        """Analyse the portfolio and each investment, with recommendations for my profile."""
        return (
            "Analyse my investments with Fintrack and give me recommendations. Use my profile and financial plan "
            "(PROFILE.md and FINANCIAL-PLAN.md — PERFIL.md and PLAN-FINANCIERO.md in older folders — if you can read "
            "them: horizon, risk tolerance, goals, emergency fund, "
            "strategy, rules) and ask me only for what is missing. Then review the whole portfolio "
            "(fintrack_get_portfolio, fintrack_get_investment_flows, fintrack_get_monthly_savings) and each position: "
            "weight, concentration, diversification by region/sector/currency, overlapping funds, costs, "
            "performance and fit with my profile. If the fintrack-advisor skill is available, follow it."
        )

    # ----------------------------------------------------------------- write

    @mcp.tool(annotations=WRITE)
    async def fintrack_create_transaction(
        type: Annotated[Literal["BUY", "SELL", "GIFT"], Field(description="BUY, SELL or GIFT (shares received free).")],
        asset: AssetRef,
        account: AccountRef,
        date: DateStr,
        quantity: Annotated[
            str, Field(description='Shares or units, up to 8 decimals (crypto), e.g. "1.271132" or "0.0124615".')
        ],
        price: Annotated[str | None, Field(description="Price per share; optional for GIFT.")] = None,
        commission: Money = "0",
        tax: Money = "0",
        notes: str = "",
    ) -> dict[str, Any]:
        """Record a buy, sell or gift of shares. Confirm the details with the user before calling."""
        a, acc = await resolve_asset(asset), await resolve_account(account)
        payload = {
            "type": type,
            "asset": a["id"],
            "account": acc["id"],
            "date": date,
            "quantity": _quantity(quantity, "quantity"),
            "price": _decimal(price, "price"),
            "commission": _decimal(commission, "commission") or "0",
            "tax": _decimal(tax, "tax") or "0",
            "notes": notes,
        }
        return await call("post", "transactions/", json=payload)

    @mcp.tool(annotations=WRITE)
    async def fintrack_create_dividend(
        asset: AssetRef,
        date: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Payment date, YYYY-MM-DD.")],
        gross: Money,
        tax: Annotated[str, Field(description="Withholding tax at source (abroad for foreign assets).")] = "0",
        domestic_tax: Annotated[
            str,
            Field(
                description="Retention added by a bank/broker of the user's country of residence (in Spain the 19 % "
                "on top of the foreign withholding). Declared as a domestic withholding, not as double taxation."
            ),
        ] = "0",
        commission: Money = "0",
        net: Annotated[
            str | None, Field(description="Net received; defaults to gross − tax − domestic_tax − commission.")
        ] = None,
        shares: Annotated[
            str | None, Field(description="Shares that received the dividend (up to 8 decimals).")
        ] = None,
        allow_duplicate: AllowDuplicate = False,
    ) -> dict[str, Any]:
        """Record a dividend payment. Confirm the details with the user before calling. Does not create it when the
        asset already has a dividend paid that day: returns that one as duplicate_of instead."""
        a = await resolve_asset(asset)
        if not allow_duplicate:
            existing = await fetch_all("dividends/", {"asset_id": a["id"], "year": date[:4]})
            same_day = [d for d in existing if d["date"] == date]
            if same_day:
                return _duplicate(same_day[0], f"{a['name']} already has a dividend paid on {date}")
        g, t, dt, c = (
            Decimal(_decimal(v, f))
            for v, f in (
                (gross, "gross"),
                (tax or "0", "tax"),
                (domestic_tax or "0", "domestic_tax"),
                (commission or "0", "commission"),
            )
        )
        payload = {
            "asset": a["id"],
            "date": date,
            "gross": str(g),
            "tax": str(t),
            "domestic_tax": str(dt),
            "commission": str(c),
            "net": _decimal(net, "net") or str(g - t - dt - c),
            "shares": _quantity(shares, "shares"),
        }
        return await call("post", "dividends/", json=payload)

    @mcp.tool(annotations=WRITE)
    async def fintrack_create_interest(
        account: AccountRef,
        date_start: DateStr,
        date_end: DateStr,
        gross: Money,
        tax: Annotated[
            str | None,
            Field(description='Withholding tax from the report; "0" if there was none. Omit if the report lacks it.'),
        ] = None,
        commission: Money = "0",
        net: Annotated[str | None, Field(description="Net received; defaults to gross − tax − commission.")] = None,
        balance: Annotated[
            str | None,
            Field(
                description="Average balance of the account over the period, as given by the broker or the user. "
                "Fintrack shows the rate earned from it. Never estimate it from the interest rate or from snapshots; "
                "omit it if the user does not know it."
            ),
        ] = None,
        allow_duplicate: AllowDuplicate = False,
    ) -> dict[str, Any]:
        """Record interest paid by an account for a period (e.g. a monthly interest report from the broker).
        Confirm the details with the user before calling. Does not create it when the account already has interest
        for an overlapping period: returns that one as duplicate_of instead. Without a balance the interest is
        recorded and the response says so, listing the account's snapshots in the period as a reference."""
        acc = await resolve_account(account)
        if date_end < date_start:
            raise ToolError("date_end must be on or after date_start.")
        if not allow_duplicate:
            years = sorted({date_start[:4], date_end[:4]})
            rows = [r for y in years for r in await fetch_all("interests/", {"account_id": acc["id"], "year": y})]
            overlapping = [
                r
                for r in rows
                if r["date_start"] < date_end
                and date_start < r["date_end"]
                or (r["date_start"], r["date_end"]) == (date_start, date_end)
            ]
            if overlapping:
                found = overlapping[0]
                return _duplicate(
                    found,
                    f"{acc['name']} already has interest for {found['date_start']} → {found['date_end']}",
                )
        g, c = Decimal(_decimal(gross, "gross")), Decimal(_decimal(commission or "0", "commission"))
        t = _decimal(tax, "tax")
        payload = {
            "account": acc["id"],
            "date_start": date_start,
            "date_end": date_end,
            "gross": str(g),
            # Null = not given (Fintrack infers it from gross − net − commission); 0 = confirmed without withholding
            "tax": t,
            "commission": str(c),
            "net": _decimal(net, "net") or str(g - Decimal(t or "0") - c),
            "balance": _decimal(balance, "balance"),
        }
        created = await call("post", "interests/", json=payload)
        if payload["balance"] is None:
            snaps = await fetch_all("account-snapshots/", {"account": acc["id"], "ordering": "-date"})
            created["warnings"] = [
                "Recorded without the period's average balance, so Fintrack cannot show the rate earned. Ask the "
                "user for it and add it in the app (Interests → edit)."
            ]
            created["balance_references"] = [
                {"date": r["date"], "balance": r["balance"]} for r in snaps if date_start <= r["date"] <= date_end
            ]
        return created

    @mcp.tool(annotations=WRITE)
    async def fintrack_detect_dividend_drafts(
        asset: Annotated[str | None, Field(description="Only this asset (ticker, name or id).")] = None,
        backfill: Annotated[bool, Field(description="With asset: look back to the first purchase.")] = False,
    ) -> dict[str, Any]:
        """Ask Fintrack to look up dividends on Yahoo Finance and create drafts for the ones not recorded yet.
        Drafts are not dividends until accepted."""
        body: dict[str, Any] = {}
        if asset:
            body = {"asset_id": (await resolve_asset(asset))["id"], "backfill": backfill}
        return await call("post", "dividend-suggestions/detect/", json=body)

    @mcp.tool(annotations=WRITE)
    async def fintrack_accept_dividend_draft(
        draft_id: Annotated[str, Field(description="Id of the dividend draft (fintrack_list_pending_reviews).")],
        date: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Payment date from the broker.")],
        gross: Money,
        tax: Annotated[str, Field(description="Withholding tax at source from the broker.")] = "0",
        domestic_tax: Annotated[
            str,
            Field(
                description="Retention added by a bank/broker of the user's country of residence (in Spain the 19 % "
                "on top of the foreign withholding). Declared as a domestic withholding, not as double taxation."
            ),
        ] = "0",
        commission: Money = "0",
        net: Annotated[
            str | None, Field(description="Net received; defaults to gross − tax − domestic_tax − commission.")
        ] = None,
        shares: Annotated[str | None, Field(description="Shares; defaults to the draft's.")] = None,
    ) -> dict[str, Any]:
        """Turn a dividend draft into a recorded dividend with the figures confirmed by the user's broker."""
        g, t, dt, c = (
            Decimal(_decimal(v, f))
            for v, f in (
                (gross, "gross"),
                (tax or "0", "tax"),
                (domestic_tax or "0", "domestic_tax"),
                (commission or "0", "commission"),
            )
        )
        body = {
            "date": date,
            "gross": str(g),
            "tax": str(t),
            "domestic_tax": str(dt),
            "commission": str(c),
            "net": _decimal(net, "net") or str(g - t - dt - c),
        }
        if shares:
            body["shares"] = _quantity(shares, "shares")
        else:
            draft = await call("get", f"dividend-suggestions/{draft_id}/")
            body["shares"] = draft["shares"]
        return await call("post", f"dividend-suggestions/{draft_id}/accept/", json=body)

    @mcp.tool(annotations=WRITE)
    async def fintrack_dismiss_dividend_draft(
        draft_id: Annotated[str, Field(description="Id of the dividend draft.")],
    ) -> dict[str, Any]:
        """Dismiss a dividend draft; it will not be suggested again."""
        return await call("post", f"dividend-suggestions/{draft_id}/dismiss/")

    @mcp.tool(annotations=WRITE)
    async def fintrack_restore_dividend_draft(
        draft_id: Annotated[str, Field(description="Id of a dismissed dividend draft.")],
    ) -> dict[str, Any]:
        """Undo the dismissal of a dividend draft so it is pending review again (e.g. dismissed by mistake).
        Dismissed drafts are never suggested again by detection, so this is the only way back."""
        return await call("post", f"dividend-suggestions/{draft_id}/restore/")

    @mcp.tool(annotations=WRITE)
    async def fintrack_rebuild_history() -> dict[str, Any]:
        """Add the missing daily portfolio snapshots shown by fintrack_preview_history_rebuild (run it first and
        show the user what will be added). Only days without a snapshot; existing ones are never changed or
        deleted. Returns the same summary with `created` and the run's `batch_id`."""
        return await call("post", "portfolio/rebuild-history/")

    @mcp.tool(annotations=WRITE)
    async def fintrack_apply_split(
        split_id: Annotated[str, Field(description="Id of a pending stock split (fintrack_list_pending_reviews).")],
    ) -> dict[str, Any]:
        """Apply a detected stock split: from its date, shares are multiplied and unit costs divided."""
        return await call("post", f"splits/{split_id}/apply/")

    @mcp.tool(annotations=WRITE)
    async def fintrack_create_other_income(
        date: DateStr,
        amount: Annotated[str, Field(description='Amount received, e.g. "390".')],
        description: Annotated[str, Field(min_length=1, max_length=200, description="e.g. Rent flat Av. Torrente.")],
        category: Annotated[
            OtherIncomeCategory, Field(description="RENTAL, SELF_EMPLOYMENT, SIDE_JOB, GIFT or OTHER.")
        ] = "OTHER",
        account: Annotated[str | None, Field(description="Account it went into (name or id); none for cash.")] = None,
        notes: str = "",
        allow_duplicate: AllowDuplicate = False,
    ) -> dict[str, Any]:
        """Record money received outside payslips, dividends and interests (e.g. this month's rent). Confirm the
        details with the user before calling; for recurring income reuse the description and type of the previous
        one (fintrack_list_other_income). Does not create it when the same description and type already have an
        entry that month: returns that one as duplicate_of instead."""
        if not allow_duplicate:
            first, last = _month_range(date)
            rows = await fetch_all("other-incomes/", {"category": category, "from_date": first, "to_date": last})
            same = [r for r in rows if r["description"].strip().lower() == description.strip().lower()]
            if same:
                return _duplicate(same[0], f'"{description.strip()}" ({category}) is already recorded in {date[:7]}')
        payload = {
            "date": date,
            "amount": _decimal(amount, "amount"),
            "description": description.strip(),
            "category": category,
            "account": (await resolve_account(account))["id"] if account else None,
            "notes": notes,
        }
        return await call("post", "other-incomes/", json=payload)

    @mcp.tool(annotations=WRITE)
    async def fintrack_record_rent_payment(
        property: PropertyRef,
        date: DateStr,
        amount: Annotated[str | None, Field(description="Rent received; the lease's monthly rent if omitted.")] = None,
        account: Annotated[str | None, Field(description="Account it went into (name or id).")] = None,
    ) -> dict[str, Any]:
        """Record a rent payment of a property: an other-income row linked to the lease in force on that date, so it
        counts for savings and for the rental tax. Confirm the amount with the user before calling."""
        prop = await resolve_property(property)
        leases = await fetch_all("leases/", {"property": prop["id"]})
        in_force = [
            lease
            for lease in leases
            if lease["start_date"] <= date and (not lease.get("end_date") or lease["end_date"] >= date)
        ]
        if not in_force:
            raise ToolError(
                f"{prop['name']} has no lease in force on {date}. Add one in Fintrack → Properties → Rental."
            )
        lease = in_force[0]
        payload = {
            "date": date,
            "amount": _decimal(amount, "amount") or lease["monthly_rent"],
            "description": f"Alquiler {prop['name']}",
            "category": "RENTAL",
            "lease": lease["id"],
            "account": (await resolve_account(account))["id"] if account else None,
            "notes": "",
        }
        return await call("post", "other-incomes/", json=payload)

    @mcp.tool(annotations=WRITE)
    async def fintrack_create_rental_expense(
        property: PropertyRef,
        date: DateStr,
        category: Annotated[
            RentalExpenseCategory,
            Field(
                description="TAXES (IBI, local taxes), COMMUNITY, INSURANCE, REPAIRS (repairs/maintenance), FINANCING "
                "(loan interest; replaces the interest computed from the mortgage), UTILITIES, SERVICES (agency, "
                "management, legal), IMPROVEMENT (adds value: depreciated, not expensed) or OTHER."
            ),
        ],
        amount: Money,
        description: str = "",
    ) -> dict[str, Any]:
        """Record an expense of a rented property. Confirm the details with the user before calling."""
        prop = await resolve_property(property)
        payload = {
            "property": prop["id"],
            "date": date,
            "category": category,
            "amount": _decimal(amount, "amount"),
            "description": description,
        }
        return await call("post", "rental-expenses/", json=payload)

    @mcp.tool(annotations=WRITE)
    async def fintrack_create_asset(
        name: Annotated[str, Field(min_length=1, description="Asset name, e.g. Apple or Vanguard FTSE All-World.")],
        type: Annotated[AssetType, Field(description="STOCK, ETF, FUND or CRYPTO.")],
        currency: Annotated[str, Field(pattern=r"^[A-Za-z]{3}$", description="Quote currency, e.g. EUR.")] = "EUR",
        ticker: Annotated[
            str | None, Field(description="Yahoo Finance ticker used for prices and splits, e.g. APC.F, VWCE.DE.")
        ] = None,
        isin: Annotated[str | None, Field(pattern=r"^[A-Za-z]{2}[A-Za-z0-9]{10}$", description="12-char ISIN.")] = None,
        price_mode: Annotated[
            PriceMode, Field(description="AUTO: daily price from Yahoo by ticker. MANUAL: you set the price.")
        ] = "AUTO",
        price: Annotated[str | None, Field(description="Current price; only for MANUAL assets.")] = None,
        issuer_country: Annotated[Country, Field(description="Issuer country; defaults to the ISIN prefix.")] = None,
        domicile_country: Annotated[Country, Field(description="Fund domicile (e.g. IE, LU).")] = None,
        withholding_country: Annotated[
            Country,
            Field(description="Country that withholds tax on its dividends (e.g. US for an ADR with a KY ISIN)."),
        ] = None,
    ) -> dict[str, Any]:
        """Add an asset (stock, ETF, fund or crypto) so operations and dividends can be recorded on it.
        Confirm the details with the user before calling."""
        ticker = (ticker or "").strip().upper() or None
        isin = (isin or "").strip().upper() or None
        if price_mode == "AUTO" and not ticker:
            raise ToolError("AUTO prices need a Yahoo Finance ticker; give one or use price_mode MANUAL.")
        if price and price_mode != "MANUAL":
            raise ToolError("A price can only be set on MANUAL assets; AUTO assets take it from Yahoo Finance.")
        payload = {
            "name": name.strip(),
            "type": type,
            "currency": currency.upper(),
            "ticker": ticker,
            "isin": isin,
            "price_mode": price_mode,
            "issuer_country": _country(issuer_country, "issuer_country"),
            "domicile_country": _country(domicile_country, "domicile_country"),
            "withholding_country": _country(withholding_country, "withholding_country"),
        }
        asset = await call("post", "assets/", json=payload)
        if price:
            asset = await set_manual_price(asset, price)
        return asset

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_asset(
        asset: AssetRef,
        name: Annotated[str | None, Field(description="New name.")] = None,
        type: Annotated[AssetType | None, Field(description="STOCK, ETF, FUND or CRYPTO.")] = None,
        currency: Annotated[str | None, Field(pattern=r"^[A-Za-z]{3}$", description="Quote currency.")] = None,
        ticker: Annotated[str | None, Field(description='Yahoo Finance ticker; "" removes it.')] = None,
        isin: Annotated[str | None, Field(description='12-char ISIN; "" removes it.')] = None,
        price_mode: Annotated[PriceMode | None, Field(description="AUTO (Yahoo by ticker) or MANUAL.")] = None,
        price: Annotated[str | None, Field(description="Current price; only for MANUAL assets.")] = None,
        issuer_country: Annotated[Country, Field(description='Issuer country; "" removes it.')] = None,
        domicile_country: Annotated[Country, Field(description='Fund domicile; "" removes it.')] = None,
        withholding_country: Annotated[
            Country, Field(description='Country that withholds tax on its dividends; "" removes it.')
        ] = None,
    ) -> dict[str, Any]:
        """Change an asset's details (only the fields given). Recorded operations and dividends are kept as they
        are. Changing the currency does not convert recorded amounts. Confirm the change with the user first."""
        current = await resolve_asset(asset)
        changes: dict[str, Any] = {}
        if name is not None:
            if not name.strip():
                raise ToolError("The name cannot be empty.")
            changes["name"] = name.strip()
        if type is not None:
            changes["type"] = type
        if currency is not None:
            changes["currency"] = currency.upper()
        if ticker is not None:
            changes["ticker"] = ticker.strip().upper() or None
        if isin is not None:
            isin = isin.strip().upper()
            if isin and not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{10}", isin):
                raise ToolError(f"{isin!r} is not a valid ISIN (2 letters + 10 letters or digits).")
            changes["isin"] = isin or None
        if price_mode is not None:
            changes["price_mode"] = price_mode
        for field, value in (
            ("issuer_country", issuer_country),
            ("domicile_country", domicile_country),
            ("withholding_country", withholding_country),
        ):
            if value is not None:
                changes[field] = _country(value, field)

        final_mode = changes.get("price_mode", current.get("price_mode"))
        final_ticker = changes.get("ticker", current.get("ticker"))
        if final_mode == "AUTO" and not final_ticker:
            raise ToolError("AUTO prices need a Yahoo Finance ticker; keep or give one, or use price_mode MANUAL.")
        if price and final_mode != "MANUAL":
            raise ToolError("A price can only be set on MANUAL assets; AUTO assets take it from Yahoo Finance.")
        if not changes and not price:
            raise ToolError("Nothing to change: give at least one field.")

        updated = await call("patch", f"assets/{current['id']}/", json=changes) if changes else current
        if price:
            updated = await set_manual_price(updated, price)
        return updated

    @mcp.tool(annotations=EDIT)
    async def fintrack_record_account_balances(
        balances: Annotated[
            list[AccountBalance],
            Field(min_length=1, description="One entry per account: account name or id, balance and optional note."),
        ],
        date: Annotated[
            str | None,
            Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="Snapshot date, YYYY-MM-DD; today if omitted."),
        ] = None,
    ) -> dict[str, Any]:
        """Record the balance of one or more accounts on a date (a snapshot per account), e.g. "these are my
        balances today" or "on the 1st of the month". The account's current balance becomes its latest snapshot.
        A snapshot already recorded for that account and date is replaced. Confirm the figures with the user first."""
        rows = await list_accounts()
        snapshot_date = date or _today()
        items, before, seen = [], {}, set()
        for entry in balances:
            acc = match_account(rows, entry.account)
            if acc["id"] in seen:
                raise ToolError(f"{acc['name']} appears twice; give one balance per account.")
            seen.add(acc["id"])
            before[acc["id"]] = acc.get("balance")
            item = {"account": acc["id"], "balance": _decimal(entry.balance, "balance")}
            if entry.note is not None:
                item["note"] = entry.note
            items.append(item)
        created = await call("post", "accounts/bulk-snapshot/", json={"date": snapshot_date, "snapshots": items})
        for snap in created:
            snap["previous_balance"] = before.get(snap["account"])
        return {"date": snapshot_date, "snapshots": created}

    # ------------------------------------------------------------------ edit (two steps)

    async def edit_record(
        path: str,
        record_id: str,
        proposed: dict[str, Any],
        apply: bool,
        warnings: Any = None,
    ) -> dict[str, Any]:
        """Preview (apply=false) or save (apply=true) a partial update of one record."""
        current = await call("get", f"{path}{record_id}/")
        changes = {
            field: {"current": current.get(field), "new": value}
            for field, value in proposed.items()
            if not _same(current.get(field), value)
        }
        if not changes:
            raise ToolError("Nothing to change: every value given is already the current one.")
        merged = {**current, **{f: c["new"] for f, c in changes.items()}}
        result: dict[str, Any] = {"id": record_id, "changes": changes, "warnings": warnings(merged) if warnings else []}
        if not apply:
            return {
                **result,
                "applied": False,
                "current": current,
                "message": "Nothing saved. Show the user each change (current → new) and call again with apply=true "
                "only if they confirm.",
            }
        updated = await call("patch", f"{path}{record_id}/", json={f: c["new"] for f, c in changes.items()})
        return {**result, "applied": True, "before": current, "after": updated}

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_transaction(
        transaction_id: RecordId,
        date: EditDate = None,
        type: Annotated[Literal["BUY", "SELL", "GIFT"] | None, Field(description="BUY, SELL or GIFT.")] = None,
        asset: Annotated[str | None, Field(description="Move it to another asset (ticker, name or id).")] = None,
        account: Annotated[str | None, Field(description="Move it to another account (name or id).")] = None,
        quantity: EditQuantity = None,
        price: EditClearable = None,
        commission: Edit = None,
        tax: Edit = None,
        notes: EditClearable = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one buy, sale or gift (only the fields given). In two steps: apply=false previews the change and
        its effect on the asset's position — quantity, cost, average cost and realized P&L before and after with
        the portfolio and the fiscal cost methods, sales whose result changes, and warnings such as selling more
        shares than held — without saving or leaving any trace; apply=true saves it after the user confirms.
        Returns the record before and after. Nothing is deleted."""
        proposed: dict[str, Any] = {}
        if date is not None:
            proposed["date"] = date
        if type is not None:
            proposed["type"] = type
        if asset is not None:
            proposed["asset"] = (await resolve_asset(asset))["id"]
        if account is not None:
            proposed["account"] = (await resolve_account(account))["id"]
        _money_edit(proposed, "quantity", quantity)
        if "quantity" in proposed:
            proposed["quantity"] = _quantity(quantity, "quantity")
        _money_edit(proposed, "price", price, clearable=True)
        _money_edit(proposed, "commission", commission)
        _money_edit(proposed, "tax", tax)
        if notes is not None:
            proposed["notes"] = notes.strip()
        result = await edit_record("transactions/", transaction_id, proposed, apply)
        if not result["applied"] and set(result["changes"]) - {"notes", "account"}:
            impact = await call(
                "post",
                f"transactions/{transaction_id}/preview-update/",
                json={f: c["new"] for f, c in result["changes"].items()},
            )
            result["position_impact"] = impact["positions"]
            result["warnings"] += impact["warnings"]
        return result

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_dividend(
        dividend_id: RecordId,
        date: EditDate = None,
        asset: Annotated[str | None, Field(description="Move it to another asset (ticker, name or id).")] = None,
        shares: Annotated[
            str | None, Field(description='New shares, up to 8 decimals; omit to keep them, "" clears them.')
        ] = None,
        gross: Edit = None,
        tax: Edit = None,
        domestic_tax: Edit = None,
        commission: Edit = None,
        net: Edit = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one dividend (only the fields given), e.g. to match the broker's figures. In two steps: apply=false
        previews current → new values without saving; apply=true saves after the user confirms and returns the
        record before and after. Net is never recalculated from the other amounts: a warning says when it no longer
        matches gross − tax − domestic_tax − commission."""
        proposed: dict[str, Any] = {}
        if date is not None:
            proposed["date"] = date
        if asset is not None:
            proposed["asset"] = (await resolve_asset(asset))["id"]
        _money_edit(proposed, "shares", shares, clearable=True)
        if proposed.get("shares") is not None:
            proposed["shares"] = _quantity(shares, "shares")
        for field, value in (
            ("gross", gross),
            ("tax", tax),
            ("domestic_tax", domestic_tax),
            ("commission", commission),
            ("net", net),
        ):
            _money_edit(proposed, field, value)
        return await edit_record(
            "dividends/",
            dividend_id,
            proposed,
            apply,
            lambda r: _net_warning(r, ("tax", "domestic_tax", "commission"), "Dividend"),
        )

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_interest(
        interest_id: RecordId,
        date_start: EditDate = None,
        date_end: EditDate = None,
        account: Annotated[str | None, Field(description="Move it to another account (name or id).")] = None,
        gross: Edit = None,
        tax: Annotated[str | None, Field(description='New withholding; "" = not reported.')] = None,
        commission: Edit = None,
        net: Edit = None,
        balance: Annotated[
            str | None,
            Field(description='Average balance of the period, given by the user (never derived); "" clears it.'),
        ] = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one interest payment (only the fields given), e.g. to add the period's average balance. In two
        steps: apply=false previews current → new values without saving; apply=true saves after the user confirms
        and returns the record before and after. Net is never recalculated: a warning says when it no longer
        matches gross − tax − commission."""
        proposed: dict[str, Any] = {}
        if date_start is not None:
            proposed["date_start"] = date_start
        if date_end is not None:
            proposed["date_end"] = date_end
        if account is not None:
            proposed["account"] = (await resolve_account(account))["id"]
        _money_edit(proposed, "gross", gross)
        _money_edit(proposed, "tax", tax, clearable=True)
        _money_edit(proposed, "commission", commission)
        _money_edit(proposed, "net", net)
        _money_edit(proposed, "balance", balance, clearable=True)

        def warnings(record: dict[str, Any]) -> list[str]:
            if record["date_end"] < record["date_start"]:
                raise ToolError("date_end cannot be before date_start.")
            return _net_warning(record, ("tax", "commission"), "Interest")

        return await edit_record("interests/", interest_id, proposed, apply, warnings)

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_other_income(
        income_id: RecordId,
        date: EditDate = None,
        category: Annotated[OtherIncomeCategory | None, Field(description="New type.")] = None,
        description: Edit = None,
        amount: Edit = None,
        account: Annotated[
            str | None, Field(description='Account it was paid into (name or id); "" unlinks it.')
        ] = None,
        notes: EditClearable = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one other-income payment (rent, freelance, side job, gift, other; only the fields given). In two
        steps: apply=false previews current → new values without saving; apply=true saves after the user confirms
        and returns the record before and after."""
        proposed: dict[str, Any] = {}
        if date is not None:
            proposed["date"] = date
        if category is not None:
            proposed["category"] = category
        _text_edit(proposed, "description", description, required=True)
        _money_edit(proposed, "amount", amount)
        if account is not None:
            proposed["account"] = (await resolve_account(account))["id"] if account.strip() else None
        _text_edit(proposed, "notes", notes)
        return await edit_record("other-incomes/", income_id, proposed, apply)

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_account_snapshot(
        snapshot_id: RecordId,
        balance: Edit = None,
        note: EditClearable = None,
        date: EditDate = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one account balance snapshot (from fintrack_list_account_snapshots): balance, note or date. In two
        steps: apply=false previews current → new values without saving; apply=true saves after the user confirms
        and returns the record before and after, the account's current balance before and after (it is always its
        latest snapshot) and savings_changes: the monthly-savings months whose figures change and by how much."""
        proposed: dict[str, Any] = {}
        _money_edit(proposed, "balance", balance)
        _text_edit(proposed, "note", note)
        if date is not None:
            proposed["date"] = date
        if not apply:
            return await edit_record("account-snapshots/", snapshot_id, proposed, apply)

        savings_before = await call("get", "reports/monthly-savings/")
        accounts_before = {a["id"]: a for a in await list_accounts()}
        result = await edit_record("account-snapshots/", snapshot_id, proposed, apply)
        savings_after = await call("get", "reports/monthly-savings/")
        account_id = result["after"]["account"]
        account_after = match_account(await list_accounts(), account_id)
        result["account_balance"] = {
            "account": account_after["name"],
            "before": accounts_before.get(account_id, {}).get("balance"),
            "after": account_after.get("balance"),
        }
        result["savings_changes"] = _savings_changes(savings_before["months"], savings_after["months"])
        return result

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_payroll(
        payroll_id: RecordId,
        period_start: EditDate = None,
        period_end: EditDate = None,
        concept: EditClearable = None,
        payroll_type: Annotated[
            Literal["MONTHLY", "BONUS", "ATRASOS", "OTHER"] | None, Field(description="New payslip type.")
        ] = None,
        gross: Edit = None,
        ss_employee: Edit = None,
        irpf_withholding: Edit = None,
        net: Edit = None,
        base_irpf: EditClearable = None,
        base_cc: EditClearable = None,
        employer_cost: EditClearable = None,
        notes: EditClearable = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one payslip (only the fields given) to match the PDF. In two steps: apply=false previews current →
        new values without saving; apply=true saves after the user confirms and returns the record before and
        after. Net is never recalculated: a warning says when it differs from gross − social security − IRPF (real
        payslips can, e.g. advances or in-kind pay)."""
        proposed: dict[str, Any] = {}
        if period_start is not None:
            proposed["period_start"] = period_start
        if period_end is not None:
            proposed["period_end"] = period_end
        _text_edit(proposed, "concept", concept)
        if payroll_type is not None:
            proposed["payroll_type"] = payroll_type
        for field, value in (("gross", gross), ("ss_employee", ss_employee), ("irpf_withholding", irpf_withholding)):
            _money_edit(proposed, field, value)
        _money_edit(proposed, "net", net)
        for field, value in (("base_irpf", base_irpf), ("base_cc", base_cc), ("employer_cost", employer_cost)):
            _money_edit(proposed, field, value, clearable=True)
        _text_edit(proposed, "notes", notes)
        return await edit_record(
            "payrolls/",
            payroll_id,
            proposed,
            apply,
            lambda r: _net_warning(r, ("ss_employee", "irpf_withholding"), "Payslip"),
        )

    @mcp.tool(annotations=EDIT)
    async def fintrack_update_rental_expense(
        expense_id: RecordId,
        date: EditDate = None,
        category: Annotated[RentalExpenseCategory | None, Field(description="New category.")] = None,
        amount: Edit = None,
        description: EditClearable = None,
        apply: Apply = False,
    ) -> dict[str, Any]:
        """Edit one cost of a rented property (only the fields given). In two steps: apply=false previews current →
        new values without saving; apply=true saves after the user confirms and returns the record before and
        after."""
        proposed: dict[str, Any] = {}
        if date is not None:
            proposed["date"] = date
        if category is not None:
            proposed["category"] = category
        _money_edit(proposed, "amount", amount)
        _text_edit(proposed, "description", description)
        return await edit_record("rental-expenses/", expense_id, proposed, apply)

    @mcp.tool(annotations=READ)
    async def fintrack_list_changes(
        record_type: Annotated[RecordType | None, Field(description="Only changes to this kind of record.")] = None,
        record_id: Annotated[str | None, Field(description="Only changes to this record.")] = None,
        source: Annotated[
            Literal["WEB", "MCP"] | None, Field(description="WEB (the app) or MCP (an API token).")
        ] = None,
        since: Annotated[
            str | None, Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="From this day, YYYY-MM-DD.")
        ] = None,
        page: Page = 1,
        limit: Limit = DEFAULT_LIMIT,
    ) -> dict[str, Any]:
        """History of edits and deletions of operations, dividends, interests, other income, balance snapshots,
        payslips and rental costs, newest first, made in the app or through an API token (with its name). An update
        lists {field: [before, after]}; a deletion keeps the whole record, so a mistake can be redone by hand.
        Kept for 5 years by default."""
        data = await call(
            "get",
            "change-history/",
            params={
                "model": CHANGE_MODELS[record_type] if record_type else None,
                "object_id": record_id,
                "source": source,
                "since": since,
                "page": page,
                "page_size": limit,
            },
        )
        return _page(data, page, limit)

    return mcp


def main() -> None:
    url, token = os.environ.get("FINTRACK_URL"), os.environ.get("FINTRACK_TOKEN")
    if not url or not token:
        print(
            "fintrack-mcp: set FINTRACK_URL (e.g. http://192.168.1.10:8001) and FINTRACK_TOKEN "
            "(Fintrack → Settings → AI access).",
            file=sys.stderr,
        )
        sys.exit(1)
    # One INFO line per API call would flood the client's MCP log (stdout is reserved for the protocol)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    create_server(FintrackClient(url, token)).run("stdio")


if __name__ == "__main__":
    main()
