import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiService } from "../services/api";
import type { Order } from "../types";

export function useOrders() {
  return useQuery<Order[]>({
    queryKey: ["orders"],
    queryFn: () => apiService.getOrders(),
    staleTime: 60_000,
    refetchInterval: 60_000,
  });
}

export function useCreateOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (order: Partial<Order>) => apiService.createOrder(order),
    onSuccess: () => {
      for (const key of [
        "orders",
        "portfolio",
        "positions",
        "position",
        "portfolio-performance",
        "risk-metrics",
        "risk-radar",
        "stress-scenarios",
        "correlation-matrix",
      ]) {
        queryClient.invalidateQueries({ queryKey: [key] });
      }
    },
  });
}

export function useCancelOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiService.cancelOrder(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["orders"] });
    },
  });
}
