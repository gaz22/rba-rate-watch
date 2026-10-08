import type { ForecastExplanation } from "@/lib/api";

type Props = {
  title: string;
  scheduledDate: string;
  explanation: ForecastExplanation | null;
};

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en-AU", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(`${value}T00:00:00`));
}

function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function formatValue(value: number, unit: string): string {
  if (unit === "percent" || unit === "percentage_points") {
    return `${value.toFixed(2)}%`;
  }

  return value.toFixed(3);
}

function directionLabel(
  direction: ForecastExplanation["signals"][number]["direction"],
): string {
  if (direction === "supports_prediction") {
    return "Supports prediction";
  }

  if (direction === "pushes_against_prediction") {
    return "Pushes against";
  }

  return "Neutral";
}

export default function ForecastExplanationPanel({
  title,
  scheduledDate,
  explanation,
}: Props) {
  if (!explanation) {
    return (
      <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-sm font-medium text-zinc-500">{title}</p>

            <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
              Why this forecast?
            </h2>
          </div>

          <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-600">
            Not recorded yet
          </span>
        </div>

        <p className="mt-4 text-sm leading-6 text-zinc-600">
          The explanation will become available when the genuine live forecast
          is recorded on{" "}
          <span className="font-medium text-zinc-900">
            {formatDate(scheduledDate)}
          </span>
          .
        </p>

        <p className="mt-3 text-xs leading-5 text-zinc-500">
          The dashboard does not backfill or retrospectively generate live
          forecast explanations.
        </p>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm font-medium text-zinc-500">{title}</p>

          <h2 className="mt-1 text-xl font-semibold tracking-tight text-zinc-950">
            Why this forecast?
          </h2>
        </div>

        <span className="rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-700">
          Recorded
        </span>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Prediction
          </p>

          <p className="mt-2 text-2xl font-semibold text-zinc-950">
            {explanation.prediction}
          </p>

          <p className="mt-1 text-sm text-zinc-600">
            {formatPercent(explanation.prediction_probability)} model
            probability
          </p>
        </div>

        <div className="rounded-xl bg-zinc-50 p-4">
          <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
            Runner-up
          </p>

          <p className="mt-2 text-2xl font-semibold text-zinc-950">
            {explanation.runner_up}
          </p>

          <p className="mt-1 text-sm text-zinc-600">
            {formatPercent(explanation.runner_up_probability)} model probability
          </p>
        </div>
      </div>

      <div className="mt-6">
        <h3 className="text-sm font-semibold text-zinc-900">
          Strongest model signals
        </h3>

        <p className="mt-1 text-xs leading-5 text-zinc-500">
          Contributions show how each feature moved the model toward or away
          from the predicted class relative to the runner-up.
        </p>

        <div className="mt-4 space-y-3">
          {explanation.signals.map((signal) => (
            <div
              key={signal.feature}
              className="rounded-xl border border-zinc-200 p-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-medium text-zinc-900">
                    {signal.label}
                  </p>

                  <p className="mt-1 text-xs text-zinc-500">
                    Value: {formatValue(signal.value, signal.unit)}
                  </p>
                </div>

                <div className="text-right">
                  <p className="text-sm font-medium text-zinc-800">
                    {directionLabel(signal.direction)}
                  </p>

                  <p className="mt-1 text-xs text-zinc-500">
                    Margin {signal.margin >= 0 ? "+" : ""}
                    {signal.margin.toFixed(3)}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-6 border-t border-zinc-200 pt-4">
        <p className="text-xs leading-5 text-zinc-500">
          Model:{" "}
          <span className="font-medium text-zinc-700">
            {explanation.model.artifact}
          </span>
          {" · "}
          SHA256{" "}
          <span className="font-mono">
            {explanation.model.sha256.slice(0, 12)}
          </span>
        </p>
      </div>
    </section>
  );
}
