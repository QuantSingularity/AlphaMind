import { render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { ThemeProvider } from "../contexts/ThemeContext";
import { Home } from "./Home";

const renderHome = () =>
  render(
    <ThemeProvider>
      <BrowserRouter>
        <Home />
      </BrowserRouter>
    </ThemeProvider>,
  );

describe("Home Page", () => {
  it("renders hero section", () => {
    renderHome();
    expect(screen.getByText(/Where market data/i)).toBeInTheDocument();
    expect(screen.getByText(/testable strategies/i)).toBeInTheDocument();
    expect(screen.getByText(/No real money, no broker/i)).toBeInTheDocument();
  });

  it("renders capabilities section", () => {
    renderHome();
    expect(screen.getByText("Four areas, one workspace")).toBeInTheDocument();
    expect(screen.getByText("Alternative Data")).toBeInTheDocument();
    expect(screen.getByText("Quant Research")).toBeInTheDocument();
    expect(screen.getByText("Execution Engine")).toBeInTheDocument();
  });

  it("renders backtested performance table", () => {
    renderHome();
    expect(screen.getByText("Backtests on real prices")).toBeInTheDocument();
    expect(
      screen.getByRole("columnheader", { name: "Sharpe" }),
    ).toBeInTheDocument();
    // Real figures from metrics.json, not invented ones.
    expect(
      screen.getAllByText("Buy and hold SPY (benchmark)").length,
    ).toBeGreaterThan(0);
    expect(screen.getAllByText("+98.1%").length).toBeGreaterThan(0);
    expect(screen.queryByText("Win Rate")).not.toBeInTheDocument();
  });

  it("renders a primary call to action", () => {
    renderHome();
    expect(screen.getByText(/Get started free/i)).toBeInTheDocument();
  });

  it("shows the real research charts with their source", async () => {
    renderHome();
    // The charts load lazily, so wait for them.
    expect(await screen.findByText("Growth of $100,000")).toBeInTheDocument();
    expect(screen.getByText("Calendar-year returns")).toBeInTheDocument();
    expect(screen.getByText(/Yahoo Finance daily closes/i)).toBeInTheDocument();
  });
});
