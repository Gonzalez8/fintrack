"use client";

import { useQuery } from "@tanstack/react-query";
import { createContext, useCallback, useContext, type ReactNode } from "react";
import { api } from "@/lib/api-client";
import { clampQtyDecimals, formatQty, MAX_QTY_DECIMALS } from "@/lib/utils";
import type { Settings } from "@/types";

const QtyDecimalsContext = createContext<number>(MAX_QTY_DECIMALS);

/**
 * Provides the user's `rounding_qty` setting (display only) to `useFormatQty`.
 *
 * `initial` comes from the settings read on the server, so server and browser render the same first frame.
 * Afterwards the "settings" query is the source: saving the setting invalidates it and every quantity re-renders
 * through the context, without remounting the page. No module-level state, so concurrent server renders of
 * different users never share it.
 */
export function QtyDecimalsProvider({ children, initial }: { children: ReactNode; initial?: number | null }) {
  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<Settings>("/settings/"),
    staleTime: 10 * 60_000,
  });
  const decimals = clampQtyDecimals(settings?.rounding_qty ?? initial);
  return <QtyDecimalsContext value={decimals}>{children}</QtyDecimalsContext>;
}

/** formatQty with the user's decimals: `const formatQty = useFormatQty();` */
export function useFormatQty() {
  const decimals = useContext(QtyDecimalsContext);
  return useCallback((value: string | number | null | undefined) => formatQty(value, decimals), [decimals]);
}
