import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"
import { isPrivacyMode } from "@/lib/privacy"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

const MASK = "•••••";

/**
 * Format a numeric string or number as money (European style).
 * E.g. 12345.67 → "12.345,67 €"
 * Returns masked value when privacy mode is active.
 */
export function formatMoney(
  value: string | number | null | undefined,
  currency = "EUR",
  isPublic = false,
): string {
  if (value == null || value === "") return "—";
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "—";
  if (!isPublic && isPrivacyMode()) return MASK;

  return new Intl.NumberFormat("es-ES", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

/**
 * Format percentage.
 */
export function formatPct(value: string | number | null | undefined): string {
  if (value == null || value === "") return "—";
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "—";
  return `${num >= 0 ? "+" : ""}${num.toFixed(2)}%`;
}

/** Most decimals a quantity can have (Transaction.quantity stores 8: 1 satoshi = 0.00000001 BTC). */
export const MAX_QTY_DECIMALS = 8;

/** The `rounding_qty` setting as usable decimals: 0–8, 8 when unknown. */
export function clampQtyDecimals(decimals: number | null | undefined): number {
  return decimals == null || isNaN(decimals) ? MAX_QTY_DECIMALS : Math.min(Math.max(Math.trunc(decimals), 0), MAX_QTY_DECIMALS);
}

/**
 * A quantity as a plain decimal string for inputs and ratios: "0.00000001", never JavaScript's "1e-8".
 * Strings from the API are trimmed textually (exact); numbers are rounded to 8 decimals first.
 */
export function plainQty(value: string | number | null | undefined): string {
  if (value == null || value === "") return "";
  if (typeof value === "string" && /^-?\d+(\.\d+)?$/.test(value.trim())) {
    const v = value.trim();
    return v.includes(".") ? v.replace(/\.?0+$/, "") : v;
  }
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num)) return "";
  return num.toFixed(MAX_QTY_DECIMALS).replace(/\.?0+$/, "");
}

/**
 * Format a quantity (shares, units) with at most `maxDecimals` decimals (8 by default); components use
 * `useFormatQty()` (lib/qty-decimals) to apply the user's `rounding_qty`. Display only: the stored and computed
 * quantity stays exact. Trailing zeros are trimmed.
 */
export function formatQty(value: string | number | null | undefined, maxDecimals = MAX_QTY_DECIMALS): string {
  if (value == null || value === "") return "—";
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (isNaN(num)) return "—";
  return num.toLocaleString("es-ES", { maximumFractionDigits: maxDecimals });
}

/**
 * Return CSS class for positive/negative money values.
 */
export function moneyColor(value: string | number | null | undefined): string {
  if (value == null) return "text-muted-foreground";
  const num = typeof value === "string" ? parseFloat(value) : value;
  if (num > 0) return "text-green-500";
  if (num < 0) return "text-red-500";
  return "text-muted-foreground";
}

/**
 * UI locale as set on <html lang> from the language cookie.
 * Client-only; falls back to "es" during SSR.
 */
export function uiLocale(): string {
  if (typeof document === "undefined") return "es";
  return document.documentElement.lang || "es";
}

/**
 * Format a "YYYY-MM" month key as "Month YYYY" in the UI locale,
 * capitalizing only the first letter (e.g. es: "Agosto de 2026").
 */
/** A calendar day (YYYY-MM-DD) as "1 ene 2024" in the UI locale; "—" when missing. */
export function formatDate(day: string | null | undefined, locale = uiLocale()): string {
  if (!day) return "—";
  return new Date(`${day}T00:00:00`).toLocaleDateString(locale, { day: "numeric", month: "short", year: "numeric" });
}

export function formatMonthYear(month: string, locale = uiLocale()): string {
  const [y, m] = month.split("-").map(Number);
  if (!y || !m) return month;
  const label = new Date(y, m - 1, 1).toLocaleDateString(locale, {
    month: "long",
    year: "numeric",
  });
  return label.charAt(0).toLocaleUpperCase(locale) + label.slice(1);
}
