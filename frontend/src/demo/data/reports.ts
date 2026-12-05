import type {
  YearSummary,
  PatrimonioPoint,
  RVEvolutionPoint,
  MonthlySavingsPoint,
  MonthlySavingsStats,
  SnapshotStatus,
  AnnualSavingsPoint,
  SavingsGoal,
  SavingsProjection,
  InvestmentCostPoint,
} from "@/types";
import { demoTransactions } from "./transactions";

// ── Year Summary ────────────────────────────────────────────────────
// Dividends/interests match individual records. Realized PnL derived from FIFO sells.
export const demoYearSummary: YearSummary[] = [
  {
    year: 2023,
    dividends_gross: "34.56",
    dividends_tax: "5.18",
    dividends_tax_domestic: "0.00",
    dividends_net: "29.38",
    interests_gross: "25.55",
    interests_net: "20.69",
    realized_pnl: "0.00",
    payroll_gross: "32400.00",
    payroll_net: "24600.00",
    total_income: "50.07",
    total_with_payroll: "24650.07",
  },
  {
    year: 2024,
    dividends_gross: "95.40",
    dividends_tax: "8.01",
    dividends_tax_domestic: "0.00",
    dividends_net: "87.39",
    interests_gross: "38.25",
    interests_net: "30.99",
    realized_pnl: "813.17",
    payroll_gross: "34800.00",
    payroll_net: "26200.00",
    total_income: "931.55",
    total_with_payroll: "27131.55",
  },
  {
    year: 2025,
    dividends_gross: "91.85",
    dividends_tax: "3.43",
    dividends_tax_domestic: "0.00",
    dividends_net: "88.42",
    interests_gross: "46.20",
    interests_net: "37.42",
    realized_pnl: "662.82",
    payroll_gross: "37200.00",
    payroll_net: "27900.00",
    total_income: "788.66",
    total_with_payroll: "28688.66",
  },
  {
    year: 2026,
    dividends_gross: "22.10",
    dividends_tax: "3.32",
    dividends_tax_domestic: "0.00",
    dividends_net: "18.78",
    interests_gross: "14.60",
    interests_net: "11.83",
    realized_pnl: "0.00",
    payroll_gross: "9600.00",
    payroll_net: "7150.00",
    total_income: "30.61",
    total_with_payroll: "7180.61",
  },
];

