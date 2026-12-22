import { configureStore } from "@reduxjs/toolkit";
import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import StrategiesScreen from "../../screens/StrategiesScreen";
import authReducer from "../../store/slices/authSlice";
import strategiesReducer from "../../store/slices/strategiesSlice";
import { strategyService } from "../../services/strategyService";

jest.mock("../../services/strategyService", () => ({
  strategyService: {
    create: jest.fn(),
    getRunHistory: jest.fn(),
    getStrategies: jest.fn(),
    getEquityCurve: jest.fn(),
    activate: jest.fn(),
    deactivate: jest.fn(),
    update: jest.fn(),
  },
}));

const STRATEGIES = [
  {
    id: "s1",
    name: "Momentum",
    type: "momentum",
    description: "Buys strength",
    status: "inactive",
    parameters: { lookback: 20 },
    performance: {
      sharpeRatio: 1.25,
      totalReturn: 0.31,
      maxDrawdown: 0.12,
      winRate: 0.55,
    },
  },
  {
    id: "s3",
    name: "My trend rule",
    type: "trend",
    description: "Moving average trend",
    status: "inactive",
    private: true,
    parameters: { symbol: "SPY", lookback: 50 },
    performance: {
      sharpeRatio: 0.8,
      totalReturn: 0.1,
      maxDrawdown: 0.05,
      winRate: 0.5,
    },
    latestRun: {
      id: "run9",
      startDate: "2023-01-01",
      endDate: "2024-01-01",
      initialCapital: 100000,
      completedAt: "2024-02-03T10:00:00Z",
      symbol: "SPY",
      priceSource: "Yahoo Finance",
    },
  },
  {
    id: "s2",
    name: "RL Agent",
    type: "rl_agent",
    description: "Learns weights",
    status: "active",
    parameters: {},
    performance: {},
  },
];

const createStore = () =>
  configureStore({
    reducer: { auth: authReducer, strategies: strategiesReducer },
  });

const setup = () => {
  const navigation = { navigate: jest.fn() };
  const store = createStore();
  render(
    <Provider store={store}>
      <PaperProvider>
        <StrategiesScreen navigation={navigation} />
      </PaperProvider>
    </Provider>,
  );
  return { navigation, store };
};

