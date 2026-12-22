import { logoutUser, sessionExpired } from "../../store/slices/authSlice";
import reducer, {
  clearActionError,
  clearCreateError,
  createStrategy,
  fetchRunHistory,
  invalidateStrategy,
  fetchEquityCurve,
  fetchStrategies,
  saveStrategyParameters,
  toggleStrategy,
} from "../../store/slices/strategiesSlice";

const initial = reducer(undefined, { type: "unknown" });
const items = [
  { id: "a", name: "A", status: "inactive", parameters: { x: 1 } },
  { id: "b", name: "B", status: "active", parameters: {} },
];

describe("strategiesSlice", () => {
  it("starts empty", () => {
    expect(initial).toMatchObject({ items: [], curves: {}, loaded: false });
  });

  it("loads strategies", () => {
    let state = reducer(initial, { type: fetchStrategies.pending.type });
    expect(state.loading).toBe(true);
    state = reducer(state, {
      type: fetchStrategies.fulfilled.type,
      payload: items,
    });
    expect(state).toMatchObject({ loading: false, loaded: true, items });
  });

  it("records a load failure", () => {
    const state = reducer(initial, {
      type: fetchStrategies.rejected.type,
      payload: "Failed to fetch strategies",
    });
    expect(state.error).toBe("Failed to fetch strategies");
    expect(state.loaded).toBe(true);
  });

  it("stores equity curves per strategy and marks failures", () => {
    let state = reducer(initial, {
      type: fetchEquityCurve.fulfilled.type,
      payload: { id: "a", curve: [{ value: 1 }], basis: "backtest" },
    });
    expect(state.curves.a).toEqual({
      curve: [{ value: 1 }],
      basis: "backtest",
    });
    state = reducer(state, {
      type: fetchEquityCurve.rejected.type,
      meta: { arg: "b" },
    });
    expect(state.curves.b.failed).toBe(true);
  });

  it("applies an activation and clears the busy flag", () => {
    const loaded = { ...initial, items };
    let state = reducer(loaded, {
      type: toggleStrategy.pending.type,
      meta: { arg: { id: "a", status: "inactive" } },
    });
    expect(state.busyId).toBe("a");
    state = reducer(state, {
      type: toggleStrategy.fulfilled.type,
      payload: { ...items[0], status: "active" },
    });
    expect(state.busyId).toBeNull();
    expect(state.items[0].status).toBe("active");
  });

  it("keeps the message when an update fails, and can clear it", () => {
    let state = reducer(
      { ...initial, items },
      {
        type: saveStrategyParameters.rejected.type,
        payload: "Could not save the parameters.",
      },
    );
    expect(state.actionError).toBe("Could not save the parameters.");
    state = reducer(state, clearActionError());
    expect(state.actionError).toBeNull();
  });

  it("clears everything on logout", () => {
    const state = reducer(
      { ...initial, items, loaded: true },
      { type: logoutUser.fulfilled.type },
    );
    expect(state).toEqual(initial);
  });

  it("adds a created strategy, or keeps the server's reason", () => {
    let state = reducer(initial, { type: createStrategy.pending.type });
    expect(state.creating).toBe(true);
    state = reducer(state, {
      type: createStrategy.fulfilled.type,
      payload: { id: "n", name: "New", status: "inactive" },
    });
    expect(state.creating).toBe(false);
    expect(state.items.map((i) => i.id)).toEqual(["n"]);

    state = reducer(state, {
      type: createStrategy.rejected.type,
      payload: "Choose another strategy name",
    });
    expect(state.createError).toBe("Choose another strategy name");
    expect(state.items).toHaveLength(1);
    expect(reducer(state, clearCreateError()).createError).toBeNull();
  });

  it("caches run history per strategy and marks failures", () => {
    let state = reducer(initial, {
      type: fetchRunHistory.fulfilled.type,
      payload: { id: "a", runs: [{ id: "r1" }] },
    });
    expect(state.runs.a).toEqual({ runs: [{ id: "r1" }] });
    state = reducer(state, {
      type: fetchRunHistory.rejected.type,
      meta: { arg: "b" },
      payload: "Not found",
    });
    expect(state.runs.b).toEqual({ failed: true, message: "Not found" });
  });

  it("drops a strategy's cached curve and history after a backtest", () => {
    const cached = {
      ...initial,
      curves: { a: { curve: [] }, b: { curve: [] } },
      runs: { a: { runs: [] }, b: { runs: [] } },
    };
    const state = reducer(cached, invalidateStrategy("a"));
    expect(Object.keys(state.curves)).toEqual(["b"]);
    expect(Object.keys(state.runs)).toEqual(["b"]);
  });

  it("clears everything when the session expires", () => {
    const state = reducer(
      { ...initial, items, loaded: true },
      sessionExpired(),
    );
    expect(state).toEqual(initial);
  });
});
