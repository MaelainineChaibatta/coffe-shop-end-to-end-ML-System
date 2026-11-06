export interface Transaction {
  transaction_id: string;
  customer_id: string;
  date: string;
  year: number;
  month: number;
  day: number;
  day_of_week: string;
  is_weekend: number;
  hour: number;
  minute: number;
  coffee_type: string;
  quantity: number;
  base_price: number;
  unit_price: number;
  discount_percentage: number;
  final_unit_price: number;
  order_revenue: number;
  payment_method: string;
  customer_type: string;
  weather_condition: string;
  temperature_c: number;
  is_holiday: number;
  is_promotion_day: number;
  promotion_type: string;
  ingredient_cost: number;
  order_cost: number;
  profit: number;
}

export interface DailySummary {
  date: string;
  total_customers: number;
  total_transactions: number;
  total_items_sold: number;
  total_revenue: number;
  total_cost: number;
  total_profit: number;
  day_of_week: string;
  is_weekend: number;
  temperature_c: number;
  weather_condition: string;
  is_holiday: number;
  is_promotion_day: number;
  promotion_type: string;
  coffee_sales: Record<string, number>;
}

export interface LiveMetrics {
  date: string | null;
  virtual_datetime: string | null;
  simulation_status: string;
  total_customers: number;
  total_transactions: number;
  total_items_sold: number;
  total_revenue: number;
  total_cost: number;
  total_profit: number;
  top_coffee: string | null;
  coffee_sales: Record<string, number>;
}

export interface PredictionSnapshot {
  as_of_date: string;
  customers_next_day: number;
  profit_next_7_days: number;
  most_popular_coffee_next_7_days: string;
}

export interface SimulationState {
  id: number;
  status: string;
  current_datetime: string;
  tick_seconds: number;
  virtual_minutes_per_tick: number;
  opening_hour: number;
  closing_hour: number;
  last_error: string | null;
}

export interface DashboardData {
  live: LiveMetrics;
  history: DailySummary[];
  transactions: Transaction[];
  prediction: PredictionSnapshot | null;
  simulation: SimulationState;
}

