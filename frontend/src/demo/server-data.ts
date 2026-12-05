/**
 * Server-side demo data resolver.
 * Maps Django API paths to static demo data for SSR when IS_DEMO is true.
 * This avoids needing a running Django backend on Vercel.
 */

export async function resolveDemoData<T>(path: string): Promise<T> {
  // Lazy import to avoid bundling demo data when not in demo mode
  const data = await import("./data");

  // Strip query params for matching
  const cleanPath = path.split("?")[0].replace(/\/$/, "");

  const paginatedResponse = <D>(items: D[]) => ({
    count: items.length,
    next: null,
    previous: null,
    results: items,
  });

  const routes: Record<string, unknown> = {
    "/api/auth/me": data.demoUser,
    "/api/auth/profile": { username: data.demoUser.username, email: data.demoUser.email },
    // Demo has no photo storage: uploads are accepted and the initial keeps showing
    "/api/auth/avatar": { avatar_version: null },

    "/api/assets": paginatedResponse(data.demoAssets),
    "/api/accounts": paginatedResponse(data.demoAccounts),
    "/api/account-snapshots": paginatedResponse([]),

    "/api/transactions": paginatedResponse(data.demoTransactions),
    "/api/dividends": paginatedResponse(data.demoDividends),
    "/api/interests": paginatedResponse(data.demoInterests),
    "/api/other-incomes": paginatedResponse(data.demoOtherIncomes),
    "/api/leases": paginatedResponse(data.demoLeases),
    "/api/rental-expenses": paginatedResponse(data.demoRentalExpenses),
    "/api/rental/overview": data.demoRentalOverview,
    // The demo cannot recompute: any simulation answers with the projection
    "/api/rental/simulate": data.demoRentalOverview.properties[0].projected.result,
    "/api/splits": paginatedResponse([]),
    "/api/dividend-suggestions": paginatedResponse([]),
    "/api/auth/api-tokens": paginatedResponse([]),
    "/api/dividend-suggestions/detect": { created: [] },
    "/api/splits/detect": { created: [] },

    "/api/portfolio/returns": data.demoReturns,
    "/api/portfolio/rebuild-history": { method: "FIFO", days: 0, first_date: null, last_date: null, lowest: null, assets: [], purged_before: null, created: 0, batch_id: null },
    "/api/portfolio/loss-harvesting": { date: "2026-03-07", method: "FIFO", positions: [], tax: null },
    "/api/portfolio": data.demoPortfolio,

    "/api/reports/year-summary": data.demoYearSummary,
    "/api/reports/patrimonio-evolution": data.demoPatrimonioEvolution,
    "/api/reports/rv-evolution": data.demoRVEvolution,
    "/api/reports/investment-cost-evolution": data.demoInvestmentCostEvolution,
    "/api/reports/monthly-savings": { months: data.demoMonthlySavings, stats: data.demoMonthlySavingsStats, open_month: null },
    "/api/reports/snapshot-status": data.demoSnapshotStatus,
    "/api/reports/annual-savings": data.demoAnnualSavings,
    "/api/savings-goals": paginatedResponse(data.demoSavingsGoals),

    "/api/properties": paginatedResponse(data.demoProperties),
    "/api/properties/simulate": data.demoSimulationResult,
    "/api/amortizations": paginatedResponse(data.demoAmortizations),

    "/api/settings": data.demoSettings,
    "/api/storage-info": { total_mb: 12.4, tables: [] },
    "/api/health": { status: "ok" },
  };

  // Routes whose answer depends on the query string
  const query = new URLSearchParams(path.split("?")[1] ?? "");
  if (cleanPath === "/api/portfolio/simulate-sale") return data.demoSaleSimulation(query) as T;
  const year = query.get("year");
  const assetId = query.get("asset_id");
  if ((year || assetId) && (cleanPath === "/api/dividends" || cleanPath === "/api/interests")) {
    const items: { date?: string; date_end?: string; asset?: string }[] =
      cleanPath === "/api/dividends" ? data.demoDividends : data.demoInterests;
    return paginatedResponse(
      items.filter(
        (it) => (!year || (it.date ?? it.date_end ?? "").startsWith(year)) && (!assetId || it.asset === assetId),
      ),
    ) as T;
  }

  // Direct match
  if (cleanPath in routes) {
    return routes[cleanPath] as T;
  }

  // Pattern matching for parameterized routes
  if (/^\/api\/assets\/[^/]+\/position-history/.test(cleanPath)) {
    return { quantity: "0", events: [] } as T;
  }
  if (/^\/api\/assets\/[^/]+\/price-history/.test(cleanPath)) {
    const id = cleanPath.split("/")[3];
    return data.getDemoPriceHistory(id) as T;
  }
  if (/^\/api\/assets\/[^/]+/.test(cleanPath)) {
    const id = cleanPath.split("/")[3];
    return (data.demoAssets.find((a) => a.id === id) ?? data.demoAssets[0]) as T;
  }
  if (/^\/api\/savings-goals\/[^/]+\/projection/.test(cleanPath)) {
    return data.demoSavingsProjection as T;
  }
  if (/^\/api\/savings-goals\/[^/]+/.test(cleanPath)) {
    const id = cleanPath.split("/")[3];
    return (data.demoSavingsGoals.find((g) => g.id === id) ?? data.demoSavingsGoals[0]) as T;
  }
  if (/^\/api\/properties\/[^/]+/.test(cleanPath)) {
    const id = cleanPath.split("/")[3];
    return (data.demoProperties.find((p) => p.id === id) ?? data.demoProperties[0]) as T;
  }
  if (/^\/api\/tasks\//.test(cleanPath)) {
    return { task_id: "demo", status: "SUCCESS", result: { updated: 8 } } as T;
  }

  // Fallback: return empty object
  return {} as T;
}
