import api from "../../services/api";
import { strategyService } from "../../services/strategyService";

jest.mock("../../services/api", () => ({
  __esModule: true,
  default: { get: jest.fn(), post: jest.fn(), patch: jest.fn() },
}));

describe("strategyService", () => {
  beforeEach(() => jest.clearAllMocks());

  it("lists strategies", async () => {
    api.get.mockResolvedValue({ data: [{ id: "a" }] });
    expect(await strategyService.getStrategies()).toEqual([{ id: "a" }]);
    expect(api.get).toHaveBeenCalledWith("/api/v1/strategies/");
  });

  it("fetches an equity curve", async () => {
    api.get.mockResolvedValue({ data: { equityCurve: [] } });
    await strategyService.getEquityCurve("a");
    expect(api.get).toHaveBeenCalledWith("/api/v1/strategies/a/equity-curve");
  });

  it("activates and deactivates", async () => {
    api.post.mockResolvedValue({ data: { id: "a" } });
    await strategyService.activate("a");
    await strategyService.deactivate("a");
    expect(api.post).toHaveBeenNthCalledWith(
      1,
      "/api/v1/strategies/a/activate",
    );
    expect(api.post).toHaveBeenNthCalledWith(
      2,
      "/api/v1/strategies/a/deactivate",
    );
  });

  it("patches parameters", async () => {
    api.patch.mockResolvedValue({ data: { id: "a" } });
    await strategyService.update("a", { parameters: { x: 2 } });
    expect(api.patch).toHaveBeenCalledWith("/api/v1/strategies/a", {
      parameters: { x: 2 },
    });
  });

  it("creates a strategy", async () => {
    api.post.mockResolvedValue({ data: { id: "new" } });
    const body = { name: "A", type: "trend", description: "x", parameters: {} };
    expect(await strategyService.create(body)).toEqual({ id: "new" });
    expect(api.post).toHaveBeenCalledWith("/api/v1/strategies/", body);
  });

  it("reads a strategy's run history", async () => {
    api.get.mockResolvedValue({ data: [{ id: "r1" }] });
    expect(await strategyService.getRunHistory("a b")).toEqual([{ id: "r1" }]);
    expect(api.get).toHaveBeenCalledWith("/api/v1/strategies/a%20b/backtests");
  });
});
