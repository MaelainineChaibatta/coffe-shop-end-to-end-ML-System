import type { ReactNode } from "react";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";

interface MetricCardProps {
  label: string;
  value: string;
  helper: string;
  icon: ReactNode;
  trend?: number | null;
  tone: "violet" | "blue" | "cyan" | "orange";
}

export function MetricCard({
  label,
  value,
  helper,
  icon,
  trend,
  tone,
}: MetricCardProps) {
  const hasTrend = trend !== null && trend !== undefined && Number.isFinite(trend);
  const positive = (trend ?? 0) >= 0;

  return (
    <article className="metric-card">
      <div className={`metric-icon metric-${tone}`}>{icon}</div>
      <div className="metric-content">
        <span className="metric-label">{label}</span>
        <strong>{value}</strong>
        <div className="metric-helper">
          {hasTrend && (
            <span className={positive ? "trend-up" : "trend-down"}>
              {positive ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
              {Math.abs(trend ?? 0).toFixed(1)}%
            </span>
          )}
          <span>{helper}</span>
        </div>
      </div>
    </article>
  );
}

