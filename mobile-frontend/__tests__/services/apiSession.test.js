import AsyncStorage from "@react-native-async-storage/async-storage";

// Capture the response error handler the API client registers.
let onRejected;
jest.mock("axios", () => ({
  create: () => ({
    interceptors: {
      request: { use: jest.fn() },
      response: {
        use: (_ok, bad) => {
          onRejected = bad;
        },
      },
    },
  }),
}));
jest.mock("expo-constants", () => ({
  default: { expoConfig: { extra: { apiBaseUrl: "http://localhost:5000" } } },
}));

import { onSessionExpired } from "../../services/sessionEvents";
import "../../services/api";

const unauthorized = (url, data = {}) => ({
  config: { url },
  response: { status: 401, data },
});

describe("API client 401 handling", () => {
  beforeEach(async () => {
    await AsyncStorage.clear();
  });

  it("signs the user out when a data request is refused", async () => {
    const expired = jest.fn();
    const off = onSessionExpired(expired);
    await AsyncStorage.setItem("@alphamind/auth_token", "t");

    await expect(
      onRejected(
        unauthorized("/api/v1/portfolio/", { detail: "Token expired" }),
      ),
    ).rejects.toMatchObject({ status: 401, message: "Token expired" });

    expect(expired).toHaveBeenCalledTimes(1);
    expect(await AsyncStorage.getItem("@alphamind/auth_token")).toBeNull();
    off();
  });

  it("does not treat a wrong password as an expired session", async () => {
    const expired = jest.fn();
    const off = onSessionExpired(expired);
    await expect(
      onRejected(
        unauthorized("/api/auth/login", { detail: "Invalid credentials" }),
      ),
    ).rejects.toMatchObject({ status: 401, message: "Invalid credentials" });
    expect(expired).not.toHaveBeenCalled();
    off();
  });

  it("reports FastAPI's detail for other failures", async () => {
    await expect(
      onRejected({
        config: { url: "/api/v1/trading/orders" },
        response: { status: 400, data: { detail: "Not enough cash" } },
      }),
    ).rejects.toMatchObject({ status: 400, message: "Not enough cash" });
  });
});
