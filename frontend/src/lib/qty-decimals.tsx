"use client";

import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api } from "@/lib/api-client";
import { getQtyDecimals, setQtyDecimals } from "@/lib/utils";
import type { Settings } from "@/types";

/**
 * Applies the user's `rounding_qty` setting to formatQty (display only).
 *
 * `initial` comes from the settings read on the server, so server and browser render the same first frame. When
 * the setting changes (Settings → save invalidates the "settings" query) the children are re-rendered so every
 * quantity picks up the new value. Like the privacy flag, the module value is shared on the server by concurrent
 * requests; at worst a quantity shows with another user's decimals and hydrates with a warning.
 */
export function QtyDecimalsProvider({ children, initial }: { children: ReactNode; initial?: number | null }) {
  const [decimals, setDecimals] = useState(() => {
    setQtyDecimals(initial);
    return getQtyDecimals();
  });

  const { data: settings } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<Settings>("/settings/"),
    staleTime: 10 * 60_000,
  });

  if (settings) {
    setQtyDecimals(settings.rounding_qty);
    const next = getQtyDecimals();
    // Adjusting state while rendering is React's documented way to react to a changed value without an effect.
    if (next !== decimals) setDecimals(next);
  }

  return (
    <div key={decimals} className="contents">
      {children}
    </div>
  );
}
