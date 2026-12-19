import { configureStore } from "@reduxjs/toolkit";
import { render, screen } from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import HomeScreen from "../../screens/HomeScreen";
import authReducer from "../../store/slices/authSlice";
import portfolioReducer from "../../store/slices/portfolioSlice";
import settingsReducer from "../../store/slices/settingsSlice";

// Standalone mock - avoids jest.requireActual issues with toolkit/immer
jest.mock("../../store/slices/portfolioSlice", () => {
  const initialState = {
    data: null,
    performance: [],
    holdings: [],
    loading: false,
    performanceLoading: false,
    holdingsLoading: false,
    error: null,
    lastUpdated: null,
  };
  function portfolioReducer(state = initialState, action) {
    if (action.type === "portfolio/clearError")
      return { ...state, error: null };
    if (action.type === "portfolio/resetPortfolio") return initialState;
    return state;
  }
  return {
    __esModule: true,
    default: portfolioReducer,
    fetchPortfolio: jest.fn(() => () => Promise.resolve()),
    fetchPerformance: jest.fn(() => () => Promise.resolve()),
    fetchHoldings: jest.fn(() => () => Promise.resolve()),
    clearError: () => ({ type: "portfolio/clearError" }),
    resetPortfolio: () => ({ type: "portfolio/resetPortfolio" }),
  };
});

const mockPortfolioData = {
  id: "port-001",
  name: "AlphaMind Main Portfolio",
  totalValue: 1250345.67,
  cash: 25430.5,
  dailyPnL: 15678.9,
  totalPnL: 25430.5,
  allocation: [],
};

const createMockStore = (portfolioData = null, authUser = null) =>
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
        data: portfolioData,
        performance: [],
        holdings: [],
        loading: false,
        performanceLoading: false,
        holdingsLoading: false,
        error: null,
        lastUpdated: null,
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
        <HomeScreen />
      </PaperProvider>
    </Provider>,
  );

describe("HomeScreen", () => {
  it("renders the dashboard title", () => {
    renderWithProviders(createMockStore());
    expect(screen.getByText("Dashboard")).toBeTruthy();
  });

  it("shows welcome message with user name when logged in", () => {
    const store = createMockStore(null, {
      name: "John Doe",
      email: "john@example.com",
    });
    renderWithProviders(store);
    expect(screen.getByText("John Doe")).toBeTruthy();
    expect(screen.getByText("Welcome back, ")).toBeTruthy();
  });

  it("shows welcome with email when name not set", () => {
    const store = createMockStore(null, {
      email: "john@example.com",
    });
    renderWithProviders(store);
    expect(screen.getByText("john@example.com")).toBeTruthy();
  });

  it("renders all KPI card titles", () => {
    renderWithProviders(createMockStore());
    expect(screen.getByText("Portfolio Value")).toBeTruthy();
    expect(screen.getByText("Daily P&L")).toBeTruthy();
    expect(screen.getByText("Total P&L")).toBeTruthy();
    expect(screen.getByText("Cash")).toBeTruthy();
  });

  it("renders KPI cards with zero values when no data", () => {
    renderWithProviders(createMockStore());
    expect(screen.getAllByText("$0.00")).toHaveLength(2);
    expect(screen.getAllByText("0.0%")).toHaveLength(2);
  });

  it("renders KPI cards with portfolio data", () => {
    const store = createMockStore(mockPortfolioData);
    renderWithProviders(store);
    expect(screen.getByText("$1,250,345.67")).toBeTruthy();
    expect(screen.getByText("+$15,678.90")).toBeTruthy();
  });

  it("shows subtitle text", () => {
    renderWithProviders(createMockStore());
    expect(
      screen.getByText("Paper portfolio at delayed market prices"),
    ).toBeTruthy();
  });

  it("shows performance section label", () => {
    renderWithProviders(createMockStore());
    expect(screen.getByText("Backtests on real prices")).toBeTruthy();
  });
});
