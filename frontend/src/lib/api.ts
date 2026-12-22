const API_URL = process.env.RBA_API_URL ?? "";

/* ============================================================
   TYPES
   ============================================================ */

export type NextMeeting = {
  decision_date: string;
  days_until_decision: number;
  t7_forecast_date: string;
  t1_forecast_date: string;
  t7_status: string;
  t1_status: string;
};

export type DataStatus = {
  status: string;
  checked_at: string;
  model_version: string;

  rba: {
    latest_effective_date: string;
    cash_rate_pct: number;
    latest_decision: string;
    age_days: number;
  };

  market: {
    latest_market_date: string;
    bank_bill_90d_pct: number;
    age_days: number;
    stale: boolean;
    max_age_days: number;
  };

  labour: {
    latest_release_date: string;
    reference_period_end: string;
    unemployment_rate_sa: number;
    age_days: number;
    stale: boolean;
    max_age_days: number;
  };

  models: {
    horizon_days: number;
    artifact: string;
    available: boolean;
  }[];
};

export type LiveForecast = {
  decision_date: string;
  forecast_date: string;
  horizon_days: number;
  recorded_at: string;

  prediction: "CUT" | "HOLD" | "HIKE";

  p_cut: number;
  p_hold: number;
  p_hike: number;

  cash_rate: number;

  market_date: string;
  bank_bill_90d_pct: number;

  labour_release_date: string;
  labour_reference_period: string;

  actual: string;
};

export type ForecastHistory = {
  count: number;
  forecasts: LiveForecast[];
};

export type HorizonPerformance = {
  horizon_days: number;
  resolved_forecasts: number;
  accuracy: number | null;
};

export type ForecastPerformance = {
  total_forecasts: number;
  resolved_forecasts: number;
  pending_forecasts: number;
  overall_accuracy: number | null;
  by_horizon: HorizonPerformance[];
};

export type ForecastSignalDirection =
  | "supports_prediction"
  | "pushes_against_prediction"
  | "neutral";

export type ForecastSignal = {
  feature: string;
  label: string;
  unit: string;
  value: number;
  margin: number;
  direction: ForecastSignalDirection;
};

export type ForecastExplanation = {
  decision_date: string;
  forecast_date: string;
  horizon_days: number;
  recorded_at: string;

  prediction: "CUT" | "HOLD" | "HIKE";
  runner_up: "CUT" | "HOLD" | "HIKE";

  prediction_probability: number;
  runner_up_probability: number;

  logit_margin: number;

  signals: ForecastSignal[];

  model: {
    artifact: string;
    sha256: string;
  };
};

export type ForecastNarrative = {
  decision_date: string;
  forecast_date: string;
  horizon_days: number;

  prediction: "CUT" | "HOLD" | "HIKE";
  runner_up: "CUT" | "HOLD" | "HIKE";

  narrative: string;

  llm_model: string;
  llm_generated_at: string;
  llm_prompt_version: string;

  forecast_model_sha256: string;
};

export type HistoricalDecisionSummary = {
  announcement_date: string;
  effective_date: string;

  actual_decision: "CUT" | "HOLD" | "HIKE";
  new_cash_rate_pct: number;

  release_number: string;
};

export type HistoricalDecisions = {
  count: number;
  decisions: HistoricalDecisionSummary[];
};

export type HistoricalDecisionRationale = {
  announcement_date: string;
  effective_date: string;

  actual_decision: "CUT" | "HOLD" | "HIKE";

  change_pct_points: number;

  previous_cash_rate_pct: number;
  new_cash_rate_pct: number;

  release_number: string;

  source_url: string;
  source_sha256: string;

  rba_rationale: string;

  llm_model: string;
  llm_prompt_version: string;
  llm_generated_at: string;
};

/* ============================================================
   GENERIC FETCH
   ============================================================ */

async function apiFetch<T>(path: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(
      `API request failed: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as T;
}

/* ============================================================
   API FUNCTIONS
   ============================================================ */

export function getNextMeeting(): Promise<NextMeeting> {
  return apiFetch<NextMeeting>("/next-meeting");
}

export function getDataStatus(): Promise<DataStatus> {
  return apiFetch<DataStatus>("/data-status");
}

export function getForecastHistory(): Promise<ForecastHistory> {
  return apiFetch<ForecastHistory>("/forecast-history");
}

export function getForecastPerformance(): Promise<ForecastPerformance> {
  return apiFetch<ForecastPerformance>("/forecast-performance");
}

export function getHistoricalDecisions(): Promise<HistoricalDecisions> {
  return apiFetch<HistoricalDecisions>("/historical-decisions");
}

/**
 * Return one previously generated historical RBA
 * rationale.
 *
 * This function never generates a rationale.
 * The backend endpoint is read-only.
 */
export async function getHistoricalDecisionRationale(
  announcementDate: string,
): Promise<HistoricalDecisionRationale | null> {
  const params = new URLSearchParams({
    announcement_date: announcementDate,
  });

  const response = await fetch(
    `${API_URL}/historical-decision-rationale?${params.toString()}`,
    {
      cache: "no-store",
    },
  );

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    throw new Error(
      `Historical rationale request failed: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as HistoricalDecisionRationale;
}

/**
 * Returns the stored explanation for a genuine live
 * T-7 or T-1 forecast.
 *
 * A 404 is expected before the forecast has actually
 * been recorded, so it returns null instead of throwing.
 */
export async function getForecastExplanation(
  decisionDate: string,
  horizon: 1 | 7,
): Promise<ForecastExplanation | null> {
  const params = new URLSearchParams({
    decision_date: decisionDate,
    horizon: String(horizon),
  });

  const response = await fetch(
    `${API_URL}/forecast-explanation?${params.toString()}`,
    {
      cache: "no-store",
    },
  );

  if (response.status === 404) {
    return null;
  }

  if (!response.ok) {
    throw new Error(
      `Forecast explanation request failed: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as ForecastExplanation;
}

/**
 * Returns the immutable LLM narrative stored with a
 * genuine live T-7 or T-1 forecast.
 *
 * 404:
 *   The genuine live forecast has not been recorded yet.
 *
 * 503:
 *   The forecast exists but its optional narrative is
 *   currently unavailable, for example while awaiting
 *   an automatic retry.
 *
 * Neither condition should take down the dashboard.
 */
export async function getForecastNarrative(
  decisionDate: string,
  horizon: 1 | 7,
): Promise<ForecastNarrative | null> {
  const params = new URLSearchParams({
    decision_date: decisionDate,
    horizon: String(horizon),
  });

  const response = await fetch(
    `${API_URL}/forecast-narrative?${params.toString()}`,
    {
      cache: "no-store",
    },
  );

  if (response.status === 404 || response.status === 503) {
    return null;
  }

  if (!response.ok) {
    throw new Error(
      `Forecast narrative request failed: ${response.status} ${response.statusText}`,
    );
  }

  return (await response.json()) as ForecastNarrative;
}

export type PairedScores = {
  paired: number;
  resolved: number;
  champion_accuracy: number | null;
  challenger_accuracy: number | null;
};

export type ForecastComparison = {
  overall: PairedScores;
  by_horizon: Record<"1" | "7", PairedScores>;
  forecasts: {
    decision_date: string;
    horizon_days: 1 | 7;
    champion: LiveForecast["prediction"];
    challenger: LiveForecast["prediction"];
    actual: LiveForecast["prediction"] | null;
  }[];
};

export function getForecastComparison(): Promise<ForecastComparison> {
  return apiFetch<ForecastComparison>("/forecast-comparison");
}