describe("StrategiesScreen", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    strategyService.getStrategies.mockResolvedValue(STRATEGIES);
    strategyService.getEquityCurve.mockResolvedValue({
      strategyId: "s1",
      equityCurve: [],
      basis: null,
    });
  });

  it("shows the Strategies page, not the Key Features page", async () => {
    setup();
    expect(await screen.findByText("Trading Strategies")).toBeTruthy();
    expect(screen.getByText("1 active of 3 strategies")).toBeTruthy();
    expect(screen.queryByText("Key Features")).toBeNull();
  });

  it("lists every strategy with measured and unmeasured figures", async () => {
    setup();
    // "Momentum" also appears in the reference backtests, so use the card.
    expect(await screen.findByTestId("strategy-card-s1")).toBeTruthy();
    expect(screen.getByTestId("strategy-card-s2")).toBeTruthy();
    expect(screen.getByText("RL Agent")).toBeTruthy();
    expect(screen.getByText("1.25")).toBeTruthy();
    expect(screen.getByText("31.00%")).toBeTruthy();
    expect(screen.getByText("-12.0%")).toBeTruthy();
    // The RL agent has no round trips, so its win rate is explained.
    expect(screen.getByText(/rebalances weights/)).toBeTruthy();
  });

  it("activates an inactive strategy", async () => {
    strategyService.activate.mockResolvedValue({
      ...STRATEGIES[0],
      status: "active",
    });
    setup();
    fireEvent.press((await screen.findAllByText("Activate"))[0]);
    await waitFor(() =>
      expect(strategyService.activate).toHaveBeenCalledWith("s1"),
    );
    await waitFor(() =>
      expect(screen.getAllByText("Activate")).toHaveLength(1),
    );
  });

  it("deactivates an active strategy", async () => {
    strategyService.deactivate.mockResolvedValue({
      ...STRATEGIES[1],
      status: "inactive",
    });
    setup();
    fireEvent.press(await screen.findByText("Deactivate"));
    await waitFor(() =>
      expect(strategyService.deactivate).toHaveBeenCalledWith("s2"),
    );
  });

  it("switches to the table view", async () => {
    setup();
    await screen.findByTestId("strategy-card-s1");
    fireEvent.press(screen.getByText("Table"));
    expect(screen.getByText("Alpha")).toBeTruthy();
    expect(screen.getByText("Beta")).toBeTruthy();
  });

  it("opens the details sheet and saves edited parameters", async () => {
    strategyService.update.mockResolvedValue({
      ...STRATEGIES[0],
      parameters: { lookback: 30 },
    });
    setup();
    const [view] = await screen.findAllByText("View Details");
    fireEvent.press(view);
    fireEvent.press(screen.getByText("Parameters"));
    fireEvent.changeText(screen.getByLabelText("Parameter lookback"), "30");
    fireEvent.press(screen.getByText("Save parameters"));
    await waitFor(() =>
      expect(strategyService.update).toHaveBeenCalledWith("s1", {
        parameters: { lookback: 30 },
      }),
    );
  });

  it("shows the reference backtests on real prices", async () => {
    setup();
    expect(
      await screen.findByText("Reference backtests on real prices"),
    ).toBeTruthy();
  });

  it("shows an error with retry when strategies cannot load", async () => {
    strategyService.getStrategies.mockRejectedValue(new Error("offline"));
    setup();
    expect(await screen.findByText(/Unable to load strategies/)).toBeTruthy();
  });

  it("marks each strategy Private or Shared and shows its latest run", async () => {
    setup();
    await screen.findByTestId("strategy-card-s3");
    expect(screen.getByText("Moving average trend · Private")).toBeTruthy();
    expect(screen.getByText("Buys strength · Shared")).toBeTruthy();
    // Only the strategy with a stored run carries a run label.
    expect(screen.getAllByTestId("run-label")).toHaveLength(1);
    expect(
      screen.getByText(/Run 2024-02-03 · SPY · Yahoo Finance/),
    ).toBeTruthy();
  });

  it("shows a strategy's run history in the details sheet", async () => {
    strategyService.getRunHistory.mockResolvedValue([
      {
        id: "run9",
        status: "completed",
        startDate: "2023-01-01",
        endDate: "2024-01-01",
        initialCapital: 100000,
        totalReturn: 0.1,
        sharpeRatio: 0.8,
        maxDrawdown: 0.05,
        totalTrades: 3,
      },
    ]);
    setup();
    const views = await screen.findAllByText("View Details");
    fireEvent.press(views[1]); // "My trend rule" (second in the list)
    fireEvent.press(screen.getByText("History"));
    expect(await screen.findByText("Total return by run")).toBeTruthy();
    expect(strategyService.getRunHistory).toHaveBeenCalledWith("s3");
    expect(screen.getByText(/Round trips 3/)).toBeTruthy();
  });

  it("has the strategy builder and links a saved strategy to Backtesting", async () => {
    strategyService.create.mockResolvedValue({
      id: "new1",
      name: "Fresh",
      type: "momentum",
      status: "inactive",
      parameters: {},
      performance: {},
    });
    const { navigation } = setup();
    fireEvent.press(await screen.findByText("New strategy"));
    fireEvent.changeText(screen.getByLabelText("Name"), "Fresh");
    fireEvent.press(screen.getByText("Save strategy"));
    fireEvent.press(
      await screen.findByText("Strategy saved · Run a backtest →"),
    );
    expect(navigation.navigate).toHaveBeenCalledWith("Backtest", {
      strategyId: "new1",
    });
  });
});
