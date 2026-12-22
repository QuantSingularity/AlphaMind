import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import CompareSpy from "../../components/CompareSpy";
import { researchService } from "../../services/researchService";

jest.mock("../../services/researchService", () => ({
  researchService: { compareSpy: jest.fn() },
}));

const REPORT = {
  startDate: "2023-01-03",
  endDate: "2023-12-29",
  initialCapital: 100000,
  commissionBps: 10,
  slippageBps: 1,
  completedAt: "2024-01-02T00:00:00Z",
  priceSource: "Yahoo Finance",
  symbol: "SPY",
  rows: [
    {
      name: "Momentum",
      totalReturn: 0.18,
      maxDrawdown: 0.07,
      sharpeRatio: 1.2,
      totalTrades: 4,
      fills: 8,
    },
    {
      name: "Buy and hold SPY",
      totalReturn: -0.02,
      maxDrawdown: 0.1,
      sharpeRatio: null,
      totalTrades: null,
      fills: 1,
    },
  ],
};

const setup = () =>
  render(
    <PaperProvider>
      <CompareSpy
        startDate="2023-01-01"
        endDate="2024-01-01"
        initialCapital={100000}
      />
    </PaperProvider>,
  );

const open = () => fireEvent.press(screen.getByText(/Compare SPY strategies/));

describe("CompareSpy", () => {
  beforeEach(() => jest.clearAllMocks());

  it("sends the form's dates and capital with the chosen costs", async () => {
    researchService.compareSpy.mockResolvedValue(REPORT);
    setup();
    open();
    fireEvent.changeText(screen.getByLabelText("Commission (bp)"), "5");
    fireEvent.press(screen.getByText("Compare returns"));
    await waitFor(() =>
      expect(researchService.compareSpy).toHaveBeenCalledWith({
        startDate: "2023-01-01",
        endDate: "2024-01-01",
        initialCapital: 100000,
        commissionBps: 5,
        slippageBps: 1,
      }),
    );
  });

  it("shows the ranked table and what was measured", async () => {
    researchService.compareSpy.mockResolvedValue(REPORT);
    setup();
    open();
    fireEvent.press(screen.getByText("Compare returns"));
    expect(await screen.findByText("Momentum")).toBeTruthy();
    expect(screen.getByText("Buy and hold SPY")).toBeTruthy();
    expect(screen.getByText("18.00%")).toBeTruthy();
    expect(
      screen.getByText(
        /10 bp commission · 1 bp slippage · Deterministic rules, no seed/,
      ),
    ).toBeTruthy();
    expect(
      screen.getByText(/Run 2024-01-02 · SPY · Yahoo Finance/),
    ).toBeTruthy();
  });

  it("validates the costs before calling the API", () => {
    setup();
    open();
    fireEvent.changeText(screen.getByLabelText("Slippage (bp)"), "500");
    fireEvent.press(screen.getByText("Compare returns"));
    expect(
      screen.getByText("Slippage must be from 0 to 200 basis points."),
    ).toBeTruthy();
    expect(researchService.compareSpy).not.toHaveBeenCalled();
  });

  it("shows the server's reason on failure", async () => {
    researchService.compareSpy.mockRejectedValue({
      message: "No price history for SPY",
    });
    setup();
    open();
    fireEvent.press(screen.getByText("Compare returns"));
    expect(await screen.findByText("No price history for SPY")).toBeTruthy();
  });
});
