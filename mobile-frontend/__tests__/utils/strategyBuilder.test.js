import {
  buildStrategyPayload,
  DEFAULT_FIELDS,
  RULES,
} from "../../utils/strategyBuilder";

const fields = (over = {}) => ({ ...DEFAULT_FIELDS, name: "My rule", ...over });

describe("buildStrategyPayload", () => {
  it("offers the same four methods as the web builder", () => {
    expect(Object.keys(RULES)).toEqual([
      "momentum",
      "mean_reversion",
      "trend",
      "rl_agent",
    ]);
  });

  it("builds a momentum strategy", () => {
    expect(
      buildStrategyPayload("momentum", fields({ symbol: " aapl " })),
    ).toEqual({
      payload: {
        name: "My rule",
        type: "momentum",
        description: "Momentum",
        parameters: { symbol: "AAPL", lookback: 20, threshold: 0.02 },
      },
    });
  });

  it("builds mean reversion with a z-score threshold", () => {
    const { payload } = buildStrategyPayload(
      "mean_reversion",
      fields({ zThreshold: "1.5" }),
    );
    expect(payload.parameters).toEqual({
      symbol: "SPY",
      lookback: 20,
      z_threshold: 1.5,
    });
  });

  it("builds a trend strategy with no threshold", () => {
    const { payload } = buildStrategyPayload("trend", fields());
    expect(payload.parameters).toEqual({ symbol: "SPY", lookback: 20 });
    expect(payload.description).toBe("Moving average trend");
  });

  it("builds a DDPG strategy from seed and episodes only", () => {
    const { payload } = buildStrategyPayload(
      "rl_agent",
      fields({ seed: "7", episodes: "30" }),
    );
    expect(payload.parameters).toEqual({ seed: 7, episodes: 30 });
  });

  it.each([
    ["momentum", { name: " " }, "Enter a strategy name."],
    ["momentum", { symbol: "not a ticker" }, "Enter one ticker, such as SPY."],
    [
      "momentum",
      { lookback: "1" },
      "Lookback must be a whole number from 2 to 1000.",
    ],
    [
      "momentum",
      { lookback: "2.5" },
      "Lookback must be a whole number from 2 to 1000.",
    ],
    [
      "momentum",
      { threshold: "2" },
      "Return threshold must be a number from 0 to 1.",
    ],
    [
      "mean_reversion",
      { zThreshold: "21" },
      "Z-score threshold must be a number from 0 to 20.",
    ],
    [
      "rl_agent",
      { episodes: "501" },
      "Training episodes must be a whole number from 1 to 500.",
    ],
    [
      "rl_agent",
      { seed: "-1" },
      "Seed must be a whole number from 0 to 4294967295.",
    ],
  ])("rejects bad input: %s %j", (rule, over, message) => {
    expect(buildStrategyPayload(rule, fields(over))).toEqual({
      error: message,
    });
  });

  it("rejects an unknown method and an over-long name", () => {
    expect(buildStrategyPayload("nope", fields()).error).toBe(
      "Choose a method.",
    );
    expect(
      buildStrategyPayload("trend", fields({ name: "x".repeat(129) })).error,
    ).toBe("Use 128 characters or fewer.");
  });
});
