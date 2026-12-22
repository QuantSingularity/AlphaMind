import { configureStore } from "@reduxjs/toolkit";
import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import StrategyBuilder from "../../components/StrategyBuilder";
import { strategyService } from "../../services/strategyService";
import authReducer from "../../store/slices/authSlice";
import strategiesReducer from "../../store/slices/strategiesSlice";

jest.mock("../../services/strategyService", () => ({
  strategyService: { create: jest.fn() },
}));

const setup = () => {
  const onRunBacktest = jest.fn();
  const store = configureStore({
    reducer: { auth: authReducer, strategies: strategiesReducer },
  });
  render(
    <Provider store={store}>
      <PaperProvider>
        <StrategyBuilder onRunBacktest={onRunBacktest} />
      </PaperProvider>
    </Provider>,
  );
  return { store, onRunBacktest };
};

const open = () => fireEvent.press(screen.getByText("New strategy"));

describe("StrategyBuilder", () => {
  beforeEach(() => jest.clearAllMocks());

  it("is collapsed until asked", () => {
    setup();
    expect(screen.queryByText("Save strategy")).toBeNull();
    open();
    expect(screen.getByText("Save strategy")).toBeTruthy();
    expect(screen.getByText("Moving average trend")).toBeTruthy();
  });

  it("saves a private strategy, adds it to the store and offers a backtest", async () => {
    strategyService.create.mockResolvedValue({
      id: "new1",
      name: "Mine",
      type: "momentum",
      status: "inactive",
    });
    const { store, onRunBacktest } = setup();
    open();
    fireEvent.changeText(screen.getByLabelText("Name"), "Mine");
    fireEvent.press(screen.getByText("Save strategy"));

    await waitFor(() =>
      expect(strategyService.create).toHaveBeenCalledWith({
        name: "Mine",
        type: "momentum",
        description: "Momentum",
        parameters: { symbol: "SPY", lookback: 20, threshold: 0.02 },
      }),
    );
    const link = await screen.findByText("Strategy saved · Run a backtest →");
    expect(store.getState().strategies.items.map((s) => s.id)).toEqual([
      "new1",
    ]);
    fireEvent.press(link);
    expect(onRunBacktest).toHaveBeenCalledWith("new1");
  });

  it("validates before calling the API", () => {
    setup();
    open();
    fireEvent.press(screen.getByText("Save strategy"));
    expect(screen.getByText("Enter a strategy name.")).toBeTruthy();
    expect(strategyService.create).not.toHaveBeenCalled();
  });

  it("switches fields for the DDPG method", () => {
    setup();
    open();
    fireEvent.press(screen.getByText("DDPG portfolio"));
    expect(screen.getByLabelText("Seed")).toBeTruthy();
    expect(screen.getByLabelText("Training episodes")).toBeTruthy();
    expect(screen.queryByLabelText("Ticker")).toBeNull();
    expect(screen.getByText(/final 20% of dates/)).toBeTruthy();
  });

  it("shows the server's reason when the save is refused", async () => {
    strategyService.create.mockRejectedValue({
      message: "Choose another strategy name",
    });
    setup();
    open();
    fireEvent.changeText(screen.getByLabelText("Name"), "Dup");
    fireEvent.press(screen.getByText("Save strategy"));
    expect(
      await screen.findByText("Choose another strategy name"),
    ).toBeTruthy();
    // The form stays open so the name can be changed.
    expect(screen.getByText("Save strategy")).toBeTruthy();
  });
});