// ── Patrimonio Evolution (monthly, Jan 2023 – Feb 2026) ─────────────
// cash = BBVA checking account balance
// investments = total market value of all holdings
// investment_pnl = investments - cost_basis (unrealized P&L)
// Cost basis only changes when transactions (buy/sell) occur.
export const demoPatrimonioEvolution: PatrimonioPoint[] = [
  { month: "2023-01", cash: "4800.00", investments: "3640.00", investment_pnl: "75.75", renta_variable: "3640.00", renta_fija: "0.00" },
  { month: "2023-02", cash: "4820.00", investments: "7550.00", investment_pnl: "161.70", renta_variable: "7550.00", renta_fija: "0.00" },
  { month: "2023-03", cash: "4850.00", investments: "12180.00", investment_pnl: "288.70", renta_variable: "12180.00", renta_fija: "0.00" },
  { month: "2023-04", cash: "4870.00", investments: "18490.00", investment_pnl: "653.10", renta_variable: "18490.00", renta_fija: "0.00" },
  { month: "2023-05", cash: "4890.00", investments: "18920.00", investment_pnl: "1083.10", renta_variable: "18920.00", renta_fija: "0.00" },
  { month: "2023-06", cash: "4910.00", investments: "20560.00", investment_pnl: "1323.64", renta_variable: "20560.00", renta_fija: "0.00" },
  { month: "2023-07", cash: "4930.00", investments: "22850.00", investment_pnl: "1681.44", renta_variable: "22850.00", renta_fija: "0.00" },
  { month: "2023-08", cash: "4950.00", investments: "21890.00", investment_pnl: "721.44", renta_variable: "21890.00", renta_fija: "0.00" },
  { month: "2023-09", cash: "4970.00", investments: "24290.00", investment_pnl: "896.44", renta_variable: "24290.00", renta_fija: "0.00" },
  { month: "2023-10", cash: "4990.00", investments: "28610.00", investment_pnl: "650.44", renta_variable: "28610.00", renta_fija: "0.00" },
  { month: "2023-11", cash: "5010.00", investments: "30450.00", investment_pnl: "2490.44", renta_variable: "30450.00", renta_fija: "0.00" },
  { month: "2023-12", cash: "5020.00", investments: "31540.00", investment_pnl: "3580.44", renta_variable: "31540.00", renta_fija: "0.00" },
  { month: "2024-01", cash: "5040.00", investments: "33280.00", investment_pnl: "3220.24", renta_variable: "33280.00", renta_fija: "0.00" },
  { month: "2024-02", cash: "5060.00", investments: "34560.00", investment_pnl: "4500.24", renta_variable: "34560.00", renta_fija: "0.00" },
  { month: "2024-03", cash: "5080.00", investments: "38220.00", investment_pnl: "4658.44", renta_variable: "38220.00", renta_fija: "0.00" },
  { month: "2024-04", cash: "5090.00", investments: "36350.00", investment_pnl: "4214.14", renta_variable: "36350.00", renta_fija: "0.00" },
  { month: "2024-05", cash: "5100.00", investments: "41180.00", investment_pnl: "5212.44", renta_variable: "41180.00", renta_fija: "0.00" },
  { month: "2024-06", cash: "5110.00", investments: "42350.00", investment_pnl: "6382.44", renta_variable: "42350.00", renta_fija: "0.00" },
  { month: "2024-07", cash: "5120.00", investments: "42020.00", investment_pnl: "6840.02", renta_variable: "42020.00", renta_fija: "0.00" },
  { month: "2024-08", cash: "5130.00", investments: "43780.00", investment_pnl: "7510.60", renta_variable: "43780.00", renta_fija: "0.00" },
  { month: "2024-09", cash: "5140.00", investments: "48150.00", investment_pnl: "7560.60", renta_variable: "48150.00", renta_fija: "0.00" },
  { month: "2024-10", cash: "5150.00", investments: "49320.00", investment_pnl: "8730.60", renta_variable: "49320.00", renta_fija: "0.00" },
  { month: "2024-11", cash: "5160.00", investments: "51280.00", investment_pnl: "10690.60", renta_variable: "51280.00", renta_fija: "0.00" },
  { month: "2024-12", cash: "5170.00", investments: "52450.00", investment_pnl: "11860.60", renta_variable: "52450.00", renta_fija: "0.00" },
  { month: "2025-01", cash: "5180.00", investments: "54180.00", investment_pnl: "11223.60", renta_variable: "54180.00", renta_fija: "0.00" },
  { month: "2025-02", cash: "5190.00", investments: "51350.00", investment_pnl: "9706.78", renta_variable: "51350.00", renta_fija: "0.00" },
  { month: "2025-03", cash: "5195.00", investments: "54620.00", investment_pnl: "10325.53", renta_variable: "54620.00", renta_fija: "0.00" },
  { month: "2025-04", cash: "5200.00", investments: "52980.00", investment_pnl: "8685.53", renta_variable: "52980.00", renta_fija: "0.00" },
  { month: "2025-05", cash: "5210.00", investments: "56440.00", investment_pnl: "10066.53", renta_variable: "56440.00", renta_fija: "0.00" },
  { month: "2025-06", cash: "5215.00", investments: "61250.00", investment_pnl: "11228.53", renta_variable: "61250.00", renta_fija: "0.00" },
  { month: "2025-07", cash: "5220.00", investments: "59820.00", investment_pnl: "9798.53", renta_variable: "59820.00", renta_fija: "0.00" },
  { month: "2025-08", cash: "5225.00", investments: "60540.00", investment_pnl: "10518.53", renta_variable: "60540.00", renta_fija: "0.00" },
  { month: "2025-09", cash: "5230.00", investments: "61980.00", investment_pnl: "11958.53", renta_variable: "61980.00", renta_fija: "0.00" },
  { month: "2025-10", cash: "5233.00", investments: "63150.00", investment_pnl: "13128.53", renta_variable: "63150.00", renta_fija: "0.00" },
  { month: "2025-11", cash: "5238.00", investments: "65020.00", investment_pnl: "14998.53", renta_variable: "65020.00", renta_fija: "0.00" },
  { month: "2025-12", cash: "5243.18", investments: "66691.30", investment_pnl: "16669.83", renta_variable: "66691.30", renta_fija: "0.00" },
  { month: "2026-01", cash: "5243.18", investments: "67350.00", investment_pnl: "17328.53", renta_variable: "67350.00", renta_fija: "0.00" },
  { month: "2026-02", cash: "5243.18", investments: "66691.30", investment_pnl: "16669.83", renta_variable: "66691.30", renta_fija: "0.00" },
];

