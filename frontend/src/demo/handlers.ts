import { http, HttpResponse, delay } from "msw";

import {
  demoReturns,
  demoSaleSimulation,
  demoUser,
  demoAssets,
  demoAccounts,
  demoTransactions,
  demoDividends,
  demoInterests,
  demoOtherIncomes,
  demoLeases,
  demoRentalExpenses,
  demoRentalOverview,
  demoPortfolio,
  demoYearSummary,
  demoPatrimonioEvolution,
  demoRVEvolution,
  demoInvestmentCostEvolution,
  demoMonthlySavings,
  demoMonthlySavingsStats,
  demoSnapshotStatus,
  demoAnnualSavings,
  demoSavingsGoals,
  demoSavingsProjection,
  demoSettings,
  getDemoPriceHistory,
  demoProperties,
  demoAmortizations,
  demoSimulationResult,
  demoEmployers,
  demoPayrolls,
} from "./data";

// Fake JWT that won't be rejected by middleware — three base64url segments,
// exp set to year 2099 (epoch 4102444800).
const FAKE_ACCESS_TOKEN = [
  btoa(JSON.stringify({ alg: "HS256", typ: "JWT" })),
  btoa(
    JSON.stringify({
      user_id: 1,
      username: demoUser.username,
      exp: 4102444800,
      iat: Math.floor(Date.now() / 1000),
      demo: true,
    })
  ),
  "demo-sig",
]
  .map((s) => s.replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_"))
  .join(".");

const FAKE_REFRESH_TOKEN = [
  btoa(JSON.stringify({ alg: "HS256", typ: "JWT" })),
  btoa(
    JSON.stringify({
      token_type: "refresh",
      user_id: 1,
      exp: 4102444800,
      iat: Math.floor(Date.now() / 1000),
      demo: true,
    })
  ),
  "demo-ref-sig",
]
  .map((s) => s.replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_"))
  .join(".");

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function paginated<T>(items: T[]) {
  return { count: items.length, next: null, previous: null, results: items };
}

function cookieHeaders() {
  return {
    "Set-Cookie": [
      `access_token=${FAKE_ACCESS_TOKEN}; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400`,
      `refresh_token=${FAKE_REFRESH_TOKEN}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800`,
    ].join(", "),
  };
}

// ---------------------------------------------------------------------------
// Auth handlers — /api/auth/*
// ---------------------------------------------------------------------------

const authHandlers = [
  http.post("/api/auth/token/", async () => {
    await delay(200);
    return HttpResponse.json(
      { access: FAKE_ACCESS_TOKEN, user: demoUser },
      { headers: cookieHeaders() }
    );
  }),

  http.post("/api/auth/token/refresh/", async () => {
    await delay(200);
    return HttpResponse.json(
      { access: FAKE_ACCESS_TOKEN },
      { headers: cookieHeaders() }
    );
  }),

  http.post("/api/auth/logout/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.get("/api/auth/me/", async () => {
    await delay(200);
    return HttpResponse.json(demoUser);
  }),

  http.post("/api/auth/google/", async () => {
    await delay(200);
    return HttpResponse.json(
      { access: FAKE_ACCESS_TOKEN, user: demoUser },
      { headers: cookieHeaders() }
    );
  }),

  http.post("/api/auth/register/", async () => {
    await delay(200);
    return HttpResponse.json(
      { access: FAKE_ACCESS_TOKEN, user: demoUser },
      { headers: cookieHeaders() }
    );
  }),

  http.get("/api/auth/profile/", async () => {
    await delay(200);
    return HttpResponse.json({
      username: demoUser.username,
      email: demoUser.email,
    });
  }),

  http.put("/api/auth/profile/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.put("/api/auth/avatar/", async () => {
    await delay(200);
    return HttpResponse.json({ avatar_version: null });
  }),

  http.delete("/api/auth/avatar/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.post("/api/auth/change-password/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),
];

