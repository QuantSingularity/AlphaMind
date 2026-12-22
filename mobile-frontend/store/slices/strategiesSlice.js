import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { strategyService } from "../../services/strategyService";
import { logoutUser, sessionExpired } from "./authSlice";

// Strategies list + per-strategy equity curves, shared by the Strategies
// screen and any other screen that needs them (same data as the web
// useStrategies / useStrategyEquityCurve hooks).

export const fetchStrategies = createAsyncThunk(
  "strategies/fetch",
  async (_, thunkAPI) => {
    try {
      const data = await strategyService.getStrategies();
      return Array.isArray(data) ? data : [];
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to fetch strategies",
      );
    }
  },
);

export const fetchEquityCurve = createAsyncThunk(
  "strategies/fetchEquityCurve",
  async (id, thunkAPI) => {
    try {
      const data = await strategyService.getEquityCurve(id);
      return { id, curve: data?.equityCurve ?? [], basis: data?.basis ?? null };
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to fetch equity curve",
      );
    }
  },
);

// Completed backtest runs stored on a strategy, for its History tab.
export const fetchRunHistory = createAsyncThunk(
  "strategies/fetchRunHistory",
  async (id, thunkAPI) => {
    try {
      const data = await strategyService.getRunHistory(id);
      return { id, runs: Array.isArray(data) ? data : [] };
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Could not load run history.",
      );
    }
  },
);

// Saves a private strategy. The thunk resolves with the stored strategy (with
// its id) so the screen can offer "Run a backtest".
export const createStrategy = createAsyncThunk(
  "strategies/create",
  async (strategy, thunkAPI) => {
    try {
      return await strategyService.create(strategy);
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Could not save the strategy.",
      );
    }
  },
);

export const toggleStrategy = createAsyncThunk(
  "strategies/toggle",
  async ({ id, status }, thunkAPI) => {
    try {
      return status === "active"
        ? await strategyService.deactivate(id)
        : await strategyService.activate(id);
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Failed to update strategy",
      );
    }
  },
);

export const saveStrategyParameters = createAsyncThunk(
  "strategies/saveParameters",
  async ({ id, parameters }, thunkAPI) => {
    try {
      return await strategyService.update(id, { parameters });
    } catch (error) {
      return thunkAPI.rejectWithValue(
        error.message || "Could not save the parameters.",
      );
    }
  },
);

const initialState = {
  items: [],
  curves: {}, // { [strategyId]: { curve: [...], basis: string | null } }
  runs: {}, // { [strategyId]: { runs: [...] } | { failed: true } }
  creating: false,
  createError: null,
  loading: false,
  loaded: false,
  busyId: null, // strategy being activated / deactivated / saved
  error: null,
  actionError: null,
};

const replaceItem = (state, updated) => {
  if (!updated?.id) return;
  state.items = state.items.map((s) =>
    s.id === updated.id ? { ...s, ...updated } : s,
  );
};

const strategiesSlice = createSlice({
  name: "strategies",
  initialState,
  reducers: {
    clearActionError: (state) => {
      state.actionError = null;
    },
    clearCreateError: (state) => {
      state.createError = null;
    },
    // A backtest finished: drop what was cached for the strategy so its card,
    // curve and history are read again (the web app invalidates the same
    // queries).
    invalidateStrategy: (state, action) => {
      delete state.curves[action.payload];
      delete state.runs[action.payload];
    },
    resetStrategies: () => initialState,
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchStrategies.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchStrategies.fulfilled, (state, action) => {
        state.loading = false;
        state.loaded = true;
        state.items = action.payload;
      })
      .addCase(fetchStrategies.rejected, (state, action) => {
        state.loading = false;
        state.loaded = true;
        state.error = action.payload;
      })
      .addCase(fetchEquityCurve.fulfilled, (state, action) => {
        const { id, curve, basis } = action.payload;
        state.curves[id] = { curve, basis };
      })
      .addCase(fetchEquityCurve.rejected, (state, action) => {
        // Record the miss so a card shows "not available" rather than
        // spinning forever.
        const id = action.meta.arg;
        state.curves[id] = { curve: [], basis: null, failed: true };
      })
      .addCase(fetchRunHistory.fulfilled, (state, action) => {
        state.runs[action.payload.id] = { runs: action.payload.runs };
      })
      .addCase(fetchRunHistory.rejected, (state, action) => {
        state.runs[action.meta.arg] = {
          failed: true,
          message: action.payload,
        };
      })
      .addCase(createStrategy.pending, (state) => {
        state.creating = true;
        state.createError = null;
      })
      .addCase(createStrategy.fulfilled, (state, action) => {
        state.creating = false;
        if (action.payload?.id) state.items = [...state.items, action.payload];
      })
      .addCase(createStrategy.rejected, (state, action) => {
        state.creating = false;
        state.createError = action.payload;
      })
      .addCase(toggleStrategy.pending, (state, action) => {
        state.busyId = action.meta.arg.id;
        state.actionError = null;
      })
      .addCase(toggleStrategy.fulfilled, (state, action) => {
        state.busyId = null;
        replaceItem(state, action.payload);
      })
      .addCase(toggleStrategy.rejected, (state, action) => {
        state.busyId = null;
        state.actionError = action.payload;
      })
      .addCase(saveStrategyParameters.pending, (state, action) => {
        state.busyId = action.meta.arg.id;
        state.actionError = null;
      })
      .addCase(saveStrategyParameters.fulfilled, (state, action) => {
        state.busyId = null;
        replaceItem(state, action.payload);
      })
      .addCase(saveStrategyParameters.rejected, (state, action) => {
        state.busyId = null;
        state.actionError = action.payload;
      })
      .addCase(sessionExpired, () => initialState)
      .addCase(logoutUser.fulfilled, () => initialState)
      .addCase(logoutUser.rejected, () => initialState);
  },
});

export const {
  clearActionError,
  clearCreateError,
  invalidateStrategy,
  resetStrategies,
} = strategiesSlice.actions;
export default strategiesSlice.reducer;