// ── RV (Renta Variable) Evolution ───────────────────────────────────
// cost = cumulative cost basis (only changes on buy/sell months)
// value = market value (fluctuates monthly)
// pnl = value - cost
export const demoRVEvolution: RVEvolutionPoint[] = [
  { captured_at: "2023-01", value: "3640.00", cost: "3564.25", pnl: "75.75" },
  { captured_at: "2023-02", value: "7550.00", cost: "7388.30", pnl: "161.70" },
  { captured_at: "2023-03", value: "12180.00", cost: "11891.30", pnl: "288.70" },
  { captured_at: "2023-04", value: "18490.00", cost: "17836.90", pnl: "653.10" },
  { captured_at: "2023-05", value: "18920.00", cost: "17836.90", pnl: "1083.10" },
  { captured_at: "2023-06", value: "20560.00", cost: "19236.36", pnl: "1323.64" },
  { captured_at: "2023-07", value: "22850.00", cost: "21168.56", pnl: "1681.44" },
  { captured_at: "2023-08", value: "20690.00", cost: "21168.56", pnl: "-478.56" },
  { captured_at: "2023-09", value: "24290.00", cost: "23393.56", pnl: "896.44" },
  { captured_at: "2023-10", value: "27410.00", cost: "27959.56", pnl: "-549.56" },
  { captured_at: "2023-11", value: "30450.00", cost: "27959.56", pnl: "2490.44" },
  { captured_at: "2023-12", value: "31540.00", cost: "27959.56", pnl: "3580.44" },
  { captured_at: "2024-01", value: "33280.00", cost: "30059.76", pnl: "3220.24" },
  { captured_at: "2024-02", value: "34560.00", cost: "30059.76", pnl: "4500.24" },
  { captured_at: "2024-03", value: "38220.00", cost: "33561.56", pnl: "4658.44" },
  { captured_at: "2024-04", value: "36350.00", cost: "32135.86", pnl: "4214.14" },
  { captured_at: "2024-05", value: "41180.00", cost: "35967.56", pnl: "5212.44" },
  { captured_at: "2024-06", value: "42350.00", cost: "35967.56", pnl: "6382.44" },
  { captured_at: "2024-07", value: "42020.00", cost: "35179.98", pnl: "6840.02" },
  { captured_at: "2024-08", value: "43780.00", cost: "36269.40", pnl: "7510.60" },
  { captured_at: "2024-09", value: "48150.00", cost: "40589.40", pnl: "7560.60" },
  { captured_at: "2024-10", value: "49320.00", cost: "40589.40", pnl: "8730.60" },
  { captured_at: "2024-11", value: "51280.00", cost: "40589.40", pnl: "10690.60" },
  { captured_at: "2024-12", value: "52450.00", cost: "40589.40", pnl: "11860.60" },
  { captured_at: "2025-01", value: "54180.00", cost: "42956.40", pnl: "11223.60" },
  { captured_at: "2025-02", value: "51350.00", cost: "41643.22", pnl: "9706.78" },
  { captured_at: "2025-03", value: "54620.00", cost: "44294.47", pnl: "10325.53" },
  { captured_at: "2025-04", value: "52980.00", cost: "44294.47", pnl: "8685.53" },
  { captured_at: "2025-05", value: "56440.00", cost: "46373.47", pnl: "10066.53" },
  { captured_at: "2025-06", value: "61250.00", cost: "50021.47", pnl: "11228.53" },
  { captured_at: "2025-07", value: "59820.00", cost: "50021.47", pnl: "9798.53" },
  { captured_at: "2025-08", value: "60540.00", cost: "50021.47", pnl: "10518.53" },
  { captured_at: "2025-09", value: "61980.00", cost: "50021.47", pnl: "11958.53" },
  { captured_at: "2025-10", value: "63150.00", cost: "50021.47", pnl: "13128.53" },
  { captured_at: "2025-11", value: "65020.00", cost: "50021.47", pnl: "14998.53" },
  { captured_at: "2025-12", value: "66691.30", cost: "50021.47", pnl: "16669.83" },
];

