import api from "../../services/api";
import { researchService } from "../../services/researchService";

jest.mock("../../services/api", () => ({
  __esModule: true,
  default: { get: jest.fn(), post: jest.fn() },
}));

describe("researchService backtests", () => {
  beforeEach(() => jest.clearAllMocks());

  it("runs a backtest with a ten minute timeout (DDPG trains a model)", async () => {
    api.post.mockResolvedValue({ data: { totalReturn: 0.1 } });
    const result = await researchService.runBacktest(
      "s1",
      "2023-01-01",
      "2024-01-01",
      100000,
    );
    expect(result).toEqual({ totalReturn: 0.1 });
    expect(api.post).toHaveBeenCalledWith(
      "/api/v1/backtest/",
      {
        strategyId: "s1",
        startDate: "2023-01-01",
        endDate: "2024-01-01",
        initialCapital: 100000,
      },
      { timeout: 600000 },
    );
  });

  it("compares SPY strategies with a two minute timeout", async () => {
    api.post.mockResolvedValue({ data: { rows: [] } });
    const body = {
      startDate: "2023-01-01",
      endDate: "2024-01-01",
      initialCapital: 100000,
      commissionBps: 10,
      slippageBps: 1,
    };
    expect(await researchService.compareSpy(body)).toEqual({ rows: [] });
    expect(api.post).toHaveBeenCalledWith("/api/v1/backtest/compare", body, {
      timeout: 120000,
    });
  });

  it("reads the correlation matrix and risk radar", async () => {
    api.get.mockResolvedValue({ data: [] });
    await researchService.getCorrelationMatrix();
    await researchService.getRiskRadar();
    expect(api.get).toHaveBeenNthCalledWith(
      1,
      "/api/v1/risk/correlation-matrix",
    );
    expect(api.get).toHaveBeenNthCalledWith(2, "/api/v1/risk/radar");
  });
});
