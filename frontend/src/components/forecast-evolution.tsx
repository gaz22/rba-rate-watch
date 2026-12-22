import type { LiveForecast } from "@/lib/api";

type Props = {
  decisionDate: string;
  forecasts: LiveForecast[];
};

type Outcome = {
  key: "CUT" | "HOLD" | "HIKE";
  label: string;
  t7: number;
  t1: number;
};

function formatProbability(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function formatChange(value: number): string {
  const percentagePoints = value * 100;

  const sign = percentagePoints > 0 ? "+" : "";

  return `${sign}${percentagePoints.toFixed(1)} pp`;
}

function changeDescription(outcome: Outcome): string {
  const difference = outcome.t1 - outcome.t7;

  if (Math.abs(difference) < 0.0005) {
    return `${outcome.label} was effectively unchanged.`;
  }

  const direction = difference > 0 ? "increased" : "decreased";

  return (
    `${outcome.label} ${direction} by ` +
    `${Math.abs(difference * 100).toFixed(1)} ` +
    `percentage points.`
  );
}

export default function ForecastEvolution({ decisionDate, forecasts }: Props) {
  const meetingForecasts = forecasts.filter(
    (forecast) => forecast.decision_date === decisionDate,
  );

  const t7 = meetingForecasts.find((forecast) => forecast.horizon_days === 7);

  const t1 = meetingForecasts.find((forecast) => forecast.horizon_days === 1);

  /* ========================================================
     NEITHER FORECAST EXISTS
     ======================================================== */

  if (!t7 && !t1) {
    return (
      <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <div>
          <p className="text-sm font-medium text-zinc-500">
            Forecast evolution
          </p>

          <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
            T-7 → T-1
          </h2>
        </div>

        <div className="mt-6 rounded-xl border border-dashed border-zinc-300 bg-zinc-50 p-5">
          <p className="text-sm font-medium text-zinc-800">
            No comparison available yet.
          </p>

          <p className="mt-2 text-sm leading-6 text-zinc-500">
            Forecast evolution becomes available after both the genuine T-7 and
            T-1 forecasts for this RBA meeting have been recorded.
          </p>
        </div>
      </section>
    );
  }

  /* ========================================================
     T-7 EXISTS, WAITING FOR T-1
     ======================================================== */

  if (t7 && !t1) {
    return (
      <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-zinc-500">
              Forecast evolution
            </p>

            <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
              T-7 → T-1
            </h2>
          </div>

          <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700">
            Waiting for T-1
          </span>
        </div>

        <div className="mt-6 rounded-xl bg-zinc-50 p-5">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            T-7 prediction
          </p>

          <p className="mt-2 text-2xl font-semibold text-zinc-950">
            {t7.prediction}
          </p>

          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            <div>
              <p className="text-xs text-zinc-500">CUT</p>

              <p className="mt-1 font-medium text-zinc-900">
                {formatProbability(t7.p_cut)}
              </p>
            </div>

            <div>
              <p className="text-xs text-zinc-500">HOLD</p>

              <p className="mt-1 font-medium text-zinc-900">
                {formatProbability(t7.p_hold)}
              </p>
            </div>

            <div>
              <p className="text-xs text-zinc-500">HIKE</p>

              <p className="mt-1 font-medium text-zinc-900">
                {formatProbability(t7.p_hike)}
              </p>
            </div>
          </div>
        </div>

        <p className="mt-4 text-sm leading-6 text-zinc-500">
          The comparison will populate automatically once the genuine T-1
          forecast is recorded.
        </p>
      </section>
    );
  }

  /* ========================================================
     SAFETY FALLBACK
     ======================================================== */

  if (!t7 || !t1) {
    return (
      <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <p className="text-sm text-zinc-600">
          A complete T-7 to T-1 comparison is not yet available.
        </p>
      </section>
    );
  }

  /* ========================================================
     BOTH FORECASTS EXIST
     ======================================================== */

  const outcomes: Outcome[] = [
    {
      key: "CUT",
      label: "CUT",
      t7: t7.p_cut,
      t1: t1.p_cut,
    },
    {
      key: "HOLD",
      label: "HOLD",
      t7: t7.p_hold,
      t1: t1.p_hold,
    },
    {
      key: "HIKE",
      label: "HIKE",
      t7: t7.p_hike,
      t1: t1.p_hike,
    },
  ];

  const largestMove = [...outcomes].sort(
    (a, b) => Math.abs(b.t1 - b.t7) - Math.abs(a.t1 - a.t7),
  )[0];

  const predictionChanged = t7.prediction !== t1.prediction;

  return (
    <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-zinc-500">
            Forecast evolution
          </p>

          <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
            7 days before → 1 day before
          </h2>

          <p className="mt-2 max-w-2xl text-sm leading-6 text-zinc-600">
            How the model&apos;s probabilities changed as the RBA decision
            approached.
          </p>
        </div>

        <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700">
          Complete
        </span>
      </div>

      {/* Prediction summary */}

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            7 days before
          </p>

          <p className="mt-2 text-2xl font-semibold text-zinc-950">
            {t7.prediction}
          </p>
        </div>

        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            1 day before
          </p>

          <p className="mt-2 text-2xl font-semibold text-zinc-950">
            {t1.prediction}
          </p>
        </div>
      </div>

      {/* Probability table */}

      <div className="mt-6 overflow-hidden rounded-xl border border-zinc-200">
        <div className="grid grid-cols-4 bg-zinc-50 px-4 py-3 text-xs font-medium uppercase tracking-wide text-zinc-500">
          <div>Outcome</div>

          <div className="text-right">7 days before</div>

          <div className="text-right">1 day before</div>

          <div className="text-right">Change</div>
        </div>

        {outcomes.map((outcome) => {
          const change = outcome.t1 - outcome.t7;

          return (
            <div
              key={outcome.key}
              className="grid grid-cols-4 border-t border-zinc-200 px-4 py-4 text-sm"
            >
              <div className="font-medium text-zinc-900">{outcome.label}</div>

              <div className="text-right text-zinc-700">
                {formatProbability(outcome.t7)}
              </div>

              <div className="text-right text-zinc-700">
                {formatProbability(outcome.t1)}
              </div>

              <div className="text-right font-medium text-zinc-900">
                {formatChange(change)}
              </div>
            </div>
          );
        })}
      </div>

      {/* Deterministic narrative */}

      <div className="mt-6 rounded-xl bg-zinc-50 p-5">
        <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
          What changed?
        </p>

        <p className="mt-2 text-sm leading-6 text-zinc-700">
          {predictionChanged
            ? `The leading prediction changed from ` +
              `${t7.prediction} a week before to ` +
              `${t1.prediction} a day before. `
            : `${t1.prediction} remained the ` +
              `leading prediction from a week before ` +
              `to a day before. `}

          {changeDescription(largestMove)}
        </p>
      </div>

      <p className="mt-5 text-xs leading-5 text-zinc-500">
        Changes are shown in percentage points between the two immutable live
        forecast snapshots. They are model outputs, not calibrated market
        probabilities.
      </p>
    </section>
  );
}
