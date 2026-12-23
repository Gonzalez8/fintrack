<div align="center">

# Fintrack

**Self-hosted investment portfolio tracker — built for privacy and clarity.**

Track your portfolio, transactions, dividends, interests and taxes from a single interface. No subscriptions, no data sharing, fully open source.

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/Gonzalez8/fintrack/ci.yml?label=CI&logo=github)](https://github.com/Gonzalez8/fintrack/actions/workflows/ci.yml)
[![Django](https://img.shields.io/badge/Django-5.1-092E20?logo=django)](https://www.djangoproject.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript)](https://www.typescriptlang.org/)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker)](https://www.docker.com/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](docs/CONTRIBUTING.md)

</div>

---

## Screenshots

<p align="center">
  <img src=".github/screenshots/01-dashboard.png" alt="Dashboard" width="49%" />
  <img src=".github/screenshots/02-cartera.png" alt="Portfolio" width="49%" />
</p>
<p align="center">
  <img src=".github/screenshots/03-activos.png" alt="Assets" width="49%" />
  <img src=".github/screenshots/04-cuentas.png" alt="Accounts" width="49%" />
</p>
<p align="center">
  <img src=".github/screenshots/05-operaciones.png" alt="Transactions" width="49%" />
  <img src=".github/screenshots/06-dividendos.png" alt="Dividends" width="49%" />
</p>
<p align="center">
  <img src=".github/screenshots/08-ahorro.png" alt="Monthly Savings" width="49%" />
  <img src=".github/screenshots/09-fiscal.png" alt="Tax Report" width="49%" />
</p>
<p align="center">
  <img src=".github/screenshots/10-cartera-detalle.png" alt="Position detail chart" width="49%" />
  <img src=".github/screenshots/11-activo-detalle.png" alt="Asset price history chart" width="49%" />
</p>
<p align="center">
  <img src=".github/screenshots/12-rentabilidad-indice.png" alt="Annual return vs an index" width="49%" />
  <img src=".github/screenshots/13-simulador-venta.png" alt="Sale simulator" width="49%" />
</p>

---

## Features

### Portfolio Management
- **Multi-asset support** — Stocks, ETFs, Funds, Crypto
- **Real-time pricing** — Automatic updates via Yahoo Finance
- **Cost basis engines** — FIFO, LIFO, and Weighted Average Cost (WAC)
- **Position tracking** — Unrealized P&L, cost basis, market value per position
- **Works offline and receives payslips** — The installed app keeps a copy of what you last saw: without connection (e.g. VPN off) it shows it with a banner saying how old the data is; changes need the connection. The copy is deleted on logout. On Android, share a payslip PDF from email or Drive to Fintrack and it opens the payroll import, read and ready to review
- **Sale simulator** — *Simulate sale* in a position (Portfolio) or on its asset page: which lots would go out with your fiscal cost method (FIFO, mandatory in Spain), what you would receive, the gain or loss to declare and, for Spain, the extra income tax it adds to the year (savings scale, counting this year's gains, dividends and interests) plus the two-month rule warning on losses. For a loss it says what it offsets (this year's gains first, then up to 25 % of dividends and interests, the rest carried forward 4 years) and that it never lowers the tax on salary. Fiscal → *Offset losses* (current year) lists the positions at a loss with what each would save and, ticking several, the combined saving with the offset limit applied. Nothing is recorded
- **Real annual return vs an index** — Portfolio opens with one summary card (market value, unrealized P&L, % gained and % a year; tap it for the equity chart, green above break-even and red below it, with 0 always on the axis, *Total cost* for the money invested over time next to what it was worth each month). *% a year* is the annualized money-weighted return (IRR/XIRR) of your money, taking into account when each euro went in and out; each position shows its own when you open it (dividends included), with its details and a link to the asset page, while the list keeps only the % gained. *Returns → Vs an index* compares it with putting the same money on the same days into an accumulating index ETF (MSCI World, S&P 500 or FTSE All-World, prices from Yahoo), with a chart of both over time next to the money put in, so you can see when you got ahead or fell behind. Less than a year of history is flagged as indicative
- **Rebuild the portfolio history** — Fintrack photographs your portfolio from the day it starts doing so. *Settings → Portfolio history* rebuilds the earlier days from your operations and Yahoo closing prices, after showing what it would add (days, the lowest point, assets without Yahoo prices). It only fills days without a snapshot, so the equity chart, the index comparison and the net worth evolution cover your whole history
- **Stock splits** — Splits and reverse splits per asset, auto-detected daily from Yahoo Finance and applied after your review. The cost engine scales the lots held at the split date (more shares, same total cost); trades before and after the split keep their own figures ([ADR-009](docs/adr/009-stock-splits-and-dividend-drafts.md))
- **Position history** — Per-asset timeline of operations and splits with the shares held after each step, so the current quantity can be reconciled with your broker. Split badges in the portfolio and split rows in the operations list ("28 → 112 today")

### Transaction Tracking
- **Buy / Sell / Gift** transactions with commission and tax support. Quantities keep up to 8 decimals (1 satoshi = 0.00000001 BTC), stored and computed exactly; *Settings → Quantity decimals* only changes how many the screens show
- **Dividend tracking** — Gross, withholding tax, administration / custody fees, net and withholding rate per asset; each asset's page lists its dividends with the net total
- **Dividend drafts** — Dividends detected on Yahoo Finance become pre-filled drafts (shares held on the ex-date, estimated gross and withholding). Review each one against your broker and accept it; drafts never count in reports or tax until accepted, and existing dividends are never duplicated. When Yahoo publishes the payment date (looked up on the primary listing through the ISIN, e.g. MSFT for Frankfurt's MSF.F), a dividend not paid yet shows under *Upcoming payments* with its date and only asks for review once paid
- **Type-to-search pickers** — Pick the asset of a trade or dividend by typing part of its name or ticker
- **Interest income** — Date-range based tracking per account, with optional explicit withholding tax (NULL = inferred from gross/net, 0 = confirmed no withholding) and fees
- **Other income** — Rent, self-employment, side jobs, gifts or anything outside payslips, dividends and interests, one record per payment with an optional account. "Repeat last" fills in a new month in two fields. Counts for savings and estimated spending; not for the tax views (rent recorded against a lease feeds the rental tax instead). See [ADR-011](docs/adr/011-other-income-and-estimated-spending.md)
- **Import deduplication** — Hash-based duplicate detection

### Accounts & Snapshots
- **Multiple account types** — Operativa, Ahorro, Inversion, Depositos, Alternativos
- **Balance snapshots** — Historical balance tracking with auto-sync
- **Portfolio snapshots** — Periodic automated snapshots via Celery Beat
- **Bulk snapshot** — Update all account balances in one action

### Reports & Analytics
- **Year summary** — Dividends, interests, realized P&L, total income by year
- **Patrimonio evolution** — Total net worth over time (cash + investments). Cash is the month's balance photo minus what was moved into investments after it, so a purchase made after the photo is not counted twice
- **Portfolio evolution** — Market value, cost basis, unrealized P&L charts. Sales are marked on the equity chart with the gain they realized, and a **Total** mode adds the gains already taken (in €), so selling a winner no longer looks like a drop
- **Invested capital** — Money invested at each month end since the first operation, with what was put in or taken out each month (tap *Total cost* in the portfolio)
- **Cash by account** — Dashboard card showing where the cash is, per account with its share of the total
- **Monthly savings** — Cashflow and savings rate analysis, with the month's income (net payslips, other income, dividends and interests) and the **estimated spending** it implies (income − real savings). Each row is the month its balance photo closes (a photo on the 1st–10th closes the previous month); a month whose payslip is not recorded yet shows "payslip missing" with a provisional spending (as if the last salary had been paid) for 45 days, then the spending with the income there is, labelled "no payslip recorded" (months without salary), and the current month stays open until its photo
- **Annual savings** — Yearly savings aggregates and breakdown, with yearly income and estimated spending (January–December, closed by the early-January photo)
- **Savings goals** — Target-based goals with 3-scenario projections (conservative, average, optimistic)
- **CSV exports** — Transactions, dividends, and interests

### Tax Reporting

Fintrack ships **two layers** of tax reporting:

#### Country-agnostic (always available)
- **Year summary** — Dividends, interests and realized P&L by year
- **Withholdings by country** — Foreign vs. local breakdown for any residency
- **CSV export** — Per-year transactions, dividends and interests

#### Country-specific tax-declaration assistant
- **Fiscal residence in Settings** — Pick your country (`Settings.tax_country`, ISO 3166-1 alpha-2). Default `ES`. The declaration tab only appears when an adapter exists for your country.
- **Spain (Modo Renta)** — Maps your data directly to the AEAT Renta Web boxes (Modelo 100):
  - Interests, dividends (Spanish vs. foreign split), foreign double-taxation deduction (per-country, with the bilateral treaty cap — default 15%, configurable via `Settings.tax_treaty_limits`), capital gains
  - Row-by-row declarable share sales with one-click "Copy row" (Entity / Transmission / Acquisition tab-separated)
  - Final summary card with "Copy all" payload for the whole return
  - Validation warnings — sales without cost basis, dividends without tax country, `gross ≠ net + withholding + fees` mismatches
- **Other countries** — Pluggable. Adding a country only touches its own adapter module. See [ADR-007: Per-Country Tax Adapter Pattern](docs/adr/007-tax-adapter-pattern.md) for the recipe and design rationale.

### Data Management
- **Snapshot scheduling** — Configurable auto-snapshot frequency (15min to 24h)
- **Data retention** — Automated purge of old snapshots (configurable: 1y, 5y, 10y, never)
- **Storage monitoring** — Per-user database space tracking
- **Bulk snapshots** — Update all account balances at once
- **JSON backup/restore** — Full data export and import: settings, assets, accounts and snapshots, operations, splits, dividends and drafts, interests, other income, employers and payslips, savings goals, properties and amortizations (API tokens are never exported). Importing **replaces** all your data with the backup's in one transaction (if anything fails, nothing changes) after a confirmation; operations keep when they were recorded

### Payroll Tracking
- **Digitised payslips** — Track monthly net, gross, Social Security contributions and income tax withheld per employer. Feeds the Spanish Modo Renta tab as "Rendimientos del trabajo".
- **Best-effort PDF parser (experimental)** — Upload a Spanish payslip PDF and Fintrack extracts gross, SS, IRPF, net, base IRPF and employer info to pre-fill the form. Suggestion-only, you always review and confirm before saving. Falls back to manual entry on unrecognised templates or scanned PDFs.
- **Employer registry** — Reusable employer records (name, CIF, SS account) referenced by every payslip. Inline employer creation from the payroll dialog.
- **Soft conciliation** — A `gross − SS − IRPF − net` warning surfaces when the identity breaks (anticipos, embargos, dietas exentas, retribución en especie…), but never blocks saving — real payslips legitimately diverge from that identity.
- See [ADR-008](docs/adr/008-payroll-and-pdf-parser.md) for the full design.

### Security & Auth
- **JWT in httpOnly cookies** — Access + refresh tokens, SameSite=Lax
- **Google OAuth 2.0** — One-click login with automatic account creation
- **Rate limiting** — Per-endpoint throttling (login, register, password change)
- **Multi-tenancy** — Strict owner-based data isolation
- **Personal API tokens** — Read-only or read-write tokens for the MCP server and scripts: hashed at rest, revocable, and unable to delete data (neither `DELETE` nor bulk-delete actions), manage tokens or touch the account

### Real Estate & Mortgage
- **Property tracking** — Current value, purchase price, net equity per property
- **Smart mortgage setup** — Enter loan amount, term (years), rate type (fixed/variable) and rate. Monthly payment, months paid, and outstanding balance auto-calculated from purchase date
- **Interactive amortization table** — Click any row (past or future) to add an early amortization. Choose reduce payment or reduce term per event. Schedule recalculates instantly
- **Multiple amortizations** — Add several events at different months, each cascading into the next
- **Timeline chart** — Balance curve (original vs modified), event markers, current position
- **Payment breakdown** — Principal vs interest stacked bars per month
- **Mortgage summary** — Side-by-side comparison: original vs modified for payment, installments, term, end date, total to pay, total interest, with savings highlighted
- **Amortization persistence** — Events stored in database, optimistic UI updates

### Rental management (Spain)
- **Leases, payments and expenses** — Per property: tenant, dates, monthly rent, deposit and the main-home reduction regime (60 % before 26/05/2023, 50 % general, 70/90 % in stressed areas…); rent payments are other income linked to the lease (so they count for savings); expenses by type (IBI, community, insurance, repairs, interest, utilities, agency, improvements)
- **Tax result to date and projected** — Net rent for the tax return with the Spanish rules: interest + repairs capped at the income (excess carried forward 4 years), year-round costs prorated by days rented, 3 % building depreciation on the higher of cost and cadastral value (without land) plus improvements, 10 % furniture, reduction, empty-days imputation; mortgage interest of the calendar year from the property's mortgage; estimated extra income tax on top of your payslips and what is left in cash
- **Simulator** — Every figure editable, recomputed by the server with the difference against the projection
- **Modo Renta** — "Rendimientos del capital inmobiliario" block with copyable figures per property. See [ADR-012](docs/adr/012-rental-management-and-tax.md)

### Privacy Mode
- **One-click toggle** — Eye icon next to the avatar (top bar on desktop, header on mobile) masks all personal monetary amounts
- **Smart masking** — Only personal amounts hidden (balances, gains, dividends). Public data stays visible: asset prices, percentages, share quantities
- **Persistent** — Stored in cookie, survives page reload

### AI Assistant (MCP)
- **Use Fintrack from Claude** — A local MCP server lets Claude Desktop or Claude Code review your portfolio, operations, dividends and reports, find inconsistencies and, with a write-enabled token, add and fix records (it does not create a dividend, interest or other income that looks like one already recorded, and asks you for the average balance of an interest period instead of estimating it). Edits always show current → new values — with the effect on the position for an operation — and are saved only after you confirm; nothing can be deleted from the assistant, and every edit or deletion, from the app or the assistant, is kept in a change history for 5 years (`CHANGE_HISTORY_RETENTION_DAYS`). See [AI Access (MCP)](#ai-access-mcp)

### Navigation
- **Five areas** — Home, Investments, Income, Net worth and Tax in the sidebar (desktop, each one unfolds its pages) and the bottom bar (mobile); the pages of the current area are tabs at the top
- **Account menu** — Avatar at the top right with profile, settings, language, theme and logout
- **Profile photo** — Add, change or remove it in Profile, framing it yourself (drag, zoom or pinch inside a circle); it shows in the account menu. Cropped in the browser, stored in the database (no media volume) and included in backups
- **Installable app** — Over HTTPS, Chrome on Android offers "Install app": Fintrack opens full screen from its own icon, like a native app (also on desktop Chrome/Edge; on iPhone, Share → Add to Home Screen). It is the same web, so every release reaches it on its own

### Internationalization
- **5 languages** — Spanish, English, German, French, Italian

---

## Quick Start

### Option 1: Docker Compose (development)

```bash
git clone https://github.com/Gonzalez8/Fintrack.git && cd Fintrack
cp .env.example .env
docker compose up
```

| Service | URL |
|---|---|
| App | `http://localhost:3000` |
| API | `http://localhost:8000/api/` |
| Swagger UI | `http://localhost:8000/api/schema/swagger-ui/` |
| Django Admin | `http://localhost:8000/admin/` |

Create a superuser (optional):

```bash
docker compose exec backend python manage.py createsuperuser
```

### Option 2: Production (Pre-built Images)

No source code needed — uses images from GitHub Container Registry.

```bash
mkdir fintrack && cd fintrack
curl -O https://raw.githubusercontent.com/Gonzalez8/Fintrack/main/docker-compose.prod.yml
curl -O https://raw.githubusercontent.com/Gonzalez8/Fintrack/main/.env.production.example
cp .env.production.example .env
# Edit .env with your values (DB_PASSWORD, DJANGO_SECRET_KEY, etc.)
docker compose -f docker-compose.prod.yml up -d
```

The superuser is created automatically on first start (`admin` / `admin` by default — change in `.env`).

> Always set strong, unique values for `DB_PASSWORD`, `DJANGO_SECRET_KEY` and `DJANGO_SUPERUSER_PASSWORD` before deploying.

### Option 3: Portainer

1. In Portainer, go to **Stacks > Add stack**
2. Paste the contents of [`docker-compose.prod.yml`](docker-compose.prod.yml)
3. Add the required [environment variables](#environment-variables)
4. Click **Deploy the stack**

### Option 4: Live Demo (Vercel, with or without backend)

Enabling the demo flag adds a "Try Demo" button on the login page. Clicking it starts a [MSW (Mock Service Worker)](https://mswjs.io/) session with static data — no database needed. Real login and registration still work normally if a backend is configured.

| Vercel Setting | Value |
|---|---|
| Root Directory | `frontend` |
| Build Command | `npm run build` |
| Environment Variable | `NEXT_PUBLIC_DEMO_MODE=true` |

**Test demo locally:**

```bash
cd frontend && NEXT_PUBLIC_DEMO_MODE=true npm run dev
```

> `NEXT_PUBLIC_DEMO_MODE=true` enables the demo button — it does **not** replace real auth. Demo sessions are identified by a `demo: true` flag in the JWT token, so they coexist with real users on the same deployment.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Browser                              │
└──────────────────────────┬──────────────────────────────────┘
                           │
              ┌────────────▼────────────┐
              │      Nginx (port 80)    │  Reverse proxy
              └──┬──────────────────┬───┘
                 │                  │
          /api/* │ /admin/* /static/*  │ /*
          ┌──────▼──────┐    ┌──────▼──────┐
          │  Django 5.1 │    │  Next.js 16 │
          │  Gunicorn   │    │  SSR + BFF  │
          │  Port 8000  │    │  Port 3000  │
          └──┬─────┬───┘    └─────────────┘
             │     │
    ┌────────▼┐  ┌─▼────────┐
    │ Postgres │  │  Redis   │
    │   :5432  │  │  :6379   │
    └──────────┘  └─┬────┬───┘
                    │    │
          ┌─────────▼┐ ┌─▼──────────┐
          │  Celery  │ │ Celery Beat │
          │  Worker  │ │  Scheduler  │
          └──────────┘ └─────────────┘
```

### BFF Pattern

The browser **never** calls the Django API directly. All requests flow through Next.js Route Handlers (`/api/proxy/*`), which:
1. Read JWT from httpOnly cookies
2. Forward the request to Django with the Authorization header
3. Handle token refresh transparently
4. Return the response to the browser

### Rendering Strategy

| Route Group    | Strategy           | Description                        |
| -------------- | ------------------ | ---------------------------------- |
| `(marketing)/` | SSG                | Landing page, static generation    |
| `(auth)/`      | Client Components  | Login, Register forms              |
| `(dashboard)/` | SSR + Streaming    | Server Components + React Suspense |

---

## Security & Authentication

### JWT token flow

```
Browser
  ├── Cookie ──► access token  (httpOnly, SameSite=Lax)
  └── Cookie ──► refresh token (httpOnly, SameSite=Lax)
        │
        └─► POST /api/auth/token/refresh/  ──►  new access token
```

- Refresh token rotates on every use and is blacklisted after rotation (replay-safe).
- All requests attach Bearer token automatically; 401 triggers a single transparent retry.

### Google OAuth2

```
1. Load Google GIS script on login page
2. User clicks "Continue with Google"
3. Google returns an ID token (credential)
4. POST /api/auth/google/ { credential }
5. Backend verifies token with Google's public keys
6. Get or create user by email
7. Issue JWT pair → login complete
```

**Setup:**
1. [Create an OAuth 2.0 Client ID](https://console.cloud.google.com/apis/credentials) (Web application)
2. Add your domain to **Authorized JavaScript origins**
3. Set `GOOGLE_CLIENT_ID=<your-id>` in `.env`

---

## AI Access (MCP)

Fintrack ships an [MCP](https://modelcontextprotocol.io) server (`mcp/`) so an AI assistant — **Claude Desktop** or **Claude Code** — can work with your data: review your portfolio and history, explain figures, spot missing operations, prepare your tax data and, if you allow it, record operations and dividends, add assets and update your account balances for you.

It runs **locally on your computer** and talks to your Fintrack over your own network. Fintrack does **not** need to be exposed to the internet.

```
Claude Desktop / Claude Code ──stdio──▶ fintrack-mcp (your computer) ──HTTP + token──▶ Fintrack backend (:8001)
```

### Setup

**1. Create a token** — In Fintrack go to **Settings → AI access (MCP)**, give it a name and choose its permissions:

| Permission | The assistant can… |
|---|---|
| **Read only** (recommended to start) | Read portfolio, operations, dividends, interests, other income, reports and pending reviews |
| **Read and write** | Also create operations, dividends, interests and other income, record rent payments and rental expenses, accept or dismiss dividend drafts, apply splits, add or edit assets and record account balances |

The token (`ft_…`) is shown **once**, together with the configuration for Claude Code and Claude Desktop already filled in — copy it from there.

**2. Let your computer reach the backend** — The MCP calls the backend directly (port `8001` in `docker-compose.prod.yml`; `http://localhost:8000` in development). Add the address you use to `ALLOWED_HOSTS` in `.env` and restart:

```bash
ALLOWED_HOSTS=your-domain.com,192.168.1.10
docker compose -f docker-compose.prod.yml up -d
```

Then set that address once in **Settings → AI access (MCP) → Connection to your Fintrack**: *Test connection* checks it from your browser and *Save* stores it, so every command the page generates uses it (by default it suggests the web host on port `8001`).

*Behind a reverse proxy* (Nginx Proxy Manager, Traefik, Caddy…): the web host points to the frontend, so give the backend its own host, e.g. `fintrack-api.example.com` → backend port `8001`, add that name to `ALLOWED_HOSTS` and save `https://fintrack-api.example.com` as the backend URL in Settings. Use a **one-level** subdomain if your certificate is a wildcard — `*.example.com` covers `fintrack-api.example.com` but not `api.fintrack.example.com`.

**3. Install [uv](https://docs.astral.sh/uv/)** (it downloads and runs the MCP for you):

```bash
brew install uv            # macOS · see the uv docs for Linux/Windows
```

**4. Connect your assistant**

*Claude Code:*

```bash
claude mcp add fintrack \
  --env FINTRACK_URL=http://192.168.1.10:8001 \
  --env FINTRACK_TOKEN=ft_your_token \
  -- uvx --from "git+https://github.com/Gonzalez8/fintrack@vX.Y.Z#subdirectory=mcp" fintrack-mcp
```

*Claude Desktop* — add to `claude_desktop_config.json` (macOS: `~/Library/Application Support/Claude/`) and restart the app:

```json
{
  "mcpServers": {
    "fintrack": {
      "command": "/opt/homebrew/bin/uvx",
      "args": ["--from", "git+https://github.com/Gonzalez8/fintrack@vX.Y.Z#subdirectory=mcp", "fintrack-mcp"],
      "env": { "FINTRACK_URL": "http://192.168.1.10:8001", "FINTRACK_TOKEN": "ft_your_token" }
    }
  }
}
```

Claude Desktop doesn't inherit your terminal's `PATH`, so the config uses the **full path** to `uvx` (`/opt/homebrew/bin/uvx` for Homebrew on Apple Silicon; run `which uvx` if you installed it differently).

Replace `vX.Y.Z` with **your Fintrack version** (e.g. `v2.14.0`): the MCP is pinned to the same release as your backend so its tools always match your API. The Settings page fills in the exact version for you.

**5. Check it** — In Claude Code run `claude mcp list` (or `/mcp` inside a session): `fintrack` must show as connected. In Claude Desktop the Fintrack tools appear in the tools menu of a new chat. Then ask something simple such as *"What's my portfolio worth?"*.

**Updating** — You don't need to touch the MCP on every Fintrack update; do it when the release notes mention MCP changes. Copy the new command from Settings (Claude Code: `claude mcp remove fintrack` and add it again; Claude Desktop: change the version in the config and restart).

### What to ask

- *"Summarise my portfolio: total value, gain, and the five biggest positions."*
- *"How much bonus did I get in 2025 and what share of my fixed salary is it? What was my effective IRPF?"*
- *"How much have I saved per year, and how much do I invest each month on average?"*
- *"How much have I put into the S&P 500 in total?"*
- *"Review each of my investments for my profile and tell me what you'd keep, review or watch."* (uses your saved profile; asks only what is missing)
- *"Check whether any dividend's share count doesn't match my operations and tell me what could be missing."*
- *"Show me the position history of BYD and explain how I got to 65 shares."*
- *"How much did I receive in dividends in 2025, by country and with the withholding?"*
- *"Which dividends are pending review? Accept the Apple one: paid on 16/11/2026, gross 0.33 €, withholding 0.05 €."* (write token)
- *"I bought 5 Inditex shares today at 42.10 € on Trade Republic with 1 € commission — record it."* (write token)
- *"Add the Vanguard FTSE All-World ETF, ticker VWCE.DE, ISIN IE00BK5BQT80."* (write token)
- *"My balances on the 1st: Trade Republic 1,250 €, MyInvestor 8,400 € — update them."* (write token; saves a snapshot per account)
- *"Record this month's rent of the flat into MyInvestor."* / *"How much do I really spend per month?"* (estimated spending = income − savings)
- *"How much will the flat's rent add to my tax this year, and what is left after costs?"*

It can also cover payslips (salary, bonus, IRPF), monthly and yearly savings, money invested per month or per fund, account balances, savings goals and your mortgage. Ready-made prompts are included: **monthly review**, **payroll and bonus review** and **portfolio analysis**.

### Advisor skill (recommended)

The repository ships a **`fintrack-advisor`** skill that teaches the assistant *how* to answer: which tool fits each question, the definitions Fintrack uses, and a portfolio-review method (concentration, overlapping funds, costs, currency, emergency fund, savings rate, bonus dependence, Spanish tax, mortgage vs investing). Before any opinion or recommendation it reads two portable Markdown files in the folder where the assistant runs: **`PROFILE.md`** (who you are — how you want to be advised, age, housing, horizon, risk tolerance, emergency fund, preferences and limits, how you want things recorded, topics to avoid) and **`FINANCIAL-PLAN.md`** (what you do with the money — goals, strategy, rules for falls, exit plan, roadmap, open questions and a dated decision log); and it keeps **`MEMORY.md`**, a short working memory (how you want it to work, open threads, recent context) so a new conversation knows what the last one left open. They are written in your language; folders from before v2.34 keep `PERFIL.md` and `PLAN-FINANCIERO.md`, used as they are. It creates them from the skill's `templates/` if missing, asks only for what is missing and updates them in the same session when you decide or mention something new. It acts as an advisor: one concrete recommendation with at most one alternative, money split by when it will be needed, tranches with rules for falls. Figures Fintrack already has are never stored in them, and they are never saved in Fintrack or external services — keep them out of git (add them to `.gitignore`).

Each release attaches it as `fintrack-advisor.zip`:

```bash
# Claude Code
curl -L -o /tmp/fintrack-advisor.zip https://github.com/Gonzalez8/fintrack/releases/download/vX.Y.Z/fintrack-advisor.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/fintrack-advisor.zip -d ~/.claude/skills/
```

In Claude Desktop or claude.ai, upload the same ZIP in the *Skills* section of Settings.

### Agent folder kit (Claude Code, Gemini CLI, Codex)

To use Fintrack from the agent you already pay for, each release also attaches **`fintrack-agent-kit.zip`**: a folder with shared instructions (`AGENTS.md`), the advisor skill in `.agents/skills/` (Gemini CLI, Codex) and `.claude/skills/` (Claude Code), the Fintrack MCP already configured for each agent (`.mcp.json`, `.gemini/settings.json`, `.codex/config.toml`, pinned to that release) and a `.gitignore` for your personal files. Unzip it, fill in `.env` with the backend URL and a token, and start your agent inside the folder (terminal, or the Claude app through Claude Code's Remote Control) — it runs with your own account or subscription, with no extra service or API key. Optional extras: **scheduled notices** you set up by asking the agent ("avísame los lunes si algo cae más de un 3 %"), run by cron with a read-only token and waiting for you in the next conversation or sent by Telegram, and **Telegram as your chat** with Claude Code's Telegram plugin. Setup in [mcp/agent-kit/README.md](mcp/agent-kit/README.md); design in [ADR-017](docs/adr/017-agent-folder-kit.md).

The assistant uses Fintrack's own engine (FIFO/LIFO/WAC, splits, tax rules), so figures match the app. It's analysis of your own data, not regulated financial advice.

### Permissions and safety

- **Before every write** your AI client asks for confirmation; the assistant is instructed to show you exactly what it will record.
- **No token can delete** data, change your password or profile, create or revoke tokens, or restore backups — even a read-and-write one. Mistakes are fixed by you in the app.
- **Revoke** a token at any time in Settings → AI access; it stops working immediately. Tokens are stored hashed and show their last use.
- **Privacy:** whatever the assistant reads is sent to the AI provider to answer you. Prefer read-only tokens and revoke the ones you no longer use.

### Troubleshooting

| Message from the assistant | Fix |
|---|---|
| *Cannot connect to Fintrack at …* | Check `FINTRACK_URL` (backend port `8001`, not the web port) and that the server is reachable from your computer |
| *Fintrack refused the request for host …* | Add that host/IP to `ALLOWED_HOSTS` and restart the backend |
| *The Fintrack token was rejected* | The token was revoked or mistyped — create a new one in Settings |
| *This API token is read-only* | Create a read-and-write token if you want the assistant to add records |
| `uvx: command not found` | Install uv (step 3) and restart Claude |
| Claude Desktop: *spawn uvx ENOENT* / server fails to start | Use the full path from `which uvx` as `command` in `claude_desktop_config.json` |
| *SSL: no alternative certificate subject name matches* | The certificate doesn't cover that host — with a wildcard, use a one-level subdomain (see step 2) |

The full list of tools and how to develop the server are in [`mcp/README.md`](mcp/README.md); design rationale in [ADR-010](docs/adr/010-mcp-server-and-api-tokens.md).

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Django 5.1 · Django REST Framework 3.15 · PostgreSQL 16 · Celery 5.3 · Redis 7 |
| **Auth** | djangorestframework-simplejwt · google-auth |
| **Frontend** | Next.js 16 · React 19 · TypeScript 5 · Tailwind CSS v4 · shadcn/ui (Base UI) |
| **State** | TanStack Query 5 (server state) |
| **Charts** | Recharts 3 · Lightweight Charts 5 |
| **i18n** | Custom i18n (es, en, de, fr, it) |
| **Infra** | Docker Compose · GitHub Actions CI · GHCR |
| **API Docs** | drf-spectacular (OpenAPI 3 / Swagger UI) |

---

## Project Structure

```
fintrack/
├── backend/                       Django 5.1 + DRF
│   ├── apps/
│   │   ├── core/                  JWT auth, personal API tokens, base models, health check
│   │   ├── assets/                Assets, accounts, snapshots, settings
│   │   ├── transactions/          Transaction, Dividend, Interest, StockSplit, DividendSuggestion
│   │   ├── portfolio/             Cost basis engine (FIFO/LIFO/WAC)
│   │   ├── reports/               Tax summaries, evolution, savings, goals
│   │   ├── realestate/            Property, Amortization, mortgage simulation
│   │   ├── payroll/               Employer, Payroll, PDF payslip parser
│   │   └── importer/              JSON backup / restore
│   └── config/
│       ├── settings/              base.py · development.py · production.py
│       ├── urls.py
│       └── celery.py
│
├── frontend/                      Next.js 16 App Router
│   └── src/
│       ├── app/
│       │   ├── (marketing)/       Landing page (SSG)
│       │   ├── (auth)/            Login, Register (Client Components)
│       │   ├── (dashboard)/       Protected pages (SSR + Streaming)
│       │   └── api/               BFF Route Handlers (proxy to Django)
│       ├── components/
│       │   ├── ui/                shadcn/ui (Base UI + Tailwind v4)
│       │   └── app/               Domain-specific components
│       ├── lib/                   api-client, utils, mortgage-math, privacy
│       ├── types/                 TypeScript interfaces
│       ├── demo/                  MSW handlers (demo mode)
│       └── i18n/                  Translations (es, en, de, fr, it)
│
├── mcp/                           MCP server (Python, stdio) for AI assistants
│   ├── fintrack_mcp/              server.py (tools) · client.py (API client)
│   └── tests/
│
├── .github/workflows/
│   ├── ci.yml                     Backend, frontend and MCP lint + tests
│   └── docker-publish.yml         Build & push to GHCR
├── docker-compose.yml             Development (6 services)
├── docker-compose.prod.yml        Production (pre-built images from GHCR)
└── .env.example                   Environment variable template
```

---

## API

Interactive docs available at [`/api/schema/swagger-ui/`](http://localhost:8000/api/schema/swagger-ui/) when running locally.

```
# Auth
POST    /api/auth/token/                  Login → { access, user } + httpOnly cookie
POST    /api/auth/token/refresh/          Rotate refresh token → { access }
POST    /api/auth/logout/                 Blacklist token + clear cookie
GET     /api/auth/me/                     Current user
POST    /api/auth/register/               Create account (403 if disabled)
POST    /api/auth/google/                 Google ID-token login / register
GET     /api/auth/profile/                User profile
PUT     /api/auth/profile/                Update username / email
GET     /api/auth/avatar/                 Profile photo (image; ?v=avatar_version to cache)
PUT     /api/auth/avatar/                 Set photo { image: data URL } — JPEG/PNG/WebP ≤ 300 KB
DELETE  /api/auth/avatar/                 Remove photo
POST    /api/auth/change-password/        Change password + rotate JWT

# Personal access tokens (browser session only)
GET     /api/auth/api-tokens/             List active tokens
POST    /api/auth/api-tokens/             Create { name, scope: READ|WRITE } → key shown once
DELETE  /api/auth/api-tokens/{id}/        Revoke

# Data (all owner-scoped; JWT cookie/Bearer or a personal token "Bearer ft_…")
# Lists are paginated: ?page=N&page_size=M (default 50, max 1000)
CRUD    /api/assets/
GET     /api/assets/{id}/price-history/   Yahoo price history (?period=1mo…max)
GET     /api/assets/{id}/position-history/  Operations + splits with shares held after each step
POST    /api/assets/update-prices/        Enqueue → 202 { task_id }
GET     /api/tasks/{task_id}/             Celery task status
CRUD    /api/accounts/
CRUD    /api/account-snapshots/
POST    /api/accounts/bulk-snapshot/
GET/PUT /api/settings/
GET     /api/change-history/          Edits and deletions of financial records (?model=, ?object_id=, ?action=, ?source=, ?since=, ?until=)

CRUD    /api/transactions/
POST    /api/transactions/{id}/preview-update/  Effect of a partial edit on the asset's position, without saving
CRUD    /api/dividends/
CRUD    /api/interests/
CRUD    /api/other-incomes/               Other income (?year=, ?category=, ?account_id=, ?lease=, ?property=, ?search=)
GET     /api/portfolio/
GET     /api/portfolio/rebuild-history/   Days without a portfolio snapshot that a rebuild would add (POST adds them)
GET     /api/portfolio/loss-harvesting/   Positions at a loss and the tax they would save this year (?selected=<asset_id>,…)
GET     /api/portfolio/simulate-sale/     What-if sale (?asset_id=&quantity=&price=&commission=): lots out, gain, tax estimate; records nothing
GET     /api/portfolio/returns/           Annualized return (XIRR) of portfolio and assets vs an index ETF (?benchmark=msci_world|sp500|all_world|none)

CRUD    /api/splits/                      Stock splits (?asset_id=, ?status=PENDING|APPLIED|DISMISSED)
POST    /api/splits/{id}/apply/           Apply a detected split
POST    /api/splits/{id}/dismiss/
POST    /api/splits/detect/               Look up Yahoo splits → PENDING suggestions

GET     /api/dividend-suggestions/        Dividend drafts (?status=, ?asset_id=, ?timing=due|upcoming)
POST    /api/dividend-suggestions/{id}/accept/   Create the Dividend from reviewed figures
POST    /api/dividend-suggestions/{id}/dismiss/
POST    /api/dividend-suggestions/{id}/restore/  Undo a dismissal (back to pending)
POST    /api/dividend-suggestions/dismiss-all/
POST    /api/dividend-suggestions/detect/        { asset_id?, backfill? }

CRUD    /api/leases/                      Rental contracts (?property=)
CRUD    /api/rental-expenses/             Rental expenses (?property=, ?year=, ?category=)
GET     /api/rental/overview/?year=       Rental tax per property, to date and projected (Spain)
POST    /api/rental/simulate/             Recompute one property-year from any figures

CRUD    /api/employers/
CRUD    /api/payrolls/
POST    /api/payrolls/parse-pdf/          Experimental payslip parser (suggestion only)
POST    /api/payrolls/bulk-create/
POST    /api/payrolls/bulk-delete/

GET     /api/reports/year-summary/
GET     /api/reports/patrimonio-evolution/
GET     /api/reports/rv-evolution/
GET     /api/reports/investment-cost-evolution/   Money invested at each month end + monthly change
GET     /api/reports/monthly-savings/
GET     /api/reports/annual-savings/
GET     /api/reports/snapshot-status/         Snapshot schedule + automatic price freshness (prices_updated_at, prices_stale)
GET     /api/reports/tax-declaration/?year=YYYY   Renta Web payload (Modo Renta)

CRUD    /api/savings-goals/
GET     /api/savings-goals/{id}/projection/   Goal progress projection

CRUD    /api/properties/                      Real estate properties
POST    /api/properties/simulate/             Mortgage amortization simulation
CRUD    /api/amortizations/                   Early amortization events (?property=uuid)

GET     /api/storage-info/                    Database space usage

GET     /api/export/transactions.csv
GET     /api/export/dividends.csv
GET     /api/export/interests.csv
GET     /api/backup/export/
POST    /api/backup/import/

GET     /api/health/                      Liveness probe
```

---

## Environment Variables

### Backend (`.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `DB_PASSWORD` | **yes** | — | PostgreSQL password |
| `DJANGO_SECRET_KEY` | **yes** | — | Django secret key |
| `DB_NAME` | | `fintrack` | Database name |
| `DB_USER` | | `fintrack` | Database user |
| `ALLOWED_HOSTS` | | `*` | Comma-separated allowed hostnames. `backend` is added automatically for internal Docker communication. |
| `CORS_ALLOWED_ORIGINS` | | — | Comma-separated allowed origins (e.g., `https://fintrack.example.com`) |
| `CSRF_TRUSTED_ORIGINS` | | same as CORS | Comma-separated CSRF trusted origins (e.g., `https://fintrack.example.com`) |
| `REDIS_URL` | | `redis://redis:6379/0` | Celery broker + result backend |
| `GOOGLE_CLIENT_ID` | | _(empty)_ | Google OAuth2 client ID |
| `ALLOW_REGISTRATION` | | `true` | `false` = admin creates users via Django admin |
| `DJANGO_SUPERUSER_USERNAME` | | `admin` | Initial superuser username |
| `DJANGO_SUPERUSER_PASSWORD` | | `admin` | Initial superuser password |
| `DJANGO_SUPERUSER_EMAIL` | | `admin@fintrack.local` | Initial superuser email |
| `APP_PORT` | | `8080` | Host port for frontend (prod) |

### Frontend

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Public API URL |
| `NEXT_PUBLIC_DEMO_MODE` | `false` | `true` shows "Try Demo" button (coexists with real auth) |
| `DJANGO_INTERNAL_URL` | `http://backend:8000` | Internal Django URL (SSR) |

---

## Development

### Common commands

```bash
# Start all services
docker compose up

# Run backend tests
docker compose exec backend pytest

# TypeScript check
docker compose exec frontend npx tsc --noEmit

# Create migrations
docker compose exec backend python manage.py makemigrations <app>

# Django shell
docker compose exec backend python manage.py shell

# View Celery logs
docker compose logs -f celery_worker
```

### Celery tasks

| Task | Schedule | Description |
|---|---|---|
| `snapshot_all_users_task` | Every 60s | Create portfolio snapshots when due |
| `purge_old_snapshots_task` | Daily | Delete snapshots past retention period |
| `update_prices_task` | On-demand | Fetch prices from Yahoo Finance |

---

## Production Deployment

### Reverse proxy setup (Nginx Proxy Manager)

Point your domain to the frontend container:

| Setting | Value |
|---|---|
| **Domain** | `fintrack.example.com` |
| **Scheme** | `http` |
| **Forward Hostname/IP** | server local IP (e.g., `192.168.1.171`) |
| **Forward Port** | `8080` (or your `APP_PORT`) |
| **Websockets Support** | enabled |
| **SSL** | Let's Encrypt |

The Django admin panel is available at `http://<server-ip>:8001/admin/` (add the IP to `ALLOWED_HOSTS`).

### Startup sequence

The backend container runs automatically on each start:
1. `migrate` — apply database migrations
2. `collectstatic` — collect static files
3. `createsuperuser` — create admin user (skips if already exists)
4. `gunicorn` — start the application server

### Updating

After pushing to `main`, GitHub Actions rebuilds and publishes Docker images to GHCR.

- **Portainer**: Stack → Editor → "Update the stack" with "Re-pull image" enabled
- **CLI**: `docker compose -f docker-compose.prod.yml pull && docker compose -f docker-compose.prod.yml up -d`

### Security settings (automatic when `DEBUG=False`)

- `JWT_AUTH_COOKIE_SECURE = True`
- `SECURE_HSTS_SECONDS = 31536000` (1 year)
- `SECURE_SSL_REDIRECT = True`
- `SESSION_COOKIE_SECURE = True`
- `CSRF_COOKIE_SECURE = True`

### Checklist

- [ ] Set a strong `DJANGO_SECRET_KEY` (50+ random chars)
- [ ] Set `DB_PASSWORD` to a secure value
- [ ] Configure `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`
- [ ] Set `CSRF_TRUSTED_ORIGINS` for your domain (e.g., `https://fintrack.example.com`)
- [ ] Configure `GOOGLE_CLIENT_ID` if using Google login
- [ ] Set `ALLOW_REGISTRATION=false` if single-user
- [ ] Set up SSL termination (NPM, Caddy, Traefik, or cloud LB)
- [ ] Configure backup strategy for PostgreSQL
- [ ] Change `DJANGO_SUPERUSER_PASSWORD`

### Database Backups

```bash
# Manual backup (compressed)
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U fintrack fintrack | gzip > backups/fintrack_$(date +%Y%m%d).sql.gz

# Restore from backup
gunzip -c backups/fintrack_20260315.sql.gz | docker compose -f docker-compose.prod.yml exec -T db psql -U fintrack fintrack
```

**Automated daily backup with 30-day retention** — add to your server's crontab (`crontab -e`):

```
0 3 * * * cd /path/to/fintrack && mkdir -p backups && docker compose -f docker-compose.prod.yml exec -T db pg_dump -U fintrack fintrack | gzip > backups/fintrack_$(date +\%Y\%m\%d).sql.gz && find backups/ -name "fintrack_*.sql.gz" -mtime +30 -delete
```

This runs at 3:00 AM daily, creates a compressed dump (~10-50 MB), and deletes backups older than 30 days.

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Bad Request (400)` | Domain/IP not in `ALLOWED_HOSTS` | Add it to `ALLOWED_HOSTS` env var |
| `400` on login (POST) | `CSRF_TRUSTED_ORIGINS` not set | Set to `https://your-domain.com` |
| `ECONNREFUSED` on login | Backend not ready | Wait — healthcheck has 30s start period |
| `502 Bad Gateway` | Backend crashed | Check logs: `docker logs fintrack-backend-1` |
| Admin login fails | Superuser not created | Verify `DJANGO_SUPERUSER_*` env vars are set |

---

## Documentation

- [Development Guide](docs/DEVELOPMENT.md) — Setup, testing, linting, common tasks
- [Architecture](docs/architecture.md) — C4 diagrams, system design, ADRs
- [Security Policy](docs/SECURITY.md) — Vulnerability reporting, security measures, backups
- [Contributing Guide](docs/CONTRIBUTING.md) — Branch naming, commit conventions, PR requirements
- [Changelog](CHANGELOG.md) — Version history and notable changes

## Contributing

See [CONTRIBUTING.md](docs/CONTRIBUTING.md) for the full guide. Quick summary:

1. Fork the repository
2. Create a feature branch (`git checkout -b feat/amazing-feature`)
3. Write tests for your changes
4. Ensure all CI checks pass (`lint`, `typecheck`, `tests`)
5. Commit using [Conventional Commits](https://www.conventionalcommits.org/)
6. Push and open a Pull Request

### Conventions

- **UI labels** use i18n (es, en, de, fr, it), **code** (variables, comments) in English
- **Money**: Always `Decimal`, never `float`
- **IDs**: UUID via `TimeStampedModel`
- **Multi-tenancy**: Every model has `owner` FK, ViewSets use `OwnedByUserMixin`
- **BFF Pattern**: Browser → Next.js → Django (browser never calls Django directly)

---

## License

[MIT](LICENSE) — free to use, modify and self-host.
