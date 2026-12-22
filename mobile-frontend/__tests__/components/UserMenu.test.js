import { configureStore } from "@reduxjs/toolkit";
import { fireEvent, render, screen } from "@testing-library/react-native";
import { Alert } from "react-native";
import { Provider as PaperProvider } from "react-native-paper";
import { Provider } from "react-redux";
import HeaderActions from "../../components/HeaderActions";
import authReducer from "../../store/slices/authSlice";
import settingsReducer from "../../store/slices/settingsSlice";

const mockNavigate = jest.fn();
jest.mock("@react-navigation/native", () => ({
  ...jest.requireActual("@react-navigation/native"),
  useNavigation: () => ({ navigate: mockNavigate }),
}));
jest.mock("../../store/settingsListener", () => ({
  settingsListenerMiddleware: {
    middleware: () => (next) => (action) => next(action),
  },
}));
jest.mock("../../services/authService", () => ({
  authService: { logout: jest.fn(() => Promise.resolve()) },
}));

const setup = (user) => {
  const store = configureStore({
    reducer: { auth: authReducer, settings: settingsReducer },
    preloadedState: {
      auth: { user, isAuthenticated: !!user, loading: false, error: null },
    },
  });
  render(
    <Provider store={store}>
      <PaperProvider>
        <HeaderActions />
      </PaperProvider>
    </Provider>,
  );
  return store;
};

describe("HeaderActions / UserMenu", () => {
  beforeEach(() => jest.clearAllMocks());

  it("shows a Sign in button to guests", () => {
    setup(null);
    fireEvent.press(screen.getByText("Sign in"));
    expect(mockNavigate).toHaveBeenCalledWith("Login");
    expect(screen.queryByLabelText("Account menu")).toBeNull();
  });

  it("shows the account menu with Sign out to signed-in users", async () => {
    const alertSpy = jest.spyOn(Alert, "alert").mockImplementation(() => {});
    const store = setup({ name: "Jane Doe", email: "jane@example.com" });
    expect(screen.getByText("JD")).toBeTruthy();

    fireEvent.press(screen.getByLabelText("Account menu"));
    expect(await screen.findByText("Sign out")).toBeTruthy();
    expect(screen.getByText("Account settings")).toBeTruthy();
    expect(screen.getByText("jane@example.com")).toBeTruthy();

    fireEvent.press(screen.getByText("Sign out"));
    expect(alertSpy).toHaveBeenCalled();
    await alertSpy.mock.calls[0][2][1].onPress();
    await new Promise((r) => setTimeout(r, 0));
    expect(store.getState().auth.isAuthenticated).toBe(false);
    alertSpy.mockRestore();
  });
});
