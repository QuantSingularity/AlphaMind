import { configureStore } from "@reduxjs/toolkit";
import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import BacktestScreen from "../../screens/BacktestScreen";
import { researchService } from "../../services/researchService";
import { strategyService } from "../../services/strategyService";
import authReducer from "../../store/slices/authSlice";
import strategiesReducer from "../../store/slices/strategiesSlice";

jest.mock("../../services/researchService", () => ({
  researchService: {
    getStrategies: jest.fn(),
    runBacktest: jest.fn(),
    compareSpy: jest.fn(),
  },
}));
jest.mock("../../services/strategyService", () => ({
  strategyService: { getStrategies: jest.fn(() => Promise.resolve([])) },
}));

const STRATEGIES = [
  { id: "s1", name: "Momentum" },
  { id: "s2", name: "My trend rule" },
];

const RESULT = {
  strategyId: "s2",
  startDate: "2023-01-01",
  endDate: "2024-01-01",
  initialCapital: 100000,
  completedAt: "2024-02-03T10:00:00Z",
  symbol: "SPY",
  priceSource: "Yahoo Finance",
  totalReturn: 0.3123,
  annualisedReturn: 0.3123,
  sharpeRatio: 1.45,
  sortinoRatio: null,
  maxDrawdown: 0.0871,
  winRate: 0.6,
  profitFactor: 2.1,
  finalCapital: 131230,
  equityCurve: [
    { date: "2023-01-03", equity: 100000, benchmark: 100000, drawdown: 0 },
    { date: "2023-06-01", equity: 112000, benchmark: 108000, drawdown: -1 },
    { date: "2023-12-29", equity: 131230, benchmark: 124000, drawdown: 0 },
  ],
};

const setup = (route) => {
  const store = configureStore({
    reducer: { auth: authReducer, strategies: strategiesReducer },
  });
  render(
    <Provider store={store}>
      <PaperProvider>
        <BacktestScreen route={route} />
      </PaperProvider>
    </Provider>,
  );
  return store;
};

describe("BacktestScreen", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    researchService.getStrategies.mockResolvedValue(STRATEGIES);
  });

  it("shows returns as percentages (the API sends fractions)", async () => {
    researchService.runBacktest.mockResolvedValue(RESULT);
    setup();
    fireEvent.press(await screen.findByText("Run backtest"));
    // 0.3123 is 31.23%, not "0.31%".
    expect((await screen.findAllByText("31.23%")).length).toBe(2);
    expect(screen.getByText("-8.7%")).toBeTruthy();
    expect(screen.getByText("60.00%")).toBeTruthy();
    expect(screen.getByText("1.45")).toBeTruthy();
    // Not measurable stays N/A rather than 0.
    expect(screen.getByText("N/A")).toBeTruthy();
    expect(screen.getByText("$131,230.00")).toBeTruthy();
  });

  it("labels the run and draws the equity curve against the benchmark", async () => {
    researchService.runBacktest.mockResolvedValue(RESULT);
    setup();
    fireEvent.press(await screen.findByText("Run backtest"));
    expect(
      await screen.findByText(/Run 2024-02-03 · SPY · Yahoo Finance/),
    ).toBeTruthy();
    expect(screen.getByText("Equity curve vs benchmark")).toBeTruthy();
    expect(
      screen.getByLabelText("Backtest equity curve versus benchmark"),
    ).toBeTruthy();
  });

  it("preselects the strategy it was opened for", async () => {
    researchService.runBacktest.mockResolvedValue(RESULT);
    setup({ params: { strategyId: "s2" } });
    fireEvent.press(await screen.findByText("Run backtest"));
    await waitFor(() =>
      expect(researchService.runBacktest).toHaveBeenCalledWith(
        "s2",
        "2023-01-01",
        "2024-01-01",
        100000,
      ),
    );
  });

  it("refreshes the strategies after a run so cards show the new run", async () => {
    researchService.runBacktest.mockResolvedValue(RESULT);
    setup();
    fireEvent.press(await screen.findByText("Run backtest"));
    await screen.findByText("Equity curve vs benchmark");
    await waitFor(() =>
      expect(strategyService.getStrategies).toHaveBeenCalled(),
    );
  });

  it("shows the server's reason when the backtest fails", async () => {
    researchService.runBacktest.mockRejectedValue({
      message: "No price history for XYZ",
    });
    setup();
    fireEvent.press(await screen.findByText("Run backtest"));
    expect(await screen.findByText("No price history for XYZ")).toBeTruthy();
  });

  it("states the cost assumptions and offers the SPY comparison", async () => {
    setup();
    expect(
      await screen.findByText(
        /Single-symbol runs use 0.1% commission and 1 bp slippage per fill/,
      ),
    ).toBeTruthy();
    expect(screen.getByText(/Compare SPY strategies/)).toBeTruthy();
  });
});
