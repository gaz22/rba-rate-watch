import ForecastExplanationPanel from "@/components/forecast-explanation";
import ForecastPanel from "@/components/forecast-panel";
import ForecastPerformancePanel from "@/components/forecast-performance";
import ForecastEvolution from "@/components/forecast-evolution";
import ForecastNarrativePanel from "@/components/forecast-narrative";
import HistoricalDecisionAnalysis from "@/components/historical-decision-analysis";

import {
  getDataStatus,
  getForecastExplanation,
  getForecastHistory,
  getForecastNarrative,
  getForecastPerformance,
  getHistoricalDecisionRationale,
  getHistoricalDecisions,
  getNextMeeting,
} from "@/lib/api";

export const instant = false;

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en-AU", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

export default async function Home() {
  const [
    meeting,
    dataStatus,
    forecastHistory,
    forecastPerformance,
    historicalDecisions,
  ] = await Promise.all([
    getNextMeeting(),
    getDataStatus(),
    getForecastHistory(),
    getForecastPerformance(),
    getHistoricalDecisions(),
  ]);

  const [t7Explanation, t1Explanation, t7Narrative, t1Narrative] =
    await Promise.all([
      getForecastExplanation(meeting.decision_date, 7),
      getForecastExplanation(meeting.decision_date, 1),
      getForecastNarrative(meeting.decision_date, 7),
      getForecastNarrative(meeting.decision_date, 1),
    ]);

  const latestHistoricalDecision = historicalDecisions.decisions[0] ?? null;

  const initialHistoricalRationale = latestHistoricalDecision
    ? await getHistoricalDecisionRationale(
        latestHistoricalDecision.announcement_date,
      )
    : null;

  return (
    <main className="min-h-screen bg-zinc-50">
      <div className="mx-auto max-w-6xl px-6 py-10 lg:px-8">
        {/* ==================================================
            HEADER
            ================================================== */}

        <header className="mb-10">
          <p className="text-sm font-medium uppercase tracking-[0.18em] text-zinc-500">
            RBA Rate Watch
          </p>

          <h1 className="mt-3 text-4xl font-semibold tracking-tight text-zinc-950 sm:text-5xl">
            RBA decision forecasting
          </h1>

          <p className="mt-4 max-w-3xl text-base leading-7 text-zinc-600">
            Point-in-time forecasts of the direction of upcoming Reserve Bank of
            Australia cash-rate decisions using market and labour signals.
          </p>
        </header>

        {/* ==================================================
            TOP SUMMARY
            ================================================== */}

        <section className="grid gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
            <p className="text-sm font-medium text-zinc-500">
              Current cash rate
            </p>

            <div className="mt-3 flex items-end gap-3">
              <p className="text-4xl font-semibold tracking-tight text-zinc-950">
                {dataStatus.rba.cash_rate_pct.toFixed(2)}%
              </p>

              <span className="mb-1 rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700">
                {dataStatus.rba.latest_decision}
              </span>
            </div>

            <p className="mt-4 text-sm text-zinc-500">
              Effective{" "}
              <span className="font-medium text-zinc-700">
                {formatDate(dataStatus.rba.latest_effective_date)}
              </span>
            </p>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
            <p className="text-sm font-medium text-zinc-500">
              Next RBA decision
            </p>

            <p className="mt-3 text-3xl font-semibold tracking-tight text-zinc-950">
              {formatDate(meeting.decision_date)}
            </p>

            <p className="mt-4 text-sm text-zinc-500">
              {meeting.days_until_decision} days until decision
            </p>
          </div>
        </section>

        {/* ==================================================
            MODEL FORECAST
            ================================================== */}

        <section className="mt-8">
          <ForecastPanel
            meeting={meeting}
            forecasts={forecastHistory.forecasts}
          />
        </section>

        {/* ==================================================
            DETERMINISTIC EXPLANATION
            ================================================== */}

        <section className="mt-8">
          <div className="mb-4">
            <h2 className="text-2xl font-semibold tracking-tight text-zinc-950">
              Model explanation
            </h2>

            <p className="mt-2 max-w-3xl text-sm leading-6 text-zinc-600">
              Once a genuine live forecast is recorded, the dashboard preserves
              the exact model inputs and shows which signals supported or pushed
              against the prediction.
            </p>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <ForecastExplanationPanel
              title="T-7 forecast"
              scheduledDate={meeting.t7_forecast_date}
              explanation={t7Explanation}
            />

            <ForecastExplanationPanel
              title="T-1 forecast"
              scheduledDate={meeting.t1_forecast_date}
              explanation={t1Explanation}
            />
          </div>
        </section>

        {/* ==================================================
            AI COMMENTARY
            ================================================== */}

        <section className="mt-8">
          <div className="mb-4">
            <h3 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
              Plain-English summary
            </h3>

            <p className="mt-2 max-w-3xl text-sm leading-6 text-zinc-600">
              A plain-English summary generated once from the stored
              deterministic explanation. The language model does not make the
              forecast and does not use outside economic information.
            </p>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <ForecastNarrativePanel
              title="T-7 forecast"
              scheduledDate={meeting.t7_forecast_date}
              forecastRecorded={t7Explanation !== null}
              narrative={t7Narrative}
            />

            <ForecastNarrativePanel
              title="T-1 forecast"
              scheduledDate={meeting.t1_forecast_date}
              forecastRecorded={t1Explanation !== null}
              narrative={t1Narrative}
            />
          </div>
        </section>

        {/* ==================================================
            FORECAST EVOLUTION
            ================================================== */}

        <section className="mt-8">
          <ForecastEvolution
            decisionDate={meeting.decision_date}
            forecasts={forecastHistory.forecasts}
          />
        </section>

        {/* ==================================================
            HISTORICAL DECISION ANALYSIS
            ================================================== */}

        <section className="mt-8">
          <HistoricalDecisionAnalysis
            decisions={historicalDecisions.decisions}
            initialRationale={initialHistoricalRationale}
          />
        </section>

        {/* ==================================================
            LIVE PERFORMANCE
            ================================================== */}

        <section className="mt-8">
          <ForecastPerformancePanel performance={forecastPerformance} />
        </section>

        {/* ==================================================
            SYSTEM STATUS
            ================================================== */}

        <section className="mt-8 rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-sm font-medium text-zinc-500">System status</p>

              <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
                Data freshness
              </h2>
            </div>

            <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700">
              {dataStatus.status.toUpperCase()}
            </span>
          </div>

          <div className="mt-6 grid gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-zinc-200 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                Market
              </p>

              <p className="mt-2 text-lg font-semibold text-zinc-950">
                {dataStatus.market.bank_bill_90d_pct.toFixed(2)}%
              </p>

              <p className="mt-1 text-sm text-zinc-500">90-day bank bill</p>

              <p className="mt-3 text-xs text-zinc-500">
                Updated {formatDate(dataStatus.market.latest_market_date)}
              </p>

              <p className="mt-1 text-xs text-zinc-500">
                Age: {dataStatus.market.age_days} days
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                Labour
              </p>

              <p className="mt-2 text-lg font-semibold text-zinc-950">
                {dataStatus.labour.unemployment_rate_sa.toFixed(1)}%
              </p>

              <p className="mt-1 text-sm text-zinc-500">Unemployment rate</p>

              <p className="mt-3 text-xs text-zinc-500">
                Released {formatDate(dataStatus.labour.latest_release_date)}
              </p>

              <p className="mt-1 text-xs text-zinc-500">
                Age: {dataStatus.labour.age_days} days
              </p>
            </div>

            <div className="rounded-xl border border-zinc-200 p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                Models
              </p>

              <p className="mt-2 text-lg font-semibold text-zinc-950">
                {dataStatus.model_version}
              </p>

              <p className="mt-1 text-sm text-zinc-500">
                {dataStatus.models.filter((model) => model.available).length}/
                {dataStatus.models.length} available
              </p>

              <div className="mt-3 space-y-1">
                {dataStatus.models.map((model) => (
                  <p key={model.horizon_days} className="text-xs text-zinc-500">
                    T-
                    {model.horizon_days}:{" "}
                    {model.available ? "ready" : "unavailable"}
                  </p>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* ==================================================
            METHODOLOGY
            ================================================== */}

        <section className="mt-8 rounded-2xl border border-zinc-200 bg-zinc-100 p-6">
          <h2 className="text-sm font-semibold text-zinc-900">
            About the forecasts
          </h2>

          <p className="mt-2 text-sm leading-6 text-zinc-600">
            Live forecasts are recorded only on their scheduled T-7 and T-1
            dates using information available at that point in time. Historical
            outcomes are resolved after the RBA decision. Forecast probabilities
            are model outputs and should not be interpreted as calibrated market
            probabilities.
          </p>

          <p className="mt-3 text-sm leading-6 text-zinc-600">
            AI commentary is a presentation layer only. It is generated from the
            stored deterministic explanation and cannot alter the prediction,
            probabilities, or model evidence.
          </p>

          <p className="mt-3 text-sm leading-6 text-zinc-600">
            Historical decision summaries are generated separately from official
            RBA decision statements. They describe the RBA&apos;s stated
            reasoning and are not treated as evidence about what this
            project&apos;s forecasting model knew before the decision.
          </p>
        </section>

        {/* ==================================================
            FOOTER
            ================================================== */}

        <footer className="mt-10 border-t border-zinc-200 pt-6">
          <p className="text-xs leading-5 text-zinc-500">
            RBA Rate Watch is an analytical portfolio project and is not
            financial advice.
          </p>
        </footer>
      </div>
    </main>
  );
}
