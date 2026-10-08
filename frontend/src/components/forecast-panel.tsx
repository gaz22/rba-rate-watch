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

function ForecastCard({
  horizon,
  forecast,
  status,
  forecastDate,
}: {
  horizon: number;
  forecast?: LiveForecast;
  status: string;
  forecastDate: string;
}) {
  if (!forecast) {
    return (
      <div className="rounded-2xl border border-zinc-200 bg-white p-6">
        <div className="flex items-start justify-between">
          <div>
            <p className="text-sm text-zinc-500">T-{horizon} forecast</p>

            <p className="mt-2 text-xl font-semibold capitalize">{status}</p>

            <p className="mt-1 text-sm text-zinc-500">
              Scheduled for {forecastDate}
            </p>
          </div>

          <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium uppercase">
            T-{horizon}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-sm text-zinc-500">T-{horizon} forecast</p>

          <p className="mt-2 text-3xl font-semibold">{forecast.prediction}</p>
        </div>

        <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium">
          Recorded
        </span>
      </div>

      <div className="mt-6 space-y-4">
        <ProbabilityBar label="CUT" value={forecast.p_cut} />

        <ProbabilityBar label="HOLD" value={forecast.p_hold} />

        <ProbabilityBar label="HIKE" value={forecast.p_hike} />
      </div>

      {forecast.actual !== "PENDING" && (
        <div className="mt-6 border-t border-zinc-100 pt-4 text-sm">
          Actual decision: <strong>{forecast.actual}</strong>
          <span className="ml-3">
            {forecast.actual === forecast.prediction
              ? "✓ Correct"
              : "✕ Incorrect"}
          </span>
        </div>
      )}
    </div>
  );
}

export default function ForecastPanel({ meeting, forecasts }: Props) {
  const meetingForecasts = forecasts.filter(
    (forecast) => forecast.decision_date === meeting.decision_date,
  );

  const t7 = meetingForecasts.find((forecast) => forecast.horizon_days === 7);

  const t1 = meetingForecasts.find((forecast) => forecast.horizon_days === 1);

  return (
    <section className="mt-8">
      <div className="mb-4">
        <p className="text-sm font-medium text-zinc-500">Model forecast</p>

        <h2 className="mt-1 text-2xl font-semibold">Next RBA decision</h2>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <ForecastCard
          horizon={7}
          forecast={t7}
          status={meeting.t7_status}
          forecastDate={meeting.t7_forecast_date}
        />

        <ForecastCard
          horizon={1}
          forecast={t1}
          status={meeting.t1_status}
          forecastDate={meeting.t1_forecast_date}
        />
      </div>
    </section>
  );
}
