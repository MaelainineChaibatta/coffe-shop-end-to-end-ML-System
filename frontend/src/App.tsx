import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Bell,
  BrainCircuit,
  CircleDollarSign,
  CloudSun,
  Coffee,
  DollarSign,
  RefreshCw,
  ShoppingBag,
  Sparkles,
  Users,
} from "lucide-react";
import { dashboardApi } from "./api";
import type { DashboardData, DailySummary } from "./types";
import { Sidebar } from "./components/Sidebar";
import { MetricCard } from "./components/MetricCard";
import { CoffeeMixChart, PerformanceChart, RevenueChart } from "./components/Charts";
import { SimulatorPanel } from "./components/SimulatorPanel";
import { TransactionsTable } from "./components/TransactionsTable";


const currency = (value: number, digits = 0) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: digits,
  }).format(value);

const number = (value: number) =>
  new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value);

const fullDate = (value: string | null) => {
  if (!value) return "Waiting for virtual time";
  return new Intl.DateTimeFormat("en", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date(`${value.slice(0, 10)}T00:00:00`));
};

const percentChange = (current?: number, previous?: number) => {
  if (current === undefined || previous === undefined || previous === 0) return null;
  return ((current - previous) / previous) * 100;
};

function LoadingDashboard() {
  return (
    <div className="dashboard-loading" aria-label="Loading dashboard">
      <div className="loading-mark"><Coffee size={28} /></div>
      <strong>Warming up BrewPulse</strong>
      <span>Connecting to the coffee shop data stream…</span>
      <div className="loading-line"><i /></div>
    </div>
  );
}

function ForecastPanel({ data }: { data: DashboardData }) {
  const prediction = data.prediction;

  return (
    <article className="forecast-panel" id="forecasts">
      <div className="forecast-orb orb-one" />
      <div className="forecast-orb orb-two" />
      <div className="forecast-topline">
        <div className="forecast-badge"><Sparkles size={15} /> AI forecast</div>
        <span>{prediction ? `As of ${prediction.as_of_date}` : "Awaiting first close"}</span>
      </div>
      <div className="forecast-heading">
        <div>
          <h2>Tomorrow, decoded.</h2>
          <p>Champion models turn completed daily operations into the next decisions.</p>
        </div>
        <div className="forecast-brain"><BrainCircuit size={30} /></div>
      </div>

      {prediction ? (
        <div className="forecast-values">
          <div>
            <span>Customers tomorrow</span>
            <strong>{number(prediction.customers_next_day)}</strong>
            <small>expected visits</small>
          </div>
          <div>
            <span>Next 7-day profit</span>
            <strong>{currency(prediction.profit_next_7_days)}</strong>
            <small>forecast horizon</small>
          </div>
          <div>
            <span>Likely best seller</span>
            <strong className="coffee-prediction">{prediction.most_popular_coffee_next_7_days}</strong>
            <small>next seven days</small>
          </div>
        </div>
      ) : (
        <div className="forecast-empty">
          <BrainCircuit size={24} />
          <div>
            <strong>Models are ready</strong>
            <span>The first prediction appears automatically after a generated day closes.</span>
          </div>
        </div>
      )}
    </article>
  );
}

