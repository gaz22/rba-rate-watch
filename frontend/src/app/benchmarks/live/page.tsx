import { Decision, formatDate } from "@/components/decision";
import { getForecastComparison, type PairedScores } from "@/lib/api";
import ComparisonHeader from "../comparison-header";

export const instant = false;
export const metadata = { title: "Live comparison | RBA Rate Watch" };

const card = "rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm";

function accuracy(value: number | null) {
  return value === null ? "—" : (value * 100).toFixed(1) + "%";
}

function ScoreRow({ label, scores }: { label: string; scores: PairedScores }) {
  return (
    <tr className="border-t border-zinc-100">
      <th scope="row" className="py-4 text-left font-medium">{label}</th>
      <td>{scores.resolved} / {scores.paired}</td>
      <td>{accuracy(scores.champion_accuracy)}</td>
      <td>{accuracy(scores.challenger_accuracy)}</td>
    </tr>
  );
}

export default async function LiveComparison() {
  const report = await getForecastComparison().catch(() => null);
  if (!report) {
    return (
      <>
        <ComparisonHeader live />
        <section className={card}>
          <h2 className="text-lg font-semibold">Live results unavailable</h2>
          <p className="mt-2 text-sm text-zinc-600">
            We couldn’t load the latest forecasts. Try refreshing the page or open the historical backtest.
          </p>
        </section>
      </>
    );
  }

  const { overall, by_horizon: horizons, forecasts } = report;
  return (
    <>
      <ComparisonHeader live />
      <section className={card}>
        <h2 className="text-xl font-semibold tracking-tight">Live accuracy</h2>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-zinc-600">
          Each pair covers the same meeting and forecast date. Only pairs with a known RBA
          decision count towards accuracy.
        </p>
        {overall.paired === 0 ? (
          <div className="mt-5 rounded-xl bg-zinc-50 p-5">
            <h3 className="font-medium">Waiting for the first paired forecast</h3>
            <p className="mt-1 text-sm leading-6 text-zinc-600">
              Both models are scheduled to predict seven days and one day before each meeting.
              Earlier forecasts made by logistic regression alone stay in History.
            </p>
          </div>
        ) : (
          <div className="mt-5 overflow-x-auto">
            <table className="w-full min-w-[470px] text-right text-sm tabular-nums">
              <caption className="sr-only">Accuracy on resolved pairs</caption>
              <thead className="text-zinc-500">
                <tr>
                  <th scope="col" className="pb-3 text-left">Forecast</th>
                  <th scope="col" className="pb-3">Resolved / total</th>
                  <th scope="col" className="pb-3">Logistic regression</th>
                  <th scope="col" className="pb-3">CatBoost</th>
                </tr>
              </thead>
              <tbody>
                <ScoreRow label="Overall" scores={overall} />
                <ScoreRow label="7 days before" scores={horizons["7"]} />
                <ScoreRow label="1 day before" scores={horizons["1"]} />
              </tbody>
            </table>
          </div>
        )}
      </section>
      {forecasts.length > 0 && (
        <section className={`mt-6 ${card}`}>
          <h2 className="text-xl font-semibold tracking-tight">Paired forecasts</h2>
          <ul className="mt-3 divide-y divide-zinc-100">
            {forecasts.map(pair => (
              <li key={`${pair.decision_date}-${pair.horizon_days}`}
                className="grid gap-4 py-5 text-sm sm:grid-cols-4 sm:items-center">
                <div>
                  <time className="font-medium" dateTime={pair.decision_date}>
                    {formatDate(pair.decision_date)}
                  </time>
                  <p className="mt-1 text-zinc-500">{pair.horizon_days === 1 ? "1 day" : "7 days"} before</p>
                </div>
                {[
                  ["Logistic regression", pair.champion],
                  ["CatBoost", pair.challenger],
                  ["RBA decision", pair.actual],
                ].map(([label, value]) => (
                  <div key={label} className="flex items-center justify-between gap-2 sm:flex-col sm:items-start">
                    <span className="text-zinc-500">{label}</span>
                    {value ? <Decision value={value} /> : <span className="font-medium">Pending</span>}
                  </div>
                ))}
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
