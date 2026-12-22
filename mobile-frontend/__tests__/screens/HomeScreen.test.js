import { configureStore } from "@reduxjs/toolkit";
import { fireEvent, render, screen } from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import HomeScreen from "../../screens/HomeScreen";
import authReducer from "../../store/slices/authSlice";
import settingsReducer from "../../store/slices/settingsSlice";

jest.mock("../../store/settingsListener", () => ({
  settingsListenerMiddleware: {
    middleware: () => (next) => (action) => next(action),
  },
}));

jest.mock("react-native-safe-area-context", () => {
  const React = require("react");
  const insets = { top: 0, bottom: 0, left: 0, right: 0 };
  const SafeAreaInsetsContext = React.createContext(insets);
  return {
    SafeAreaProvider: ({ children }) => children,
    SafeAreaView: ({ children, style }) =>
      React.createElement("View", { style }, children),
    useSafeAreaInsets: () => insets,
    SafeAreaConsumer: SafeAreaInsetsContext.Consumer,
    SafeAreaInsetsContext,
  };
});

const createStore = (user = null) =>
  configureStore({
    reducer: { auth: authReducer, settings: settingsReducer },
    preloadedState: {
      auth: { user, isAuthenticated: !!user, loading: false, error: null },
    },
  });

const setup = (user = null) => {
  const navigation = { navigate: jest.fn() };
  render(
    <Provider store={createStore(user)}>
      <PaperProvider>
        <HomeScreen navigation={navigation} />
      </PaperProvider>
    </Provider>,
  );
  return navigation;
};

describe("HomeScreen (public home page)", () => {
  it("renders the hero, capabilities and backtest sections", () => {
    setup();
    expect(screen.getByText("testable strategies")).toBeTruthy();
    expect(screen.getByText("Five areas, one workspace")).toBeTruthy();
    expect(screen.getByText("Alternative Data")).toBeTruthy();
    expect(screen.getByText("Quant Research")).toBeTruthy();
    expect(screen.getByText("Execution Engine")).toBeTruthy();
    expect(screen.getByText("Risk Management")).toBeTruthy();
    expect(screen.getByText("Backtests on real prices")).toBeTruthy();
    expect(screen.getByText("Models that learn the regime")).toBeTruthy();
  });

  it("offers sign up and sign in to a guest", () => {
    const navigation = setup();
    fireEvent.press(screen.getByText("Get started free"));
    expect(navigation.navigate).toHaveBeenCalledWith("Register");
    fireEvent.press(screen.getByTestId("sign-in-top"));
    expect(navigation.navigate).toHaveBeenCalledWith("Login");
    expect(screen.queryByText("Open dashboard")).toBeNull();
  });

  it("offers the dashboard instead once signed in", () => {
    const navigation = setup({ name: "Jane Doe", email: "jane@example.com" });
    expect(screen.queryByText("Get started free")).toBeNull();
    fireEvent.press(screen.getByText("Open dashboard, Jane"));
    expect(navigation.navigate).toHaveBeenCalledWith("Tabs");
    fireEvent.press(screen.getByTestId("open-dashboard-top"));
    expect(navigation.navigate).toHaveBeenCalledTimes(2);
  });

  it("links to the public Documentation, Research and About pages", () => {
    const navigation = setup();
    fireEvent.press(screen.getByText("Docs"));
    expect(navigation.navigate).toHaveBeenCalledWith("Documentation");
    fireEvent.press(screen.getByText("Research"));
    expect(navigation.navigate).toHaveBeenCalledWith("Research");
    fireEvent.press(screen.getByText("About"));
    expect(navigation.navigate).toHaveBeenCalledWith("About");
  });

  it("labels what works today and what is only a research module", () => {
    setup();
    expect(screen.getAllByText("Working").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Research module").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Not connected").length).toBeGreaterThan(0);
    expect(
      screen.getByText(
        "Track paper holdings and cash. Automated portfolio construction is unavailable.",
      ),
    ).toBeTruthy();
    expect(
      screen.getByText(/Backtests use a transformer or DDPG/),
    ).toBeTruthy();
  });
});
