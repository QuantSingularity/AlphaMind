import type React from "react";
import { useMarketDataStatus } from "../hooks/useMarketData";
import { describeStatus } from "../utils/marketDataSource";

const DOT: Record<string, string> = {
  brand: "bg-brand",
  warn: "bg-warn",
  neutral: "bg-ink-faint",
};

/**
 * Shows which market data provider the backend is using right now
 * (delayed Yahoo Finance, end-of-day Polygon, or synthetic demo data).
 */
export const DataSourceBadge: React.FC<{ className?: string }> = ({
  className = "",
}) => {
  const { data, isError } = useMarketDataStatus();
  const { label, description, tone } = describeStatus(data, isError);
  return (
    <div
      className={`items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs text-ink-muted ${className}`}
      title={description}
      aria-label={`Market data source: ${label}. ${description}`}
      data-testid="data-source-badge"
    >
      <span className={`h-2 w-2 rounded-full ${DOT[tone]}`} />
      {label}
    </div>
  );
};

export default DataSourceBadge;
