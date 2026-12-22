import { render, screen } from "@testing-library/react-native";
import { Provider as PaperProvider } from "react-native-paper";
import RunLabel from "../../components/RunLabel";

const renderLabel = (run) =>
  render(
    <PaperProvider>
      <RunLabel run={run} />
    </PaperProvider>,
  );

describe("RunLabel", () => {
  it("shows dates, capital, run date, symbol and price source", () => {
    renderLabel({
      startDate: "2023-01-01",
      endDate: "2024-01-01",
      initialCapital: 100000,
      completedAt: "2024-02-03T10:00:00Z",
      symbol: "SPY",
      priceSource: "Yahoo Finance",
    });
    expect(
      screen.getByText(/2023-01-01 – 2024-01-01 · \$100,000.00/),
    ).toBeTruthy();
    expect(
      screen.getByText(/Run 2024-02-03 · SPY · Yahoo Finance/),
    ).toBeTruthy();
    expect(screen.queryByText(/Validation/)).toBeNull();
    expect(screen.queryByText(/Seed/)).toBeNull();
  });

  it("falls back to N/A when the run has no stored details", () => {
    renderLabel({ startDate: "a", endDate: "b", initialCapital: 1 });
    expect(
      screen.getByText(/Run N\/A · N\/A · Source unavailable/),
    ).toBeTruthy();
  });

  it("shows the DDPG validation split and seed", () => {
    renderLabel({
      startDate: "a",
      endDate: "b",
      initialCapital: 1,
      testStart: "2023-10-01",
      testEnd: "2024-01-01",
      validationReturn: 0.05,
      seed: 42,
      episodes: 25,
      maxSteps: 60,
    });
    expect(
      screen.getByText(/Validation 5.00% · Test 2023-10-01 – 2024-01-01/),
    ).toBeTruthy();
    expect(screen.getByText(/Seed 42 · 25 episodes × 60 steps/)).toBeTruthy();
  });

  it("renders nothing without a run", () => {
    renderLabel(null);
    expect(screen.queryByTestId("run-label")).toBeNull();
  });
});
