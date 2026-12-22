import { getForecastExplanation, getForecastNarrative } from "@/lib/api";
import ForecastExplanationPanel from "./forecast-explanation";
import ForecastNarrativePanel from "./forecast-narrative";
import ForecastEvolution from "./forecast-evolution";
import { Decision, formatDate } from "./decision";
import type { LiveForecast, NextMeeting } from "@/lib/api";

type Props = {
  meeting: NextMeeting;
  forecasts: LiveForecast[];
};

function ProbabilityBar({ label, value }: { label: string; value: number }) {
  const percentage = value * 100;

  return (
    <div>
      <div className="mb-1 flex justify-between text-sm">
        <span>{label}</span>

        <span className="font-medium">{percentage.toFixed(1)}%</span>
      </div>

      <div className="h-2 overflow-hidden rounded-full bg-zinc-100">
        <div
          className="h-full rounded-full bg-zinc-900"
          style={{
            width: `${percentage}%`,
          }}
        />
      </div>
    </div>
  );
}

export default async function ForecastPanel({ meeting, forecasts }: Props) {
  const slots = ([7, 1] as const).map(days => ({
    days,
    date: days === 7 ? meeting.t7_forecast_date : meeting.t1_forecast_date,
    forecast: forecasts.find(f => f.horizon_days === days),
  }));
  const next = slots.find(s => !s.forecast && meeting.days_until_decision >= s.days);

  if (!forecasts.length) {
    return (
      <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm md:col-span-2 lg:col-span-1">
        <h2 className="text-sm font-medium text-zinc-500">{next ? "Upcoming forecast" : "Meeting forecast"}</h2>
        {next ? (
          <>
            <p className="mt-3 text-3xl font-semibold tracking-tight text-zinc-950">{formatDate(next.date)}</p>
            <p className="mt-4 text-sm text-zinc-500">
              {next.days === 7 ? `Update scheduled for ${formatDate(meeting.t1_forecast_date)}` : "One day before the decision"}
            </p>
          </>
        ) : (
          <p className="mt-3 text-sm text-zinc-600">No forecast was recorded for this meeting.</p>
        )}
      </div>
    );
  }

  const cards = await Promise.all(slots.map(async ({ days, date, forecast }) => {
    if (!forecast) return null;
    const [explanation, narrative] = await Promise.all([
      getForecastExplanation(meeting.decision_date, days),
      getForecastNarrative(meeting.decision_date, days),
    ]);
    return (
      <article key={days} className="mt-6 border-t border-zinc-100 pt-5">
        <div className="flex items-center gap-3">
          <h3 className="font-semibold">{days === 7 ? "7 days" : "1 day"} before the decision</h3>
          <Decision value={forecast.prediction} />
        </div>
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <ProbabilityBar label="CUT" value={forecast.p_cut} />
          <ProbabilityBar label="HOLD" value={forecast.p_hold} />
          <ProbabilityBar label="HIKE" value={forecast.p_hike} />
        </div>
        {(explanation || narrative) && (
          <details className="mt-5 space-y-4">
            <summary className="cursor-pointer text-sm font-medium">Why this forecast?</summary>
            {narrative && <ForecastNarrativePanel title={formatDate(date)} scheduledDate={date} forecastRecorded narrative={narrative} />}
            {explanation && <ForecastExplanationPanel title={formatDate(date)} scheduledDate={date} explanation={explanation} />}
          </details>
        )}
      </article>
    );
  }));

  return (
    <section className="col-span-full rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold tracking-tight text-zinc-950">Meeting forecasts</h2>
      {next && <p className="mt-1 text-sm text-zinc-600">Next forecast scheduled for {formatDate(next.date)}</p>}
      {cards}
      {slots.every(s => s.forecast) && (
        <details className="mt-5">
          <summary className="cursor-pointer text-sm font-medium">How the forecast changed</summary>
          <ForecastEvolution decisionDate={meeting.decision_date} forecasts={forecasts} />
        </details>
      )}
    </section>
  );
}