// ── Monthly Savings ─────────────────────────────────────────────────
// Only months with buy activity shown. Cost basis tracks net after sells.
type DemoIncomeFields =
  | "income_payroll"
  | "income_other"
  | "income_investment"
  | "income_total"
  | "estimated_spending"
  | "snapshot_date"
  | "months_covered"
  | "payroll_status"
  | "provisional_spending";

// The photo that closes a month is taken on the 1st of the next one
function demoClosingPhoto(month: string): string {
  const [year, mon] = month.split("-").map(Number);
  return mon === 12 ? `${year + 1}-01-01` : `${year}-${String(mon + 1).padStart(2, "0")}-01`;
}

// Demo income: a fixed rent, payslips sized so spending stays plausible (~1,450 €/month)
const DEMO_RENT = 390;
const DEMO_SPENDING = 1450;

function withDemoIncome(m: Omit<MonthlySavingsPoint, DemoIncomeFields>): MonthlySavingsPoint {
  const saved = m.real_savings === null ? null : parseFloat(m.real_savings);
  const payroll = saved === null ? 2600 : Math.max(2600, saved + DEMO_SPENDING - DEMO_RENT);
  const total = payroll + DEMO_RENT;
  return {
    ...m,
    income_payroll: payroll.toFixed(2),
    income_other: DEMO_RENT.toFixed(2),
    income_investment: "0.00",
    income_total: total.toFixed(2),
    estimated_spending: saved === null ? null : (total - saved).toFixed(2),
    snapshot_date: demoClosingPhoto(m.month),
    months_covered: saved === null ? null : 1,
    payroll_status: "OK",
    provisional_spending: null,
  };
}

const demoMonthlySavingsRaw: Omit<MonthlySavingsPoint, DemoIncomeFields>[] = [
  {
    month: "2023-01",
    cash_end: "4800.00",
    cash_delta: null,
    investment_cost_end: "3564.25",
    investment_cost_delta: null,
    real_savings: null,
    comments: [],
  },
  {
    month: "2023-02",
    cash_end: "4820.00",
    cash_delta: "20.00",
    investment_cost_end: "7388.30",
    investment_cost_delta: "3824.05",
    real_savings: "3844.05",
    comments: [],
  },
  {
    month: "2023-03",
    cash_end: "4850.00",
    cash_delta: "30.00",
    investment_cost_end: "11891.30",
    investment_cost_delta: "4503.00",
    real_savings: "4533.00",
    comments: [],
  },
  {
    month: "2023-04",
    cash_end: "4870.00",
    cash_delta: "20.00",
    investment_cost_end: "17836.90",
    investment_cost_delta: "5945.60",
    real_savings: "5965.60",
    comments: [{ account_name: "Trade Republic", date: "2023-04-05", note: "IWDA savings plan started" }],
  },
  {
    month: "2023-06",
    cash_end: "4910.00",
    cash_delta: "40.00",
    investment_cost_end: "19236.36",
    investment_cost_delta: "1399.46",
    real_savings: "1439.46",
    comments: [],
  },
  {
    month: "2023-07",
    cash_end: "4930.00",
    cash_delta: "20.00",
    investment_cost_end: "21168.56",
    investment_cost_delta: "1932.20",
    real_savings: "1952.20",
    comments: [],
  },
  {
    month: "2023-09",
    cash_end: "4970.00",
    cash_delta: "40.00",
    investment_cost_end: "23393.56",
    investment_cost_delta: "2225.00",
    real_savings: "2265.00",
    comments: [],
  },
  {
    month: "2023-10",
    cash_end: "4990.00",
    cash_delta: "20.00",
    investment_cost_end: "27959.56",
    investment_cost_delta: "4566.00",
    real_savings: "4586.00",
    comments: [],
  },
  {
    month: "2024-01",
    cash_end: "5040.00",
    cash_delta: "50.00",
    investment_cost_end: "30059.76",
    investment_cost_delta: "2100.20",
    real_savings: "2150.20",
    comments: [],
  },
  {
    month: "2024-03",
    cash_end: "5080.00",
    cash_delta: "40.00",
    investment_cost_end: "33561.56",
    investment_cost_delta: "3501.80",
    real_savings: "3541.80",
    comments: [],
  },
  {
    month: "2024-05",
    cash_end: "5100.00",
    cash_delta: "20.00",
    investment_cost_end: "35967.56",
    investment_cost_delta: "2406.00",
    real_savings: "2426.00",
    comments: [],
  },
  {
    month: "2024-08",
    cash_end: "5130.00",
    cash_delta: "30.00",
    investment_cost_end: "36269.40",
    investment_cost_delta: "301.84",
    real_savings: "331.84",
    comments: [],
  },
  {
    month: "2024-09",
    cash_end: "5140.00",
    cash_delta: "10.00",
    investment_cost_end: "40589.40",
    investment_cost_delta: "4320.00",
    real_savings: "4330.00",
    comments: [],
  },
  {
    month: "2025-01",
    cash_end: "5180.00",
    cash_delta: "40.00",
    investment_cost_end: "42956.40",
    investment_cost_delta: "2367.00",
    real_savings: "2407.00",
    comments: [],
  },
  {
    month: "2025-03",
    cash_end: "5195.00",
    cash_delta: "15.00",
    investment_cost_end: "44294.47",
    investment_cost_delta: "1338.07",
    real_savings: "1353.07",
    comments: [],
  },
  {
    month: "2025-05",
    cash_end: "5210.00",
    cash_delta: "15.00",
    investment_cost_end: "46373.47",
    investment_cost_delta: "2079.00",
    real_savings: "2094.00",
    comments: [],
  },
  {
    month: "2025-06",
    cash_end: "5215.00",
    cash_delta: "5.00",
    investment_cost_end: "50021.47",
    investment_cost_delta: "3648.00",
    real_savings: "3653.00",
    comments: [{ account_name: "Trade Republic", date: "2025-06-15", note: "IWDA savings plan" }],
  },
];

