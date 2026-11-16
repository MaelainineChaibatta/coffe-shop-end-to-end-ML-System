import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";


const liveMetrics = {
  date: "2026-11-16",
  virtual_datetime: "2026-11-16T10:15:00",
  simulation_status: "running",
  total_customers: 17,
  total_transactions: 12,
  total_items_sold: 21,
  total_revenue: 142.75,
  total_cost: 51.5,
  total_profit: 91.25,
  top_coffee: "Espresso",
  coffee_sales: { Espresso: 11, Cappuccino: 10 },
};

const dailyHistory = [
  {
    date: "2026-11-14",
    total_customers: 120,
    total_transactions: 125,
    total_items_sold: 174,
    total_revenue: 610.5,
    total_cost: 220.25,
    total_profit: 390.25,
    day_of_week: "Saturday",
    is_weekend: 1,
    temperature_c: 22.4,
    weather_condition: "Sunny",
    is_holiday: 0,
    is_promotion_day: 0,
    promotion_type: "None",
    coffee_sales: { Espresso: 82, Cappuccino: 92 },
  },
  {
    date: "2026-11-15",
    total_customers: 132,
    total_transactions: 139,
    total_items_sold: 190,
    total_revenue: 701.4,
    total_cost: 249.15,
    total_profit: 452.25,
    day_of_week: "Sunday",
    is_weekend: 1,
    temperature_c: 23.1,
    weather_condition: "Cloudy",
    is_holiday: 0,
    is_promotion_day: 1,
    promotion_type: "Weekend Special",
    coffee_sales: { Espresso: 88, Cappuccino: 102 },
  },
];

const recentTransactions = [
  {
    transaction_id: "TX-E2E-0001",
    customer_id: "CUSTOMER-1",
    date: "2026-11-16",
    year: 2026,
    month: 11,
    day: 16,
    day_of_week: "Monday",
    is_weekend: 0,
    hour: 10,
    minute: 15,
    coffee_type: "Espresso",
    quantity: 2,
    base_price: 4,
    unit_price: 4,
    discount_percentage: 0,
    final_unit_price: 4,
    order_revenue: 8,
    payment_method: "Card",
    customer_type: "regular",
    weather_condition: "Sunny",
    temperature_c: 21.5,
    is_holiday: 0,
    is_promotion_day: 0,
    promotion_type: "None",
    ingredient_cost: 1.2,
    order_cost: 2.4,
    profit: 5.6,
  },
];

const prediction = {
  as_of_date: "2026-11-15",
  customers_next_day: 138,
  profit_next_7_days: 2876,
  most_popular_coffee_next_7_days: "Cappuccino",
};

const pausedSimulation = {
  id: 1,
  status: "paused",
  current_datetime: "2026-11-16T10:15:00",
  tick_seconds: 2,
  virtual_minutes_per_tick: 5,
  opening_hour: 7,
  closing_hour: 19,
  last_error: null,
};

const turboSimulation = {
  ...pausedSimulation,
  tick_seconds: 0.5,
  virtual_minutes_per_tick: 15,
};

const runningSimulation = {
  ...turboSimulation,
  status: "running",
};

function jsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("React dashboard and API integration", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("loads API data, enables Turbo mode, and renders the business values", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url === "/api/metrics/live" && method === "GET") {
        return jsonResponse(liveMetrics);
      }
      if (url === "/api/daily-summaries?limit=30" && method === "GET") {
        return jsonResponse(dailyHistory);
      }
      if (url === "/api/transactions/recent?limit=20" && method === "GET") {
        return jsonResponse(recentTransactions);
      }
      if (url === "/api/predictions/latest" && method === "GET") {
        return jsonResponse(prediction);
      }
      if (url === "/api/simulation/status" && method === "GET") {
        return jsonResponse(pausedSimulation);
      }
      if (url === "/api/simulation/speed" && method === "PATCH") {
        expect(JSON.parse(String(init?.body))).toEqual({
          tick_seconds: 0.5,
          virtual_minutes_per_tick: 15,
        });
        return jsonResponse(turboSimulation);
      }
      if (url === "/api/simulation/start" && method === "POST") {
        return jsonResponse(runningSimulation);
      }

      return jsonResponse({ detail: `Unexpected request: ${method} ${url}` }, 500);
    });

    vi.stubGlobal("fetch", fetchMock);
    const view = render(<App />);

    // The completed loading cycle proves that all initial API promises were
    // resolved and that React replaced the loading screen with the dashboard.
    expect(await screen.findByRole("heading", { name: "Main dashboard" })).toBeVisible();

    // Live API values must be visible in their corresponding metric cards.
    expect(screen.getByText("Customers today").parentElement).toHaveTextContent("17");
    expect(screen.getByText("Revenue today").parentElement).toHaveTextContent("$142.75");
    expect(screen.getByText("Profit today").parentElement).toHaveTextContent("$91.25");
    expect(screen.getByText("Orders today").parentElement).toHaveTextContent("12");

    // Prediction and transaction payloads must also reach their UI sections.
    expect(screen.getByText("138")).toBeVisible();
    expect(screen.getByText("$2,876")).toBeVisible();
    expect(screen.getAllByText("Cappuccino").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Espresso").length).toBeGreaterThan(0);
    expect(screen.getByText("E2E-0001")).toBeVisible();

    // Startup must silently configure Turbo and start the paused simulation.
    expect(await screen.findByText("Stream running")).toBeVisible();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(7));

    const requestedRoutes = fetchMock.mock.calls.map(([input, init]) => ({
      method: init?.method ?? "GET",
      url: String(input),
    }));
    expect(requestedRoutes).toEqual(expect.arrayContaining([
      { method: "GET", url: "/api/metrics/live" },
      { method: "GET", url: "/api/daily-summaries?limit=30" },
      { method: "GET", url: "/api/transactions/recent?limit=20" },
      { method: "GET", url: "/api/predictions/latest" },
      { method: "GET", url: "/api/simulation/status" },
      { method: "PATCH", url: "/api/simulation/speed" },
      { method: "POST", url: "/api/simulation/start" },
    ]));

    // Explicit unmount clears the dashboard's four-second polling interval.
    view.unmount();
  });
});
