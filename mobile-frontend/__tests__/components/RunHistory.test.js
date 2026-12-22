import { configureStore } from "@reduxjs/toolkit";
import { fireEvent, render, screen } from "@testing-library/react-native";
import { Share } from "react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import RunHistory from "../../components/RunHistory";
import { strategyService } from "../../services/strategyService";
import authReducer from "../../store/slices/authSlice";
import strategiesReducer from "../../store/slices/strategiesSlice";

jest.mock("../../services/strategyService", () => ({
  strategyService: { getRunHistory: jest.fn() },
}));

const RUNS = [
  {
    id: "r1",
    status: "completed",
    startDate: "2023-01-01",
    endDate: "2024-01-01",
    initialCapital: 100000,
    totalReturn: 0.2,
    sharpeRatio: 1.1,
    maxDrawdown: 0.08,
    totalTrades: 5,
    symbol: "SPY",
    priceSource: "Yahoo Finance",
  },
  {
    id: "r2",
    status: "completed",
    startDate: "2022-01-01",
    endDate: "2023-01-01",
    initialCapital: 100000,
    totalReturn: -0.1,
    sharpeRatio: null,
    maxDrawdown: 0.2,
    totalTrades: null,
  },
  { id: "r3", status: "running", totalReturn: 0 },
];

const setup = () =>
  render(
    <Provider
      store={configureStore({
        reducer: { auth: authReducer, strategies: strategiesReducer },
      })}
    >
      <PaperProvider>
        <RunHistory id="s1" />
      </PaperProvider>
    </Provider>,
  );

describe("RunHistory", () => {
  beforeEach(() => jest.clearAllMocks());

  it("lists completed runs only, with their figures", async () => {
    strategyService.getRunHistory.mockResolvedValue(RUNS);
    setup();
    expect(await screen.findByText("20.00%")).toBeTruthy();
    expect(screen.getByText("-10.00%")).toBeTruthy();
    expect(screen.getAllByTestId("run-label")).toHaveLength(2);
    expect(
      screen.getByText(/Sharpe 1.10 · Drawdown 8.00% · Round trips 5/),
    ).toBeTruthy();
    expect(
      screen.getByText(/Sharpe N\/A · Drawdown 20.00% · Round trips N\/A/),
    ).toBeTruthy();
  });

  it("shares the runs as CSV", async () => {
    strategyService.getRunHistory.mockResolvedValue(RUNS);
    const share = jest.spyOn(Share, "share").mockResolvedValue({});
    setup();
    fireEvent.press(await screen.findByText("Share CSV"));
    expect(share).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "backtest-runs.csv",
        message: expect.stringContaining('"r1"'),
      }),
    );
    expect(share.mock.calls[0][0].message).not.toContain('"r3"');
    share.mockRestore();
  });

  it("says when there are no completed runs", async () => {
    strategyService.getRunHistory.mockResolvedValue([RUNS[2]]);
    setup();
    expect(await screen.findByText("No completed runs yet.")).toBeTruthy();
  });

  it("shows the reason when the history cannot load", async () => {
    strategyService.getRunHistory.mockRejectedValue({ message: "Not found" });
    setup();
    expect(await screen.findByText("Not found")).toBeTruthy();
  });
});
