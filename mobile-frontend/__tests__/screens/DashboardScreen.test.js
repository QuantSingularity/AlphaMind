import { configureStore } from "@reduxjs/toolkit";
import { fireEvent, render, screen } from "@testing-library/react-native";
import { Alert } from "react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import DashboardScreen from "../../screens/DashboardScreen";
import authReducer from "../../store/slices/authSlice";
import portfolioReducer from "../../store/slices/portfolioSlice";
import settingsReducer from "../../store/slices/settingsSlice";

jest.mock("../../services/marketService", () => ({
  marketService: {
    getStatus: jest.fn(() =>
      Promise.resolve({
        primarySource: "yahoo_finance",
        primaryDataType: "delayed",
        yahooAvailable: true,
      }),
    ),
  },
}));

// Thunks are replaced so the screen can be tested without the network.
const mockClosePosition = jest.fn((id) => ({
  type: "portfolio/closePositionMock",
  payload: id,
}));
jest.mock("../../store/slices/portfolioSlice", () => {
  const initialState = {
    data: null,
    performance: [],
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
  return {
    __esModule: true,
    default: (state = initialState) => state,
    fetchPortfolio: jest.fn(() => () => Promise.resolve()),
    fetchPerformance: jest.fn(() => () => Promise.resolve()),
    fetchHoldings: jest.fn(() => () => Promise.resolve()),
    fetchPositions: jest.fn(() => () => Promise.resolve()),
    closePosition: (id) => mockClosePosition(id),
    clearError: () => ({ type: "portfolio/clearError" }),
    resetPortfolio: () => ({ type: "portfolio/resetPortfolio" }),
  };
});

const mockPortfolioData = {
  id: "port-001",
  totalValue: 1250345.67,
  cash: 25430.5,
  dailyPnL: 15678.9,
  totalPnL: 25430.5,
};

const createMockStore = ({ portfolio = {}, authUser = null } = {}) =>
  configureStore({
    reducer: {
      auth: authReducer,
      portfolio: portfolioReducer,
      settings: settingsReducer,
    },
    preloadedState: {
      auth: {
        user: authUser,
        isAuthenticated: !!authUser,
        loading: false,
        error: null,
      },
      portfolio: {
        data: null,
        performance: [],
        holdings: [],
        positions: [],
        loading: false,
        performanceLoading: false,
        holdingsLoading: false,
        positionsLoading: false,
        closingId: null,
        error: null,
        lastUpdated: null,
        ...portfolio,
      },
      settings: {
        theme: "light",
        notifications: {
          tradeAlerts: true,
          researchUpdates: true,
          priceAlerts: true,
        },
        displayPreferences: {
          currency: "USD",
          decimalPlaces: 2,
          chartType: "line",
        },
      },
    },
  });

const renderWithProviders = (store) =>
  render(
    <Provider store={store}>
      <PaperProvider>
        <DashboardScreen />
      </PaperProvider>
    </Provider>,
  );

describe("DashboardScreen", () => {
  beforeEach(() => jest.clearAllMocks());

  it("renders the Trading Dashboard title and subtitle", () => {
    renderWithProviders(createMockStore());
    expect(screen.getByText("Dashboard")).toBeTruthy();
    expect(
      screen.getByText("Paper portfolio at delayed market prices"),
    ).toBeTruthy();
  });

  it("welcomes the signed-in user by first name", () => {
    renderWithProviders(
      createMockStore({
        authUser: { name: "John Doe", email: "john@example.com" },
      }),
    );
    expect(screen.getByText("Welcome back, John")).toBeTruthy();
  });

  it("renders the four KPI titles from the web dashboard", () => {
    renderWithProviders(createMockStore());
    expect(screen.getByText("Total Value")).toBeTruthy();
    expect(screen.getByText("Daily P&L")).toBeTruthy();
    expect(screen.getByText("Total P&L")).toBeTruthy();
    expect(screen.getByText("Cash")).toBeTruthy();
  });

  it("renders KPI cards with portfolio data", () => {
    renderWithProviders(
      createMockStore({ portfolio: { data: mockPortfolioData } }),
    );
    expect(screen.getByText("$1,250,345.67")).toBeTruthy();
    expect(screen.getByText("+$15,678.90")).toBeTruthy();
  });

  it("shows the empty states for the curve and positions", () => {
    renderWithProviders(createMockStore());
    expect(screen.getByText("No performance data yet")).toBeTruthy();
    expect(screen.getByText("No open positions")).toBeTruthy();
  });

  it("shows the market data source badge", async () => {
    renderWithProviders(createMockStore());
    expect(await screen.findByText(/Delayed/)).toBeTruthy();
  });

  it("lists open positions and closes one after confirmation", () => {
    const alertSpy = jest.spyOn(Alert, "alert").mockImplementation(() => {});
    renderWithProviders(
      createMockStore({
        portfolio: {
          data: mockPortfolioData,
          positions: [
            {
              id: "p1",
              ticker: "AAPL",
              quantity: 10,
              entryPrice: 150,
              currentPrice: 160,
              unrealizedPnL: 100,
            },
          ],
        },
      }),
    );
    expect(screen.getByText("AAPL")).toBeTruthy();
    expect(screen.getByText("+$100.00")).toBeTruthy();

    fireEvent.press(screen.getByText("Close"));
    expect(alertSpy).toHaveBeenCalledWith(
      "Close position",
      "Close your AAPL position?",
      expect.any(Array),
    );
    // Confirm: second button is the destructive action.
    alertSpy.mock.calls[0][2][1].onPress();
    expect(mockClosePosition).toHaveBeenCalledWith("p1");
    alertSpy.mockRestore();
  });
});