function HistoryTable({ history }: { history: DailySummary[] }) {
  return (
    <article className="panel history-panel">
      <div className="panel-header compact">
        <div>
          <span className="eyebrow">DAILY CLOSE</span>
          <h2>Recent performance</h2>
        </div>
        <span className="table-count">Completed days</span>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Customers</th>
              <th>Orders</th>
              <th>Revenue</th>
              <th>Profit</th>
              <th>Context</th>
            </tr>
          </thead>
          <tbody>
            {[...history].slice(-6).reverse().map((day) => (
              <tr key={day.date}>
                <td><strong>{day.date}</strong><small>{day.day_of_week}</small></td>
                <td>{day.total_customers}</td>
                <td>{day.total_transactions}</td>
                <td>{currency(day.total_revenue, 2)}</td>
                <td className="profit-cell">{currency(day.total_profit, 2)}</td>
                <td>
                  <span className="context-chip">
                    {day.is_promotion_day ? "Promotion" : day.weather_condition}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  );
}

export default function App() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const loadDashboard = useCallback(async (
    quiet = false,
    autoStart = false,
  ) => {
    if (quiet) setRefreshing(true);
    try {
      const [live, history, transactions, prediction, simulation] = await Promise.all([
        dashboardApi.getLiveMetrics(),
        dashboardApi.getHistory(30),
        dashboardApi.getRecentTransactions(20),
        dashboardApi.getLatestPrediction(),
        dashboardApi.getSimulationStatus(),
      ]);

      let activeSimulation = simulation;
      if (autoStart) {
        if (
          activeSimulation.tick_seconds !== 0.5 ||
          activeSimulation.virtual_minutes_per_tick !== 15
        ) {
          activeSimulation = await dashboardApi.setSimulationSpeed(0.5, 15);
        }
        if (activeSimulation.status !== "running") {
          activeSimulation = await dashboardApi.startSimulation();
        }
      }

      setData({
        live,
        history,
        transactions,
        prediction,
        simulation: activeSimulation,
      });
      setError(null);
      setLastUpdated(new Date());
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "The dashboard could not reach the API.",
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard(false, true);
    const poller = window.setInterval(() => void loadDashboard(true), 4000);
    return () => window.clearInterval(poller);
  }, [loadDashboard]);

  const historicalCoffeeSales = useMemo(() => {
    if (!data) return {};
    if (Object.keys(data.live.coffee_sales).length) return data.live.coffee_sales;
    return data.history.at(-1)?.coffee_sales ?? {};
  }, [data]);

  if (loading && !data) {
    return (
      <div className="page-stage">
        <LoadingDashboard />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="page-stage">
        <div className="fatal-error">
          <Coffee size={34} />
          <h1>Dashboard connection lost</h1>
          <p>{error}</p>
          <button
            type="button"
            onClick={() => void loadDashboard(false, true)}
          >
            Try again
          </button>
        </div>
      </div>
    );
  }

  const latest = data.history.at(-1);
  const previous = data.history.at(-2);
  const running = data.simulation.status === "running";
  const fallbackTopCoffee =
    data.live.top_coffee ??
    (latest
      ? Object.entries(latest.coffee_sales).sort((a, b) => b[1] - a[1])[0]?.[0]
      : null) ??
    "No live leader";

  return (
    <div className="page-stage">
      <div className="background-aurora aurora-one" />
      <div className="background-aurora aurora-two" />

      <div className="app-frame">
        <Sidebar />

        <main className="dashboard-main" id="overview">
          <header className="dashboard-header">
            <div>
              <span className="breadcrumb">Workspace / Live operations</span>
              <h1>Main dashboard</h1>
              <p>{fullDate(data.live.date ?? data.simulation.current_datetime)}</p>
            </div>
            <div className="header-actions">
              <div className={`live-chip ${running ? "live-chip-running" : ""}`}>
                <i />
                {running ? "Stream running" : "Stream paused"}
              </div>
              <button
                type="button"
                className="icon-button"
                onClick={() => void loadDashboard(true)}
                aria-label="Refresh dashboard"
                title={lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : "Refresh"}
              >
                <RefreshCw size={18} className={refreshing ? "spin" : ""} />
              </button>
              <button type="button" className="icon-button notification-button" aria-label="Notifications">
                <Bell size={18} />
                <i />
              </button>
              <div className="header-avatar">BP</div>
            </div>
          </header>

          {error && (
            <div className="error-banner" role="alert">
              <span>{error}</span>
              <button type="button" onClick={() => void loadDashboard(true)}>Reconnect</button>
            </div>
          )}

          <section className="metrics-grid" aria-label="Live business metrics">
            <MetricCard
              label="Customers today"
              value={number(data.live.total_customers)}
              helper="vs last closed day"
              trend={percentChange(latest?.total_customers, previous?.total_customers)}
              icon={<Users size={21} />}
              tone="violet"
            />
            <MetricCard
              label="Revenue today"
              value={currency(data.live.total_revenue, 2)}
              helper="live gross sales"
              trend={percentChange(latest?.total_revenue, previous?.total_revenue)}
              icon={<CircleDollarSign size={21} />}
              tone="blue"
            />
            <MetricCard
              label="Profit today"
              value={currency(data.live.total_profit, 2)}
              helper="after ingredient cost"
              trend={percentChange(latest?.total_profit, previous?.total_profit)}
              icon={<DollarSign size={21} />}
              tone="cyan"
            />
            <MetricCard
              label="Orders today"
              value={number(data.live.total_transactions)}
              helper={`${data.live.total_items_sold} items sold`}
              trend={percentChange(latest?.total_transactions, previous?.total_transactions)}
              icon={<ShoppingBag size={21} />}
              tone="orange"
            />
          </section>

          <section className="primary-grid">
            <PerformanceChart history={data.history} />
            <SimulatorPanel
              simulation={data.simulation}
            />
          </section>

          <section className="insights-grid">
            <ForecastPanel data={data} />
            <CoffeeMixChart sales={historicalCoffeeSales} />
            <RevenueChart history={data.history} />
          </section>

          <section className="bottom-grid">
            <TransactionsTable transactions={data.transactions} />
            <HistoryTable history={data.history} />
          </section>

          <footer className="dashboard-footer">
            <span>BrewPulse AI · Coffee shop predictive system</span>
            <span className="footer-context">
              <CloudSun size={14} />
              {latest?.weather_condition ?? "Context pending"}
              <i />
              <Coffee size={14} />
              {fallbackTopCoffee}
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}

