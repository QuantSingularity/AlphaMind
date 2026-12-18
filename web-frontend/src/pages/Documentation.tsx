import type React from "react";
import { useState } from "react";

const sections = [
  {
    id: "getting-started",
    title: "Getting Started",
    content: [
      {
        heading: "Prerequisites",
        body: "Python 3.10+, Node.js 18+, Docker (optional), and API keys for alternative data sources.",
      },
      {
        heading: "Installation",
        body: `Clone the repository and install dependencies:\n\ngit clone https://github.com/quantsingularity/AlphaMind.git\ncd AlphaMind\npip install -r requirements.txt\nnpm install --prefix web-frontend`,
        isCode: true,
      },
      {
        heading: "Configuration",
        body: "Copy .env.example to .env and fill in your API keys and database credentials before starting the application.",
      },
    ],
  },
  {
    id: "strategies",
    title: "Trading Strategies",
    content: [
      {
        heading: "TFT Alpha Strategy",
        body: "A transformer forecaster (code/ai_models/forecasting) predicts next-day returns from a window of past returns. The ml_alpha backtest trains it on synthetic prices.",
      },
      {
        heading: "RL Portfolio Optimizer",
        body: "A DDPG agent (or PPO, when Stable-Baselines3 is installed) learns portfolio weights in a simulated trading environment. Used by rl_agent backtests.",
      },
      {
        heading: "Hybrid ML Strategy",
        body: "A research idea combining forecaster signals, RL position sizing and sentiment scores. Not implemented as a strategy and not measured.",
      },
    ],
  },
  {
    id: "alternative-data",
    title: "Alternative Data",
    content: [
      {
        heading: "Satellite Imagery",
        body: "Research module for satellite-derived signals such as parking-lot occupancy and shipping traffic. No satellite data provider is connected.",
      },
      {
        heading: "SEC Filings",
        body: "Research module with parsers for 8-K, 10-K and 13-F filings and an NLP pipeline for sentiment and forward-looking statements. Not connected to a live filing feed.",
      },
      {
        heading: "Social Sentiment",
        body: "Research module for per-ticker sentiment from social posts. No social media feed is connected.",
      },
    ],
  },
  {
    id: "risk",
    title: "Risk Management",
    content: [
      {
        heading: "Value at Risk (VaR)",
        body: "The Risk page reports historical one-day 95% VaR and CVaR, measured from a year of daily closes of your holdings. A Bayesian, regime-switching VaR exists as a research module.",
      },
      {
        heading: "Stress Testing",
        body: "Applies historical market falls (2008, COVID-19, 2022 and others) one for one to the current value of your holdings and reports the P&L impact.",
      },
      {
        heading: "Position Limits",
        body: "Not implemented yet. Paper orders are checked only for available cash and shares (no short selling).",
      },
    ],
  },
  {
    id: "api",
    title: "API Reference",
    content: [
      {
        heading: "Authentication",
        body: "All data endpoints require a Bearer token in the Authorization header. Get one from POST /api/auth/login or POST /api/auth/register.",
        isCode: false,
      },
      {
        heading: "Strategies Endpoints",
        body: `GET    /api/v1/strategies/         # List strategies\nPOST   /api/v1/strategies/         # Create a strategy\nGET    /api/v1/strategies/{id}     # One strategy\nPATCH  /api/v1/strategies/{id}     # Update a strategy\nDELETE /api/v1/strategies/{id}     # Delete a strategy\nPOST   /api/v1/strategies/{id}/activate`,
        isCode: true,
      },
      {
        heading: "Portfolio Endpoints",
        body: `GET  /api/v1/portfolio/                      # Your portfolio\nGET  /api/v1/portfolio/positions             # Open positions\nPOST /api/v1/portfolio/positions/{id}/close  # Sell at the latest price`,
        isCode: true,
      },
    ],
  },
];

export const Documentation: React.FC = () => {
  const [activeSection, setActiveSection] = useState(sections[0].id);

  const current = sections.find((s) => s.id === activeSection) ?? sections[0];

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-6 py-12">
      <div>
        <p className="am-eyebrow text-brand">Reference</p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-ink">
          Documentation
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Complete reference for the AlphaMind platform.
        </p>
      </div>

      <div className="flex flex-col gap-6 lg:flex-row">
        <nav className="shrink-0 lg:w-56">
          <div className="am-card p-4 lg:sticky lg:top-24">
            <ul className="space-y-1">
              {sections.map((section) => (
                <li key={section.id}>
                  <button
                    type="button"
                    onClick={() => setActiveSection(section.id)}
                    className={`w-full rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors ${
                      activeSection === section.id
                        ? "bg-brand-soft text-brand"
                        : "text-ink-muted hover:bg-surface-2 hover:text-ink"
                    }`}
                  >
                    {section.title}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </nav>

        <div className="min-w-0 flex-1">
          <div className="am-card space-y-6 p-6">
            <h2 className="font-display text-2xl font-semibold text-ink">
              {current.title}
            </h2>
            {current.content.map((item) => (
              <div key={item.heading}>
                <h3 className="mb-2 text-base font-semibold text-ink">
                  {item.heading}
                </h3>
                {item.isCode ? (
                  <pre className="overflow-x-auto whitespace-pre rounded-lg border border-line bg-surface-2 p-4 font-mono text-sm text-ink">
                    <code>{item.body}</code>
                  </pre>
                ) : (
                  <p className="text-sm leading-relaxed text-ink-muted">
                    {item.body}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Documentation;
