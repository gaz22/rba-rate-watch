import type { ForecastPerformance } from "@/lib/api";

type Props = {
  performance: ForecastPerformance;
};

function formatAccuracy(value: number | null): string {
  if (value === null) {
    return "—";
  }

  return `${(value * 100).toFixed(1)}%`;
}

export default function ForecastPerformancePanel({ performance }: Props) {
  const t7 = performance.by_horizon.find((item) => item.horizon_days === 7);

  const t1 = performance.by_horizon.find((item) => item.horizon_days === 1);

  const hasResolvedForecasts = performance.resolved_forecasts > 0;

  return (
    <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-zinc-500">Performance</p>

          <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
            Live track record
          </h2>

          <p className="mt-2 max-w-2xl text-sm leading-6 text-zinc-600">
            Performance is calculated only from genuine forecasts recorded
            before RBA decisions occur.
          </p>
        </div>

        <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700">
          Forward only
        </span>
      </div>

      {/* Forecast counts */}

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Recorded
          </p>

          <p className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
            {performance.total_forecasts}
          </p>

          <p className="mt-1 text-sm text-zinc-500">Live forecasts</p>
        </div>

        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Resolved
          </p>

          <p className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
            {performance.resolved_forecasts}
          </p>

          <p className="mt-1 text-sm text-zinc-500">Outcome known</p>
        </div>

        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Pending
          </p>

          <p className="mt-2 text-3xl font-semibold tracking-tight text-zinc-950">
            {performance.pending_forecasts}
          </p>

          <p className="mt-1 text-sm text-zinc-500">Awaiting decision</p>
        </div>
      </div>

      {/* Accuracy */}

      <div className="mt-6">
        <h3 className="text-sm font-semibold text-zinc-900">Accuracy</h3>

        <div className="mt-3 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-zinc-200 p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
              Overall
            </p>

            <p className="mt-2 text-2xl font-semibold text-zinc-950">
              {formatAccuracy(performance.overall_accuracy)}
            </p>

            <p className="mt-1 text-xs text-zinc-500">
              {performance.resolved_forecasts} resolved
            </p>
          </div>

          <div className="rounded-xl border border-zinc-200 p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
              7 days before
            </p>

            <p className="mt-2 text-2xl font-semibold text-zinc-950">
              {formatAccuracy(t7?.accuracy ?? null)}
            </p>

            <p className="mt-1 text-xs text-zinc-500">
              {t7?.resolved_forecasts ?? 0} resolved
            </p>
          </div>

          <div className="rounded-xl border border-zinc-200 p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
              1 day before
            </p>

            <p className="mt-2 text-2xl font-semibold text-zinc-950">
              {formatAccuracy(t1?.accuracy ?? null)}
            </p>

            <p className="mt-1 text-xs text-zinc-500">
              {t1?.resolved_forecasts ?? 0} resolved
            </p>
          </div>
        </div>
      </div>

      {!hasResolvedForecasts && (
        <div className="mt-6 rounded-xl border border-dashed border-zinc-300 bg-zinc-50 p-4">
          <p className="text-sm font-medium text-zinc-800">
            No live forecasts have been resolved yet.
          </p>

          <p className="mt-1 text-sm leading-6 text-zinc-500">
            The track record will populate automatically as live
            forecasts are recorded and subsequent RBA decisions become known.
          </p>
        </div>
      )}

      <p className="mt-5 text-xs leading-5 text-zinc-500">
        Backtests are intentionally excluded from this panel. It represents the
        model&apos;s real forward forecasting record only.
      </p>
    </section>
  );
}
