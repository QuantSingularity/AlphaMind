import AsyncStorage from "@react-native-async-storage/async-storage";
import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react-native";
import { Alert } from "react-native";
import App from "../../App";
import { emitSessionExpired } from "../../services/sessionEvents";
import api from "../../services/api";

jest.mock("../../services/api", () => ({
  __esModule: true,
  default: {
    post: jest.fn(),
    get: jest.fn(),
    interceptors: {
      request: { use: jest.fn() },
      response: { use: jest.fn() },
    },
  },
}));

jest.mock("expo-constants", () => ({
  default: {
    expoConfig: {
      extra: { apiBaseUrl: "http://localhost:5000" },
    },
  },
}));

jest.mock("react-native-safe-area-context", () => {
  const React = require("react");
  const insets = { top: 0, bottom: 0, left: 0, right: 0 };
  const SafeAreaInsetsContext = React.createContext(insets);
  return {
    SafeAreaProvider: ({ children }) =>
      React.createElement(
        SafeAreaInsetsContext.Provider,
        { value: insets },
        children,
      ),
    SafeAreaView: ({ children, style }) =>
      React.createElement("View", { style }, children),
    useSafeAreaInsets: () => insets,
    SafeAreaConsumer: SafeAreaInsetsContext.Consumer,
    SafeAreaInsetsContext,
    initialWindowMetrics: {
      insets,
      frame: { x: 0, y: 0, width: 390, height: 844 },
    },
  };
});

const signedIn = async (user) => {
  await AsyncStorage.setItem("@alphamind/auth_token", "test-token");
  await AsyncStorage.setItem("@alphamind/user_data", JSON.stringify(user));
};

describe("App starts on the Home page", () => {
  beforeEach(async () => {
    jest.clearAllMocks();
    await AsyncStorage.clear();
    api.get.mockResolvedValue({ data: null });
  });

  it("opens on Home for a guest, not on the login screen", async () => {
    render(<App />);

    expect(await screen.findByText("testable strategies")).toBeTruthy();
    expect(screen.getByText("Get started free")).toBeTruthy();
    expect(screen.getByText("Five areas, one workspace")).toBeTruthy();
    expect(screen.queryByText("Create an Account")).toBeNull();
  }, 15000);

  it("goes from Home to Sign In and back", async () => {
    render(<App />);

    fireEvent.press(await screen.findByTestId("sign-in-top"));
    expect(await screen.findByText("Create an Account")).toBeTruthy();

    fireEvent.press(screen.getByText("Back to home"));
    expect(await screen.findByText("testable strategies")).toBeTruthy();
  }, 15000);

  it("goes from Home to Create account", async () => {
    render(<App />);

    fireEvent.press(await screen.findByText("Get started free"));
    expect(
      await screen.findByText("Already have an account? Sign In"),
    ).toBeTruthy();
  }, 15000);

  it("opens the public Documentation page without signing in", async () => {
    render(<App />);

    fireEvent.press(await screen.findByText("Docs"));
    await waitFor(() =>
      expect(screen.queryByText("Get started free")).toBeNull(),
    );
    expect(screen.getAllByText(/Documentation/).length).toBeGreaterThan(0);
  }, 15000);
});

describe("Signed-in flow", () => {
  beforeEach(async () => {
    jest.clearAllMocks();
    await AsyncStorage.clear();
    api.get.mockResolvedValue({ data: null });
  });

  it("still starts on Home with an Open dashboard button", async () => {
    await signedIn({ id: 1, name: "Jane Doe", email: "jane@example.com" });
    render(<App />);

    expect(await screen.findByText("Open dashboard, Jane")).toBeTruthy();
    expect(screen.queryByText("Get started free")).toBeNull();
  }, 15000);

  it("opens the dashboard with the welcome message and the Strategies tab", async () => {
    await signedIn({ id: 1, name: "Jane Doe", email: "jane@example.com" });
    render(<App />);

    fireEvent.press(await screen.findByText("Open dashboard, Jane"));
    expect(await screen.findByText("Welcome back, Jane")).toBeTruthy();

    fireEvent.press(screen.getByText("Strategies"));
    expect(await screen.findByText("Trading Strategies")).toBeTruthy();
    expect(screen.queryByText("Key Features")).toBeNull();
  }, 20000);

  it("signs out from the account menu and returns to Home", async () => {
    const alertSpy = jest.spyOn(Alert, "alert").mockImplementation(() => {});
    await signedIn({ id: 1, name: "Jane Doe", email: "jane@example.com" });
    render(<App />);

    fireEvent.press(await screen.findByText("Open dashboard, Jane"));
    fireEvent.press(await screen.findByLabelText("Account menu"));
    fireEvent.press(await screen.findByText("Sign out"));

    expect(alertSpy).toHaveBeenCalled();
    await alertSpy.mock.calls[0][2][1].onPress();

    expect(await screen.findByText("Get started free")).toBeTruthy();
    alertSpy.mockRestore();
  }, 20000);

  it("returns to Home when the API rejects the stored session", async () => {
    await signedIn({ id: 1, name: "Jane Doe", email: "jane@example.com" });
    render(<App />);

    fireEvent.press(await screen.findByText("Open dashboard, Jane"));
    expect(await screen.findByText("Welcome back, Jane")).toBeTruthy();

    // A data request came back 401 (token expired).
    await waitFor(() => emitSessionExpired());

    expect(await screen.findByText("Get started free")).toBeTruthy();
    expect(screen.queryByText("Welcome back, Jane")).toBeNull();
  }, 20000);
});
