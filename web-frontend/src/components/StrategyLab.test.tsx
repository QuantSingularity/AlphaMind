import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { expect, test, vi } from "vitest";
import apiService from "../services/api";
import { StrategyBuilder, RunHistory } from "./StrategyLab";

function mount(view: React.ReactNode) {
  return render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient()}>
        {view}
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

test("builder submits a numeric lookback and uppercase symbol", async () => {
  const save = vi
    .spyOn(apiService, "createStrategy")
    .mockRejectedValueOnce(new Error("Choose another strategy name"));
  mount(<StrategyBuilder />);
  fireEvent.click(screen.getByText("New strategy"));
  fireEvent.change(screen.getByLabelText("Name"), {
    target: { value: "Test trend" },
  });
  fireEvent.change(screen.getByLabelText("Method"), {
    target: { value: "trend" },
  });
  fireEvent.change(screen.getByLabelText("Ticker"), {
    target: { value: "spy" },
  });
  fireEvent.click(screen.getByText("Save strategy"));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Choose another strategy name",
  );
  expect(save).toHaveBeenCalledWith(
    expect.objectContaining({
      type: "trend",
      parameters: { lookback: 20, symbol: "SPY" },
    }),
  );
  save.mockRestore();
});
test("history labels synthetic runs and hides incomplete results", async () => {
  const run = {
    id: "a",
    startDate: "2022-01-01",
    endDate: "2023-01-01",
    initialCapital: 10000,
    priceSource: "synthetic",
    totalReturn: -0.08,
    status: "completed",
    sharpeRatio: null,
    totalTrades: null,
    maxDrawdown: 0.11,
    seed: 42,
    episodes: 10,
    maxSteps: 60,
  };
  const load = vi
    .spyOn(apiService, "getRunHistory")
    .mockResolvedValueOnce([
      run,
      { ...run, id: "b", status: "failed", totalReturn: 0.33 },
    ]);
  mount(<RunHistory id="s" />);
  expect(await screen.findByText("-8.00%")).toBeInTheDocument();
  expect(screen.getByText(/Seed 42/)).toBeInTheDocument();
  expect(screen.getByText(/synthetic/)).toBeInTheDocument();
  expect(screen.queryByText("33.00%")).toBeNull();
  load.mockRestore();
});
