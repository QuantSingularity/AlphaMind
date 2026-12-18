import { render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { Home } from "./Home";

const renderHome = () =>
  render(
    <BrowserRouter>
      <Home />
    </BrowserRouter>,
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
    expect(screen.getByText("Sharpe")).toBeInTheDocument();
    // Real figures from metrics.json, not invented ones.
    expect(
      screen.getByText("Buy and hold SPY (benchmark)"),
    ).toBeInTheDocument();
    expect(screen.getByText("+98.1%")).toBeInTheDocument();
    expect(screen.queryByText("Win Rate")).not.toBeInTheDocument();
  });

  it("renders a primary call to action", () => {
    renderHome();
    expect(screen.getByText(/Get started free/i)).toBeInTheDocument();
  });
});
