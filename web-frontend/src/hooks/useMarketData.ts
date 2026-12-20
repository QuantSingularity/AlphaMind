import { useQuery } from "@tanstack/react-query";
import { apiService } from "../services/api";
import type { MarketData, MarketDataStatus, OHLCV } from "../types";

export function useMarketQuotes() {
  return useQuery<MarketData[]>({
    queryKey: ["market-quotes"],
    queryFn: () => apiService.getMarketData(),
    staleTime: 60_000,
    refetchInterval: 60_000,
  });
}

export function useMarketHistory(symbol: string | null, days = 90) {
  return useQuery<OHLCV[]>({
    queryKey: ["market-history", symbol, days],
    queryFn: () => apiService.getHistoricalData(symbol as string, days),
    staleTime: 300_000,
    enabled: Boolean(symbol),
  });
}

/** Which provider is serving market data, polled every five minutes. */
export function useMarketDataStatus() {
  return useQuery<MarketDataStatus>({
    queryKey: ["market-data-status"],
    queryFn: () => apiService.getMarketDataStatus(),
    staleTime: 60_000,
    refetchInterval: 300_000,
    retry: false,
  });
}