export const demoMonthlySavings: MonthlySavingsPoint[] = demoMonthlySavingsRaw.map(withDemoIncome);

export const demoMonthlySavingsStats: MonthlySavingsStats = {
  current_cash: "5243.18",
  last_month_delta: "28.18",
  avg_monthly_delta: "1562.41",
  best_month: withDemoIncome({
    month: "2023-04",
    cash_end: "4870.00",
    cash_delta: "20.00",
    investment_cost_end: "17836.90",
    investment_cost_delta: "5945.60",
    real_savings: "5965.60",
    comments: [],
  }),
  worst_month: withDemoIncome({
    month: "2024-08",
    cash_end: "5130.00",
    cash_delta: "30.00",
    investment_cost_end: "36269.40",
    investment_cost_delta: "301.84",
    real_savings: "331.84",
    comments: [],
  }),
};

// ── Annual Savings ──────────────────────────────────────────────────
function demoYearIncome(year: number) {
  const months = demoMonthlySavings.filter((m) => m.month.startsWith(String(year)));
  const sum = (pick: (m: MonthlySavingsPoint) => string | null) =>
    months.reduce((acc, m) => acc + parseFloat(pick(m) ?? "0"), 0).toFixed(2);
  return {
    income_payroll: sum((m) => m.income_payroll),
    income_other: sum((m) => m.income_other),
    income_investment: sum((m) => m.income_investment),
    total_income: sum((m) => m.income_total),
    total_estimated_spending: sum((m) => m.estimated_spending),
    spending_incomplete: false,
  };
}

export const demoAnnualSavings: AnnualSavingsPoint[] = [
  {
    year: 2023,
    total_real_savings: "24585.31",
    total_cash_delta: "190.00",
    total_investment_cost_delta: "24395.31",
    cash_end: "5020.00",
    investment_cost_end: "27959.56",
    patrimony: "36560.00",
    patrimony_growth: null,
    patrimony_growth_pct: null,
    months_count: 7,
    ...demoYearIncome(2023),
  },
  {
    year: 2024,
    total_real_savings: "12779.84",
    total_cash_delta: "150.00",
    total_investment_cost_delta: "12629.84",
    cash_end: "5170.00",
    investment_cost_end: "40589.40",
    patrimony: "57620.00",
    patrimony_growth: "21060.00",
    patrimony_growth_pct: "57.6",
    months_count: 5,
    ...demoYearIncome(2024),
  },
  {
    year: 2025,
    total_real_savings: "9507.07",
    total_cash_delta: "75.00",
    total_investment_cost_delta: "9432.07",
    cash_end: "5243.18",
    investment_cost_end: "50021.47",
    patrimony: "71934.48",
    patrimony_growth: "14314.48",
    patrimony_growth_pct: "24.8",
    months_count: 4,
    ...demoYearIncome(2025),
  },
];

