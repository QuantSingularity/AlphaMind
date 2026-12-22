import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { portfolioService } from "../../services/portfolioService";
import { logoutUser, sessionExpired } from "./authSlice";

export const fetchPortfolio = createAsyncThunk(
  "portfolio/fetch",
  async (_, thunkAPI) => {
    try {
      const data = await portfolioService.getPortfolio();
      return data;
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to fetch portfolio",
      );
    }
  },
);

export const fetchPerformance = createAsyncThunk(
  "portfolio/fetchPerformance",
  async (timeframe, thunkAPI) => {
    try {
      const data = await portfolioService.getPerformance(timeframe);
      return data;
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to fetch performance",
      );
    }
  },
);

export const fetchHoldings = createAsyncThunk(
  "portfolio/fetchHoldings",
  async (_, thunkAPI) => {
    try {
      const data = await portfolioService.getHoldings();
      return data;
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to fetch holdings",
      );
    }
  },
);

// Open positions (id, ticker, quantity, entryPrice, currentPrice, unrealizedPnL),
// the same list the web dashboard shows.
export const fetchPositions = createAsyncThunk(
  "portfolio/fetchPositions",
  async (_, thunkAPI) => {
    try {
      return await portfolioService.getPositions();
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to fetch positions",
      );
    }
  },
);

// Closes a position, then reloads the portfolio and positions so cash, P&L
// and the positions list reflect the close.
export const closePosition = createAsyncThunk(
  "portfolio/closePosition",
  async (positionId, thunkAPI) => {
    try {
      await portfolioService.closePosition(positionId);
      await Promise.all([
        thunkAPI.dispatch(fetchPortfolio()),
        thunkAPI.dispatch(fetchPositions()),
      ]);
      return positionId;
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to close position",
      );
    }
  },
);

const initialState = {
  data: null,
  // Portfolio performance: { equityCurve: [{ timestamp, value }], metrics }.
  performance: [],
  // The same payloads keyed by timeframe ("1M", "1Y"...), so the dashboard
  // and the portfolio screen can each show their own range.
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

const portfolioSlice = createSlice({
  name: "portfolio",
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    resetPortfolio: () => {
      return initialState;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchPortfolio.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchPortfolio.fulfilled, (state, action) => {
        state.loading = false;
        state.data = action.payload;
        state.lastUpdated = new Date().toISOString();
        state.error = null;
      })
      .addCase(fetchPortfolio.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      .addCase(fetchPerformance.pending, (state) => {
        state.performanceLoading = true;
      })
      .addCase(fetchPerformance.fulfilled, (state, action) => {
        state.performanceLoading = false;
        state.performance = action.payload;
        state.performanceByTimeframe[action.meta?.arg ?? "1M"] = action.payload;
      })
      .addCase(fetchPerformance.rejected, (state, action) => {
        state.performanceLoading = false;
        state.error = action.payload;
      })
      .addCase(fetchHoldings.pending, (state) => {
        state.holdingsLoading = true;
      })
      .addCase(fetchHoldings.fulfilled, (state, action) => {
        state.holdingsLoading = false;
        state.holdings = action.payload;
      })
      .addCase(fetchHoldings.rejected, (state, action) => {
        state.holdingsLoading = false;
        state.error = action.payload;
      })
      .addCase(fetchPositions.pending, (state) => {
        state.positionsLoading = true;
      })
      .addCase(fetchPositions.fulfilled, (state, action) => {
        state.positionsLoading = false;
        state.positions = Array.isArray(action.payload) ? action.payload : [];
      })
      .addCase(fetchPositions.rejected, (state, action) => {
        state.positionsLoading = false;
        state.error = action.payload;
      })
      .addCase(closePosition.pending, (state, action) => {
        state.closingId = action.meta.arg;
      })
      .addCase(closePosition.fulfilled, (state) => {
        state.closingId = null;
      })
      .addCase(closePosition.rejected, (state, action) => {
        state.closingId = null;
        state.error = action.payload;
      })
      .addCase(sessionExpired, () => initialState)
      .addCase(logoutUser.fulfilled, () => {
        return initialState;
      })
      .addCase(logoutUser.rejected, () => {
        return initialState;
      });
  },
});

export const { clearError, resetPortfolio } = portfolioSlice.actions;
export default portfolioSlice.reducer;
