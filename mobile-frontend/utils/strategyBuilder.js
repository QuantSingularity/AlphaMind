// Rules and validation for the strategy builder. Mirrors the form in
// web-frontend/src/components/StrategyLab.tsx and the limits the backend
// enforces in code/backend/app/api/v1/routers/strategies.py.

export const RULES = {
  momentum: "Momentum",
  mean_reversion: "Mean reversion",
  trend: "Moving average trend",
  rl_agent: "DDPG portfolio",
};

export const DEFAULT_FIELDS = {
  name: "",
  symbol: "SPY",
  lookback: "20",
  threshold: "0.02",
  zThreshold: "1",
  seed: "42",
  episodes: "25",
};

const TICKER = /^[a-zA-Z0-9.^=-]{1,15}$/;

const integerIn = (raw, label, low, high) => {
  const text = String(raw ?? "").trim();
  const n = Number(text);
  if (text === "" || !Number.isInteger(n) || n < low || n > high) {
    return { error: `${label} must be a whole number from ${low} to ${high}.` };
  }
  return { value: n };
};

const numberIn = (raw, label, low, high) => {
  const text = String(raw ?? "").trim();
  const n = Number(text);
  if (text === "" || !Number.isFinite(n) || n < low || n > high) {
    return { error: `${label} must be a number from ${low} to ${high}.` };
  }
  return { value: n };
};

// Returns { payload } ready for POST /api/v1/strategies/, or { error }.
export function buildStrategyPayload(rule, fields) {
  if (!RULES[rule]) return { error: "Choose a method." };
  const name = String(fields.name ?? "").trim();
  if (!name) return { error: "Enter a strategy name." };
  if (name.length > 128) return { error: "Use 128 characters or fewer." };

  const parameters = {};
  const take = (result, key) => {
    if (result.error) return result.error;
    parameters[key] = result.value;
    return null;
  };

  let problem = null;
  if (rule === "rl_agent") {
    problem =
      take(integerIn(fields.seed, "Seed", 0, 4294967295), "seed") ||
      take(integerIn(fields.episodes, "Training episodes", 1, 500), "episodes");
  } else {
    const symbol = String(fields.symbol ?? "")
      .trim()
      .toUpperCase();
    if (!TICKER.test(symbol)) {
      problem = "Enter one ticker, such as SPY.";
    } else {
      parameters.symbol = symbol;
      problem = take(
        integerIn(fields.lookback, "Lookback", 2, 1000),
        "lookback",
      );
      if (!problem && rule === "momentum") {
        problem = take(
          numberIn(fields.threshold, "Return threshold", 0, 1),
          "threshold",
        );
      }
      if (!problem && rule === "mean_reversion") {
        problem = take(
          numberIn(fields.zThreshold, "Z-score threshold", 0, 20),
          "z_threshold",
        );
      }
    }
  }
  if (problem) return { error: problem };

  return {
    payload: { name, type: rule, description: RULES[rule], parameters },
  };
}
