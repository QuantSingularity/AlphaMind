import { configureStore } from "@reduxjs/toolkit";
import { fireEvent, render, screen } from "@testing-library/react-native";
import { Alert } from "react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import MoreScreen from "../../screens/MoreScreen";
import authReducer from "../../store/slices/authSlice";

const mockNavigate = jest.fn();
jest.mock("@react-navigation/native", () => ({
  ...jest.requireActual("@react-navigation/native"),
  useNavigation: () => ({ navigate: mockNavigate }),
}));
jest.mock("../../services/authService", () => ({
  authService: {
    logout: jest.fn(() => Promise.resolve()),
    login: jest.fn(),
    register: jest.fn(),
    checkAuth: jest.fn(),
  },
}));

const setup = () => {
  const store = configureStore({
    reducer: { auth: authReducer },
    preloadedState: {
      auth: {
        user: { name: "Jane Doe", email: "jane@example.com" },
        isAuthenticated: true,
        loading: false,
        error: null,
      },
    },
  });
  render(
    <Provider store={store}>
      <PaperProvider>
        <MoreScreen navigation={{ navigate: mockNavigate }} />
      </PaperProvider>
    </Provider>,
  );
  return store;
};

describe("MoreScreen", () => {
  beforeEach(() => jest.clearAllMocks());

  it("lists every workspace page the web app has", () => {
    setup();
    [
      "Home",
      "Trading",
      "Market Data",
      "Backtesting",
      "Alternative Data",
      "Research",
      "Documentation",
      "About",
      "Settings",
    ].forEach((label) => expect(screen.getByText(label)).toBeTruthy());
  });

  it("shows the signed-in user", () => {
    setup();
    expect(screen.getByText("Jane Doe")).toBeTruthy();
    expect(screen.getByText("jane@example.com")).toBeTruthy();
  });

  it("navigates to a page", () => {
    setup();
    fireEvent.press(screen.getByText("Alternative Data"));
    expect(mockNavigate).toHaveBeenCalledWith("AlternativeData");
  });

  it("has a Sign out button that confirms before signing out", async () => {
    const alertSpy = jest.spyOn(Alert, "alert").mockImplementation(() => {});
    const store = setup();
    fireEvent.press(screen.getByTestId("sign-out-button"));
    expect(alertSpy).toHaveBeenCalledWith(
      "Sign Out",
      "Are you sure you want to sign out?",
      expect.any(Array),
    );
    await alertSpy.mock.calls[0][2][1].onPress();
    await new Promise((r) => setTimeout(r, 0));
    expect(store.getState().auth.isAuthenticated).toBe(false);
    alertSpy.mockRestore();
  });
});
