import portfolioReducer, {
  clearError,
  fetchHoldings,
  closePosition,
  fetchPerformance,
  fetchPortfolio,
  fetchPositions,
  resetPortfolio,
} from "../../store/slices/portfolioSlice";
import { logoutUser, sessionExpired } from "../../store/slices/authSlice";

describe("portfolioSlice", () => {
  const initialState = {
    data: null,
    performance: [],
    performanceByTimeframe: {},
    holdings: [],
    positions: [],
    loading: false,
    performanceLoading: false,
    holdingsLoading: false,
    positionsLoading: false,
    closingId: null,
    error: null,
    lastUpdated: null,
  };

  it("should return initial state", () => {
    expect(portfolioReducer(undefined, { type: "unknown" })).toEqual(
      initialState,
    );
  });

  it("should handle clearError", () => {
    const state = { ...initialState, error: "Some error" };
    expect(portfolioReducer(state, clearError())).toMatchObject({
      error: null,
    });
  });

  it("should handle resetPortfolio", () => {
    const state = {
      ...initialState,
      data: { value: 100 },
      error: "error",
    };
    expect(portfolioReducer(state, resetPortfolio())).toEqual(initialState);
  });

  it("should handle fetchPortfolio.pending", () => {
    const state = portfolioReducer(initialState, {
      type: fetchPortfolio.pending.type,
    });
    expect(state.loading).toBe(true);
    expect(state.error).toBeNull();
  });

  it("should handle fetchPortfolio.fulfilled", () => {
    const mockData = { value: 1250000, dailyPnL: 5000 };
    const state = portfolioReducer(initialState, {
      type: fetchPortfolio.fulfilled.type,
      payload: mockData,
    });
    expect(state.loading).toBe(false);
    expect(state.data).toEqual(mockData);
    expect(state.lastUpdated).not.toBeNull();
    expect(state.error).toBeNull();
  });

  it("should handle fetchPortfolio.rejected", () => {
    const state = portfolioReducer(initialState, {
      type: fetchPortfolio.rejected.type,
      payload: "Fetch failed",
    });
    expect(state.loading).toBe(false);
    expect(state.error).toBe("Fetch failed");
  });

  it("should handle fetchPerformance.pending", () => {
    const state = portfolioReducer(initialState, {
      type: fetchPerformance.pending.type,
    });
    expect(state.performanceLoading).toBe(true);
  });

  it("should handle fetchPerformance.fulfilled", () => {
    const perfData = [{ date: "2025-01-01", value: 1000000 }];
    const state = portfolioReducer(initialState, {
      type: fetchPerformance.fulfilled.type,
      payload: perfData,
    });
    expect(state.performanceLoading).toBe(false);
    expect(state.performance).toEqual(perfData);
  });

  it("keeps each timeframe's performance separately", () => {
    const month = { equityCurve: [{ value: 1 }] };
    const year = { equityCurve: [{ value: 2 }] };
    let state = portfolioReducer(initialState, {
      type: fetchPerformance.fulfilled.type,
      payload: month,
      meta: { arg: "1M" },
    });
    state = portfolioReducer(state, {
      type: fetchPerformance.fulfilled.type,
      payload: year,
      meta: { arg: "1Y" },
    });
    expect(state.performanceByTimeframe).toEqual({ "1M": month, "1Y": year });
  });

  it("should handle fetchHoldings.pending", () => {
    const state = portfolioReducer(initialState, {
      type: fetchHoldings.pending.type,
    });
    expect(state.holdingsLoading).toBe(true);
  });

  it("should handle fetchHoldings.fulfilled", () => {
    const holdings = [{ symbol: "AAPL", shares: 100, value: 18000 }];
    const state = portfolioReducer(initialState, {
      type: fetchHoldings.fulfilled.type,
      payload: holdings,
    });
    expect(state.holdingsLoading).toBe(false);
    expect(state.holdings).toEqual(holdings);
  });

  it("should reset on logoutUser.fulfilled", () => {
    const populatedState = {
      ...initialState,
      data: { value: 999999 },
      holdings: [{ symbol: "TSLA" }],
    };
    const state = portfolioReducer(populatedState, {
      type: logoutUser.fulfilled.type,
    });
    expect(state).toEqual(initialState);
  });

  it("should reset on logoutUser.rejected", () => {
    const populatedState = {
      ...initialState,
      data: { value: 999999 },
    };
    const state = portfolioReducer(populatedState, {
      type: logoutUser.rejected.type,
    });
    expect(state).toEqual(initialState);
  });

  it("stores open positions from fetchPositions", () => {
    const positions = [{ id: "p1", ticker: "AAPL", quantity: 10 }];
    expect(
      portfolioReducer(initialState, {
        type: fetchPositions.fulfilled.type,
        payload: positions,
      }).positions,
    ).toEqual(positions);
  });

  it("ignores a non-array positions payload", () => {
    expect(
      portfolioReducer(initialState, {
        type: fetchPositions.fulfilled.type,
        payload: null,
      }).positions,
    ).toEqual([]);
  });

  it("tracks the position being closed and clears it when done", () => {
    const pending = portfolioReducer(initialState, {
      type: closePosition.pending.type,
      meta: { arg: "p1" },
    });
    expect(pending.closingId).toBe("p1");
    expect(
      portfolioReducer(pending, { type: closePosition.fulfilled.type })
        .closingId,
    ).toBeNull();
    const failed = portfolioReducer(pending, {
      type: closePosition.rejected.type,
      payload: "Failed to close position",
    });
    expect(failed.closingId).toBeNull();
    expect(failed.error).toBe("Failed to close position");
  });

  it("should reset when the session expires", () => {
    const state = {
      ...initialState,
      data: { totalValue: 1 },
      positions: [{ id: "p" }],
    };
    expect(portfolioReducer(state, sessionExpired())).toEqual(initialState);
  });
});