// ── Savings Goals ───────────────────────────────────────────────────
export const demoSavingsGoals: SavingsGoal[] = [
  {
    id: "00000000-0000-0000-0000-000000000001",
    name: "Emergency fund",
    target_amount: "10000.00",
    base_type: "CASH" as const,
    deadline: null,
    icon: "umbrella",
    created_at: "2025-01-15T10:00:00Z",
    updated_at: "2025-01-15T10:00:00Z",
  },
  {
    id: "00000000-0000-0000-0000-000000000002",
    name: "House down payment",
    target_amount: "200000.00",
    base_type: "PATRIMONY" as const,
    deadline: "2030-12-31",
    icon: "house",
    created_at: "2025-06-01T10:00:00Z",
    updated_at: "2025-06-01T10:00:00Z",
  },
];

export const demoSavingsProjection: SavingsProjection = {
  goal: demoSavingsGoals[1],
  current_patrimony: "71934.48",
  remaining: "128065.52",
  avg_monthly_savings: "1562.41",
  scenarios: {
    conservative: { monthly_rate: "1093.69", months_to_goal: 118, target_date: "2035-11" },
    average: { monthly_rate: "1562.41", months_to_goal: 82, target_date: "2032-11" },
    optimistic: { monthly_rate: "2031.13", months_to_goal: 64, target_date: "2031-05" },
  },
  on_track: false,
  deadline_shortfall: "34320.92",
};

// ── Snapshot Status ─────────────────────────────────────────────────
export const demoSnapshotStatus: SnapshotStatus = {
  last_snapshot: "2026-03-07T12:00:00Z",
  next_snapshot: "2026-03-07T13:00:00Z",
  frequency_minutes: 60,
  total_snapshots: 1584,
  prices_updated_at: "2026-03-07T12:00:00Z",
  prices_stale: false,
};

// Average-cost replay of the demo operations, one point per month up to today.
export const demoInvestmentCostEvolution: InvestmentCostPoint[] = (() => {
  const txs = [...demoTransactions].sort((a, b) => a.date.localeCompare(b.date));
  if (!txs.length) return [];
  const held: Record<string, { qty: number; cost: number }> = {};
  const costByMonth: Record<string, number> = {};
  const boughtByMonth: Record<string, number> = {};
  let total = 0;
  for (const tx of txs) {
    const pos = (held[tx.asset ?? ""] ??= { qty: 0, cost: 0 });
    const qty = parseFloat(tx.quantity);
    if (tx.type === "SELL") {
      const removed = pos.qty > 0 ? (pos.cost / pos.qty) * Math.min(qty, pos.qty) : 0;
      pos.qty -= qty;
      pos.cost -= removed;
      total -= removed;
    } else {
      const added = qty * parseFloat(tx.price ?? "0") + parseFloat(tx.commission ?? "0");
      pos.qty += qty;
      pos.cost += added;
      total += added;
      boughtByMonth[tx.date.slice(0, 7)] = (boughtByMonth[tx.date.slice(0, 7)] ?? 0) + added;
    }
    costByMonth[tx.date.slice(0, 7)] = total;
  }
  const rvRatio: Record<string, number> = Object.fromEntries(
    demoRVEvolution.map((p) => [p.captured_at.slice(0, 7), parseFloat(p.value) / parseFloat(p.cost)]),
  );
  let ratio = 1;
  const points: InvestmentCostPoint[] = [];
  const end = new Date();
  let [y, m] = txs[0].date.split("-").map(Number);
  let cost = 0;
  let previous = 0;
  while (y < end.getFullYear() || (y === end.getFullYear() && m <= end.getMonth() + 1)) {
    const key = `${y}-${String(m).padStart(2, "0")}`;
    cost = costByMonth[key] ?? cost;
    // Market value: the cost grown by the RV chart's gain that month (its last one beyond its data)
    ratio = rvRatio[key] ?? ratio;
    const bought = boughtByMonth[key] ?? 0;
    points.push({
      month: key,
      cost: cost.toFixed(2),
      delta: (cost - previous).toFixed(2),
      bought: bought.toFixed(2),
      sold: (bought - (cost - previous)).toFixed(2),
      market_value: (cost * ratio).toFixed(2),
    });
    previous = cost;
    m += 1;
    if (m > 12) {
      y += 1;
      m = 1;
    }
  }
  return points;
})();
