import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Coffee, TrendingUp } from "lucide-react";
import type { DailySummary } from "../types";

const COLORS = ["#4318ff", "#6b4eff", "#21c8f6", "#8ee3f5", "#ff8a65", "#a8b3cf"];

const compactDate = (value: string) =>
  new Intl.DateTimeFormat("en", { month: "short", day: "numeric" }).format(
    new Date(`${value}T00:00:00`),
  );

const currency = (value: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);

const tooltipStyle = {
  background: "rgba(255, 255, 255, 0.96)",
  border: "1px solid #e7eaf6",
  borderRadius: "14px",
  boxShadow: "0 12px 36px rgba(28, 39, 94, 0.12)",
  fontSize: "12px",
};

export function PerformanceChart({ history }: { history: DailySummary[] }) {
  const data = history.slice(-16).map((day) => ({
    date: compactDate(day.date),
    customers: day.total_customers,
    profit: Number(day.total_profit.toFixed(2)),
  }));

  return (
    <article className="panel performance-panel" id="performance">
      <div className="panel-header">
        <div>
          <span className="eyebrow">LAST 16 COMPLETED DAYS</span>
          <h2>Business rhythm</h2>
          <p>Customer demand and realized profit</p>
        </div>
        <div className="chart-legend">
          <span><i className="legend-violet" />Customers</span>
          <span><i className="legend-cyan" />Profit</span>
        </div>
      </div>

      <div className="performance-chart">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 16, right: 4, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="customerArea" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#4318ff" stopOpacity={0.26} />
                <stop offset="100%" stopColor="#4318ff" stopOpacity={0.01} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="#edf0f8" strokeDasharray="3 4" />
            <XAxis dataKey="date" tickLine={false} axisLine={false} tick={{ fill: "#a3aed0", fontSize: 11 }} />
            <YAxis yAxisId="left" tickLine={false} axisLine={false} tick={{ fill: "#a3aed0", fontSize: 11 }} />
            <YAxis yAxisId="right" orientation="right" hide />
            <Tooltip contentStyle={tooltipStyle} />
            <Area
              yAxisId="left"
              type="monotone"
              dataKey="customers"
              stroke="#4318ff"
              strokeWidth={3}
              fill="url(#customerArea)"
              dot={false}
              activeDot={{ r: 5, fill: "#4318ff", stroke: "#fff", strokeWidth: 3 }}
            />
            <Line
              yAxisId="right"
              type="monotone"
              dataKey="profit"
              stroke="#21c8f6"
              strokeWidth={3}
              dot={false}
              activeDot={{ r: 5, fill: "#21c8f6", stroke: "#fff", strokeWidth: 3 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}

export function CoffeeMixChart({ sales }: { sales: Record<string, number> }) {
  const data = Object.entries(sales)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([name, value]) => ({ name, value }));
  const total = data.reduce((sum, item) => sum + item.value, 0);

  return (
    <article className="panel coffee-panel">
      <div className="panel-header compact">
        <div>
          <span className="eyebrow">COFFEE MIX</span>
          <h2>Top pours</h2>
        </div>
        <div className="panel-icon"><Coffee size={18} /></div>
      </div>

      {data.length ? (
        <>
          <div className="donut-wrap">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data}
                  dataKey="value"
                  innerRadius={57}
                  outerRadius={82}
                  paddingAngle={3}
                  stroke="none"
                >
                  {data.map((entry, index) => (
                    <Cell key={entry.name} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={tooltipStyle} />
              </PieChart>
            </ResponsiveContainer>
            <div className="donut-center">
              <strong>{total}</strong>
              <span>cups</span>
            </div>
          </div>
          <div className="coffee-legend">
            {data.slice(0, 4).map((item, index) => (
              <div key={item.name}>
                <i style={{ backgroundColor: COLORS[index] }} />
                <span>{item.name}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="empty-chart">
          <Coffee size={28} />
          <strong>No cups poured yet</strong>
          <span>Start the simulation to fill this chart.</span>
        </div>
      )}
    </article>
  );
}

export function RevenueChart({ history }: { history: DailySummary[] }) {
  const data = history.slice(-10).map((day) => ({
    date: compactDate(day.date),
    revenue: Number(day.total_revenue.toFixed(2)),
    profit: Number(day.total_profit.toFixed(2)),
  }));

  return (
    <article className="panel revenue-panel">
      <div className="panel-header compact">
        <div>
          <span className="eyebrow">FINANCIAL PULSE</span>
          <h2>Revenue quality</h2>
        </div>
        <div className="panel-icon"><TrendingUp size={18} /></div>
      </div>
      <div className="revenue-chart">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barGap={-7} margin={{ top: 16, right: 0, left: -24, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="#edf0f8" />
            <XAxis dataKey="date" tickLine={false} axisLine={false} tick={{ fill: "#a3aed0", fontSize: 10 }} />
            <YAxis hide />
            <Tooltip contentStyle={tooltipStyle} formatter={(value) => currency(Number(value))} />
            <Bar dataKey="revenue" fill="#d9dfff" radius={[7, 7, 2, 2]} maxBarSize={22} />
            <Bar dataKey="profit" fill="#4318ff" radius={[7, 7, 2, 2]} maxBarSize={12} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </article>
  );
}

