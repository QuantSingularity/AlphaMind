import { configureStore } from "@reduxjs/toolkit";
import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import TradingScreen from "../../screens/TradingScreen";
import { tradingService } from "../../services/tradingService";
import authReducer from "../../store/slices/authSlice";

const mockFetched = [];
const track = (name) => () => {
  mockFetched.push(name);
  return () => Promise.resolve();
};
jest.mock("../../store/slices/portfolioSlice", () => ({
  fetchPortfolio: jest.fn(
    () =>
      (...a) =>
        track("portfolio")()(...a),
  ),
  fetchPositions: jest.fn(
    () =>
      (...a) =>
        track("positions")()(...a),
  ),
  fetchHoldings: jest.fn(
    () =>
      (...a) =>
        track("holdings")()(...a),
  ),
  fetchPerformance: jest.fn(
    () =>
      (...a) =>
        track("performance")()(...a),
  ),
}));
jest.mock("../../services/tradingService", () => ({
  tradingService: {
    getOrders: jest.fn(),
    createOrder: jest.fn(),
    cancelOrder: jest.fn(),
  },
}));

const setup = () =>
  render(
    <Provider store={configureStore({ reducer: { auth: authReducer } })}>
      <PaperProvider>
        <TradingScreen />
      </PaperProvider>
    </Provider>,
  );

const fill = () => {
  fireEvent.changeText(screen.getByPlaceholderText("AAPL"), "msft");
  fireEvent.changeText(screen.getByPlaceholderText("100"), "500");
};

describe("TradingScreen", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockFetched.length = 0;
    tradingService.getOrders.mockResolvedValue([]);
  });

  it("shows the paper desk's refusal and keeps the ticket editable", async () => {
    tradingService.createOrder.mockRejectedValue({
      message: "Not enough cash",
    });
    setup();
    await screen.findByText("Submit buy order");
    fill();
    fireEvent.press(screen.getByText("Submit buy order"));
    expect(await screen.findByText("Not enough cash")).toBeTruthy();
    // What was typed is still there, so the order can be adjusted.
    expect(screen.getByPlaceholderText("AAPL").props.value).toBe("msft");
    expect(screen.getByPlaceholderText("100").props.value).toBe("500");
    expect(mockFetched).toEqual([]);
  });

  it("refreshes cash, positions, holdings and P&L after a fill", async () => {
    tradingService.createOrder.mockResolvedValue({
      id: "o1",
      status: "filled",
    });
    setup();
    await screen.findByText("Submit buy order");
    fill();
    fireEvent.press(screen.getByText("Submit buy order"));
    await waitFor(() =>
      expect(tradingService.createOrder).toHaveBeenCalledWith(
        expect.objectContaining({ ticker: "MSFT", side: "BUY", quantity: 500 }),
      ),
    );
    await waitFor(() =>
      expect(mockFetched.sort()).toEqual([
        "holdings",
        "performance",
        "portfolio",
        "positions",
      ]),
    );
  });
});