// ---------------------------------------------------------------------------
// Proxy handlers — /api/proxy/*
// ---------------------------------------------------------------------------

const proxyHandlers = [
  // ---- Assets ----
  http.get("/api/proxy/assets/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoAssets));
  }),

  http.post("/api/proxy/assets/", async () => {
    await delay(200);
    return HttpResponse.json(demoAssets[0]);
  }),

  http.put("/api/proxy/assets/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/assets/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.post("/api/proxy/assets/update-prices/", async () => {
    await delay(200);
    return HttpResponse.json({ task_id: "demo-task-1", status: "queued" });
  }),

  http.get("/api/proxy/assets/:id/price-history/", async ({ params }) => {
    await delay(200);
    return HttpResponse.json(getDemoPriceHistory(params.id as string));
  }),

  http.post("/api/proxy/assets/:id/set-price/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  // ---- Accounts ----
  http.get("/api/proxy/accounts/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoAccounts));
  }),

  http.post("/api/proxy/accounts/", async () => {
    await delay(200);
    return HttpResponse.json(demoAccounts[0]);
  }),

  http.put("/api/proxy/accounts/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/accounts/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.post("/api/proxy/accounts/bulk-snapshot/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.get("/api/proxy/account-snapshots/", async () => {
    await delay(200);
    return HttpResponse.json(paginated([]));
  }),

  // ---- Transactions ----
  http.get("/api/proxy/transactions/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoTransactions));
  }),

  http.post("/api/proxy/transactions/", async () => {
    await delay(200);
    return HttpResponse.json(demoTransactions[0]);
  }),

  http.put("/api/proxy/transactions/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/transactions/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  // ---- Dividends ----
  http.get("/api/proxy/dividends/", async ({ request }) => {
    await delay(200);
    const params = new URL(request.url).searchParams;
    const assetId = params.get("asset_id");
    const year = params.get("year");
    return HttpResponse.json(
      paginated(
        demoDividends.filter((d) => (!assetId || d.asset === assetId) && (!year || d.date.startsWith(year))),
      ),
    );
  }),

  http.post("/api/proxy/dividends/", async () => {
    await delay(200);
    return HttpResponse.json(demoDividends[0]);
  }),

  http.put("/api/proxy/dividends/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/dividends/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  // ---- Interests ----
  http.get("/api/proxy/interests/", async ({ request }) => {
    await delay(200);
    const year = new URL(request.url).searchParams.get("year");
    return HttpResponse.json(paginated(year ? demoInterests.filter((i) => i.date_end.startsWith(year)) : demoInterests));
  }),

  http.post("/api/proxy/interests/", async () => {
    await delay(200);
    return HttpResponse.json(demoInterests[0]);
  }),

  http.put("/api/proxy/interests/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/interests/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  // ---- Other income ----
  http.get("/api/proxy/other-incomes/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoOtherIncomes));
  }),

  http.post("/api/proxy/other-incomes/", async () => {
    await delay(200);
    return HttpResponse.json(demoOtherIncomes[0]);
  }),

  http.put("/api/proxy/other-incomes/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/other-incomes/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.get("/api/proxy/assets/:id/position-history/", async () => {
    await delay(200);
    return HttpResponse.json({ quantity: "0", events: [] });
  }),

  // ---- API tokens (MCP) ----
  http.get("/api/proxy/auth/api-tokens/", async () => {
    await delay(200);
    return HttpResponse.json(paginated([]));
  }),

  http.post("/api/proxy/auth/api-tokens/", async () => {
    await delay(200);
    return HttpResponse.json(
      {
        id: "demo-token",
        name: "Claude",
        scope: "READ",
        key_prefix: "ft_demo000",
        created_at: new Date().toISOString(),
        last_used_at: null,
        key: "ft_demo0000000000000000000000000000000000000",
      },
      { status: 201 },
    );
  }),

  // ---- Dividend drafts ----
  http.get("/api/proxy/dividend-suggestions/", async () => {
    await delay(200);
    return HttpResponse.json(paginated([]));
  }),

  http.post("/api/proxy/dividend-suggestions/detect/", async () => {
    await delay(400);
    return HttpResponse.json({ created: [] });
  }),

  http.post("/api/proxy/dividend-suggestions/dismiss-all/", async () => {
    await delay(200);
    return HttpResponse.json({ dismissed: 0 });
  }),

  http.post("/api/proxy/dividend-suggestions/:id/:action/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  // ---- Stock splits ----
  http.get("/api/proxy/splits/", async () => {
    await delay(200);
    return HttpResponse.json(paginated([]));
  }),

  http.post("/api/proxy/splits/detect/", async () => {
    await delay(400);
    return HttpResponse.json({ created: [] });
  }),

  http.post("/api/proxy/splits/:id/:action/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.post("/api/proxy/splits/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.patch("/api/proxy/splits/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),

  http.delete("/api/proxy/splits/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  // ---- Employers ----
  http.get("/api/proxy/employers/", async () => {
    await delay(150);
    return HttpResponse.json(paginated(demoEmployers));
  }),
  http.post("/api/proxy/employers/", async ({ request }) => {
    await delay(150);
    const body = (await request.json()) as Record<string, string>;
    return HttpResponse.json(
      {
        id: "f1000000-0099-4000-f000-000000000099",
        name: body.name ?? "",
        cif: body.cif ?? "",
        ss_account: body.ss_account ?? "",
        address: body.address ?? "",
        notes: body.notes ?? "",
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
      { status: 201 },
    );
  }),
  http.put("/api/proxy/employers/:id/", async () => {
    await delay(150);
    return HttpResponse.json({ ok: true });
  }),
  http.delete("/api/proxy/employers/:id/", async () => {
    await delay(150);
    return new HttpResponse(null, { status: 204 });
  }),

  // ---- Payrolls ----
  http.get("/api/proxy/payrolls/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoPayrolls));
  }),
  http.post("/api/proxy/payrolls/", async () => {
    await delay(200);
    return HttpResponse.json(demoPayrolls[0], { status: 201 });
  }),
  http.put("/api/proxy/payrolls/:id/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true });
  }),
  http.delete("/api/proxy/payrolls/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),
  // PDF parser is not available in demo mode — always return 422 so the
  // frontend gracefully falls back to manual entry.
  http.post("/api/proxy/payrolls/parse-pdf/", async () => {
    await delay(150);
    return HttpResponse.json(
      {
        detail:
          "PDF parser no disponible en modo demo. Rellena los campos manualmente.",
      },
      { status: 422 },
    );
  }),

  // ---- Portfolio ----
  // The demo history is already complete: nothing to rebuild
  http.get("/api/proxy/portfolio/rebuild-history/", async () => {
    await delay(200);
    return HttpResponse.json({ method: "FIFO", days: 0, first_date: null, last_date: null, lowest: null, assets: [], purged_before: null, created: 0, batch_id: null });
  }),
  http.post("/api/proxy/portfolio/rebuild-history/", async () => {
    await delay(200);
    return HttpResponse.json({ method: "FIFO", days: 0, first_date: null, last_date: null, lowest: null, assets: [], purged_before: null, created: 0, batch_id: null }, { status: 201 });
  }),

  // No loss-harvesting card in the demo (no tax estimate)
  http.get("/api/proxy/portfolio/loss-harvesting/", async () => {
    await delay(200);
    return HttpResponse.json({ date: "2026-03-07", method: "FIFO", positions: [], tax: null });
  }),

  http.get("/api/proxy/portfolio/simulate-sale/", async ({ request }) => {
    await delay(200);
    return HttpResponse.json(demoSaleSimulation(new URL(request.url).searchParams));
  }),

  http.get("/api/proxy/portfolio/returns/", async () => {
    await delay(200);
    return HttpResponse.json(demoReturns);
  }),

  http.get("/api/proxy/portfolio/", async () => {
    await delay(200);
    return HttpResponse.json(demoPortfolio);
  }),

  // ---- Reports ----
  http.get("/api/proxy/reports/year-summary/", async () => {
    await delay(200);
    return HttpResponse.json(demoYearSummary);
  }),

  http.get("/api/proxy/reports/patrimonio-evolution/", async () => {
    await delay(200);
    return HttpResponse.json(demoPatrimonioEvolution);
  }),

  http.get("/api/proxy/reports/rv-evolution/", async () => {
    await delay(200);
    return HttpResponse.json(demoRVEvolution);
  }),

  http.get("/api/proxy/reports/investment-cost-evolution/", async () => {
    await delay(200);
    return HttpResponse.json(demoInvestmentCostEvolution);
  }),

  http.get("/api/proxy/reports/monthly-savings/", async () => {
    await delay(200);
    return HttpResponse.json({ months: demoMonthlySavings, stats: demoMonthlySavingsStats, open_month: null });
  }),

  http.get("/api/proxy/reports/annual-savings/", async () => {
    await delay(200);
    return HttpResponse.json(demoAnnualSavings);
  }),

  http.get("/api/proxy/reports/snapshot-status/", async () => {
    await delay(200);
    return HttpResponse.json(demoSnapshotStatus);
  }),

  // ---- Savings Goals ----
  http.get("/api/proxy/savings-goals/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoSavingsGoals));
  }),

  http.post("/api/proxy/savings-goals/", async () => {
    await delay(200);
    return HttpResponse.json(demoSavingsGoals[0], { status: 201 });
  }),

  http.put("/api/proxy/savings-goals/:id/", async () => {
    await delay(200);
    return HttpResponse.json(demoSavingsGoals[0]);
  }),

  http.delete("/api/proxy/savings-goals/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.get("/api/proxy/savings-goals/:id/projection/", async () => {
    await delay(300);
    return HttpResponse.json(demoSavingsProjection);
  }),

  // ---- Properties ----
  http.get("/api/proxy/properties/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoProperties));
  }),

  http.post("/api/proxy/properties/", async () => {
    await delay(200);
    return HttpResponse.json(demoProperties[0], { status: 201 });
  }),

  http.put("/api/proxy/properties/:id/", async () => {
    await delay(200);
    return HttpResponse.json(demoProperties[0]);
  }),

  http.delete("/api/proxy/properties/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  http.post("/api/proxy/properties/simulate/", async () => {
    await delay(300);
    return HttpResponse.json(demoSimulationResult);
  }),

  // ---- Amortizations ----
  // ---- Rental ----
  http.get("/api/proxy/leases/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoLeases));
  }),
  http.post("/api/proxy/leases/", async () => HttpResponse.json(demoLeases[0])),
  http.put("/api/proxy/leases/:id/", async () => HttpResponse.json(demoLeases[0])),
  http.delete("/api/proxy/leases/:id/", async () => new HttpResponse(null, { status: 204 })),
  http.get("/api/proxy/rental-expenses/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoRentalExpenses));
  }),
  http.post("/api/proxy/rental-expenses/", async () => HttpResponse.json(demoRentalExpenses[0])),
  http.put("/api/proxy/rental-expenses/:id/", async () => HttpResponse.json(demoRentalExpenses[0])),
  http.delete("/api/proxy/rental-expenses/:id/", async () => new HttpResponse(null, { status: 204 })),
  http.get("/api/proxy/rental/overview/", async () => {
    await delay(200);
    return HttpResponse.json(demoRentalOverview);
  }),
  // The demo cannot recompute: it answers with the projection for any figures
  http.post("/api/proxy/rental/simulate/", async () =>
    HttpResponse.json(demoRentalOverview.properties[0].projected.result),
  ),
  http.patch("/api/proxy/properties/:id/", async () => HttpResponse.json({ ok: true })),

  http.get("/api/proxy/amortizations/", async () => {
    await delay(200);
    return HttpResponse.json(paginated(demoAmortizations));
  }),

  http.post("/api/proxy/amortizations/", async () => {
    await delay(200);
    return HttpResponse.json(demoAmortizations[0], { status: 201 });
  }),

  http.put("/api/proxy/amortizations/:id/", async () => {
    await delay(200);
    return HttpResponse.json(demoAmortizations[0]);
  }),

  http.delete("/api/proxy/amortizations/:id/", async () => {
    await delay(200);
    return new HttpResponse(null, { status: 204 });
  }),

  // ---- Settings ----
  http.get("/api/proxy/settings/", async () => {
    await delay(200);
    return HttpResponse.json(demoSettings);
  }),

  http.put("/api/proxy/settings/", async () => {
    await delay(200);
    return HttpResponse.json(demoSettings);
  }),

  // ---- Tasks ----
  http.get("/api/proxy/tasks/:taskId/", async ({ params }) => {
    await delay(200);
    return HttpResponse.json({
      task_id: params.taskId,
      status: "SUCCESS",
      result: { updated: 8 },
    });
  }),

  // ---- Health ----
  http.get("/api/proxy/health/", async () => {
    await delay(200);
    return HttpResponse.json({ status: "ok" });
  }),

  // ---- Storage info ----
  http.get("/api/proxy/storage-info/", async () => {
    await delay(200);
    return HttpResponse.json({
      total_mb: 12.4,
      tables: [
        { table: "transactions_transaction", size_mb: 4.2 },
        { table: "assets_asset", size_mb: 2.1 },
        { table: "assets_portfoliosnapshot", size_mb: 3.8 },
        { table: "transactions_dividend", size_mb: 1.1 },
        { table: "transactions_interest", size_mb: 0.6 },
        { table: "assets_account", size_mb: 0.4 },
        { table: "core_user", size_mb: 0.2 },
      ],
    });
  }),

  // ---- Backup / Export ----
  http.get("/api/proxy/backup/export/", async () => {
    await delay(200);
    return HttpResponse.json({
      version: "2.0",
      exported_at: new Date().toISOString(),
      assets: demoAssets,
      accounts: demoAccounts,
      transactions: demoTransactions,
      dividends: demoDividends,
      interests: demoInterests,
      other_incomes: demoOtherIncomes,
      employers: demoEmployers,
      payrolls: demoPayrolls,
      settings: demoSettings,
    });
  }),

  http.post("/api/proxy/backup/import/", async () => {
    await delay(200);
    return HttpResponse.json({ ok: true, imported: true });
  }),

  http.get("/api/proxy/export/transactions.csv", async () => {
    await delay(200);
    return new HttpResponse(
      "date,asset,type,shares,price,total\n2025-01-15,AAPL,BUY,10,185.50,1855.00\n2025-02-20,MSFT,BUY,5,410.25,2051.25\n",
      { headers: { "Content-Type": "text/csv" } }
    );
  }),

  http.get("/api/proxy/export/dividends.csv", async () => {
    await delay(200);
    return new HttpResponse(
      "date,asset,gross,tax,net\n2025-03-15,AAPL,25.00,4.75,20.25\n2025-06-15,MSFT,18.50,3.52,14.98\n",
      { headers: { "Content-Type": "text/csv" } }
    );
  }),

  http.get("/api/proxy/export/interests.csv", async () => {
    await delay(200);
    return new HttpResponse(
      "date,account,gross,tax,net\n2025-01-31,MyBank Savings,45.00,8.55,36.45\n2025-02-28,MyBank Savings,42.30,8.04,34.26\n",
      { headers: { "Content-Type": "text/csv" } }
    );
  }),
];

// ---------------------------------------------------------------------------
// Combined export
// ---------------------------------------------------------------------------

export const handlers = [...authHandlers, ...proxyHandlers];
