import type {
  DailySummary,
  LiveMetrics,
  PredictionSnapshot,
  SimulationState,
  Transaction,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
    ...options,
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      message = payload.detail || message;
    } catch {
      // Preserve the fallback message for non-JSON errors.
    }
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as T;
}

export const dashboardApi = {
  getLiveMetrics: () => request<LiveMetrics>("/metrics/live"),
  getHistory: (limit = 30) =>
    request<DailySummary[]>(`/daily-summaries?limit=${limit}`),
  getRecentTransactions: (limit = 20) =>
    request<Transaction[]>(`/transactions/recent?limit=${limit}`),
  getSimulationStatus: () =>
    request<SimulationState>("/simulation/status"),
  async getLatestPrediction(): Promise<PredictionSnapshot | null> {
    try {
      return await request<PredictionSnapshot>("/predictions/latest");
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        return null;
      }
      throw error;
    }
  },
  startSimulation: () =>
    request<SimulationState>("/simulation/start", { method: "POST" }),
  pauseSimulation: () =>
    request<SimulationState>("/simulation/pause", { method: "POST" }),
  setSimulationSpeed: (
    tickSeconds: number,
    virtualMinutesPerTick: number,
  ) =>
    request<SimulationState>("/simulation/speed", {
      method: "PATCH",
      body: JSON.stringify({
        tick_seconds: tickSeconds,
        virtual_minutes_per_tick: virtualMinutesPerTick,
      }),
    }),
};

