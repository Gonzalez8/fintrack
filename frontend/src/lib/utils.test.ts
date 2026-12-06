import { describe, it, expect } from "vitest";
import { formatDate, formatMoney, formatPct, clampQtyDecimals, formatQty, moneyColor, plainQty, formatMonthYear, uiLocale } from "./utils";

describe("formatMoney", () => {
  it("formats positive numbers", () => {
    const result = formatMoney(12345.67);
    expect(result).toContain("12.345,67");
    expect(result).toContain("€");
  });

  it("formats string input", () => {
    const result = formatMoney("1500.00");
    expect(result).toContain("1500,00");
  });

  it("returns dash for null", () => {
    expect(formatMoney(null)).toBe("—");
  });

  it("returns dash for empty string", () => {
    expect(formatMoney("")).toBe("—");
  });

  it("returns dash for NaN", () => {
    expect(formatMoney("abc")).toBe("—");
  });

  it("formats negative numbers", () => {
    const result = formatMoney(-500.5);
    expect(result).toContain("500,50");
  });

  it("formats zero", () => {
    const result = formatMoney(0);
    expect(result).toContain("0,00");
  });
});

describe("formatPct", () => {
  it("formats positive with +", () => {
    expect(formatPct(12.5)).toBe("+12.50%");
  });

  it("formats negative without +", () => {
    expect(formatPct(-3.2)).toBe("-3.20%");
  });

  it("returns dash for null", () => {
    expect(formatPct(null)).toBe("—");
  });
});

describe("formatQty", () => {
  it("formats integer quantity", () => {
    expect(formatQty(10)).toBe("10");
  });

  it("formats decimal quantity", () => {
    const result = formatQty(10.5);
    expect(result).toContain("10,5");
  });

  it("returns dash for null", () => {
    expect(formatQty(null)).toBe("—");
  });

  it("shows up to 8 decimals by default (crypto)", () => {
    expect(formatQty("0.0124615")).toBe("0,0124615");
    expect(formatQty("0.00000001")).toBe("0,00000001");
    expect(formatQty("0.01386279")).toBe("0,01386279");
  });

  it("trims the trailing zeros the API sends", () => {
    expect(formatQty("33.00000000")).toBe("33");
  });

  it("follows the rounding_qty setting, display only", () => {
    expect(formatQty("0.0124615", 4)).toBe("0,0125");
    expect(clampQtyDecimals(12)).toBe(8);
    expect(clampQtyDecimals(-1)).toBe(0);
    expect(clampQtyDecimals(undefined)).toBe(8);
  });
});

describe("plainQty", () => {
  it("never uses exponent notation", () => {
    expect(plainQty(0.0000001)).toBe("0.0000001");
    expect(plainQty("0.00000001")).toBe("0.00000001");
  });

  it("trims trailing zeros without losing digits", () => {
    expect(plainQty("4.00000000")).toBe("4");
    expect(plainQty("12345678901234.12345678")).toBe("12345678901234.12345678");
    expect(plainQty("0.00000000")).toBe("0");
    expect(plainQty(100)).toBe("100");
  });
});

describe("moneyColor", () => {
  it("returns green for positive", () => {
    expect(moneyColor(100)).toBe("text-green-500");
  });

  it("returns red for negative", () => {
    expect(moneyColor(-50)).toBe("text-red-500");
  });

  it("returns muted for zero", () => {
    expect(moneyColor(0)).toBe("text-muted-foreground");
  });

  it("returns muted for null", () => {
    expect(moneyColor(null)).toBe("text-muted-foreground");
  });
});

describe("uiLocale", () => {
  it("reads the html lang attribute", () => {
    document.documentElement.lang = "de";
    expect(uiLocale()).toBe("de");
  });

  it("falls back to es when lang is empty", () => {
    document.documentElement.lang = "";
    expect(uiLocale()).toBe("es");
  });
});

describe("formatMonthYear", () => {
  it("capitalizes only the first letter", () => {
    expect(formatMonthYear("2026-08", "es")).toBe("Agosto de 2026");
  });

  it("uses the given locale", () => {
    expect(formatMonthYear("2026-08", "it")).toBe("Agosto 2026");
    expect(formatMonthYear("2026-08", "de")).toBe("August 2026");
    expect(formatMonthYear("2026-08", "en")).toBe("August 2026");
    expect(formatMonthYear("2026-08", "fr")).toBe("Août 2026");
  });

  it("defaults to the UI locale", () => {
    document.documentElement.lang = "en";
    expect(formatMonthYear("2026-03")).toBe("March 2026");
  });

  it("returns the input when it is not a month key", () => {
    expect(formatMonthYear("foo")).toBe("foo");
  });
});

describe("formatDate", () => {
  it("formats a calendar day without shifting it by time zone", () => {
    expect(formatDate("2024-01-01", "es-ES")).toBe("1 ene 2024");
    expect(formatDate("2026-11-21", "en-GB")).toBe("21 Nov 2026");
  });

  it("shows a dash when there is no date", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate(undefined)).toBe("—");
  });
});
