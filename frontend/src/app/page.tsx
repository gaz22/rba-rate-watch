import Link from "next/link";
import RateWatchHeader from "@/components/rate-watch-header";
import { Decision, formatDate } from "@/components/decision";
import ForecastPanel from "@/components/forecast-panel";
import {
  getDataStatus,
  getForecastHistory,
  getHistoricalDecisionRationale,
  getHistoricalDecisions,
  getNextMeeting,
} from "@/lib/api";

export const instant = false;

const card = "rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm";

export default async function Home() {
  const [meeting, status, history, { decisions }] = await Promise.all([
    getNextMeeting(),
    getDataStatus(),
    getForecastHistory(),
    getHistoricalDecisions(),
  ]);
  const latest = decisions[0];
  const summary = latest
    ? await getHistoricalDecisionRationale(latest.announcement_date)
    : null;
  const days = meeting.days_until_decision;
  const { rba } = status;
  const forecasts = history.forecasts.filter(
    f => f.decision_date === meeting.decision_date && [1, 7].includes(f.horizon_days),
  );

  return (
    <>
      <RateWatchHeader active="/" title="RBA decision forecasting" />
      <div className="space-y-8">
        {status.status === "stale" && (
          <p role="status" className="rounded-xl border border-zinc-200 bg-white p-4 text-sm text-zinc-700">
            Some economic data is out of date. New forecasts may be delayed.
          </p>
        )}
        <section className={`grid gap-6 md:grid-cols-2 ${forecasts.length ? "" : "lg:grid-cols-3"}`}>
          <div className={card}>
            <h2 className="text-sm font-medium text-zinc-500">Current cash rate</h2>
            <div className="mt-3 flex items-center gap-3">
              <p className="text-4xl font-semibold tracking-tight text-zinc-950">{rba.cash_rate_pct.toFixed(2)}%</p>
              <Decision value={rba.latest_decision} />
            </div>
            <p className="mt-4 text-sm text-zinc-500">Effective {formatDate(rba.latest_effective_date)}</p>
          </div>
          <div className={card}>
            <h2 className="text-sm font-medium text-zinc-500">Next RBA decision</h2>
            <p className="mt-3 text-3xl font-semibold tracking-tight text-zinc-950">{formatDate(meeting.decision_date)}</p>
            <p className="mt-4 text-sm text-zinc-500">
              {days === 0 ? "Today" : days === 1 ? "Tomorrow" : `${days} days remaining`}
            </p>
          </div>
          <ForecastPanel meeting={meeting} forecasts={forecasts} />
        </section>
        {latest && (
          <section className={card}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-xl font-semibold tracking-tight text-zinc-950">Recent RBA decisions</h2>
              <Link href="/history" className="text-sm font-medium hover:underline">View full history →</Link>
            </div>
            <ul className="mt-3 divide-y divide-zinc-100">
              {decisions.slice(0, 3).map(decision => (
                <li key={decision.announcement_date} className="py-3">
                  <div className="flex flex-wrap items-center gap-3 text-sm">
                    <time dateTime={decision.announcement_date} className="mr-auto text-zinc-600">
                      {formatDate(decision.announcement_date)}
                    </time>
                    <Decision value={decision.actual_decision} />
                    <span className="font-semibold tabular-nums">{decision.new_cash_rate_pct.toFixed(2)}%</span>
                  </div>
                  {summary?.announcement_date === decision.announcement_date && (
                    <details className="mt-2 text-sm leading-6 text-zinc-600">
                      <summary className="cursor-pointer font-medium">Why the RBA made this decision</summary>
                      <p className="mt-2 max-w-3xl whitespace-pre-line">{summary.rba_rationale}</p>
                      <a className="mt-2 inline-block underline underline-offset-4" href={summary.source_url}>
                        Official RBA statement
                      </a>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          </section>
        )}
        <details className="px-1 text-sm leading-6 text-zinc-600">
          <summary className="cursor-pointer font-medium">About the forecasts</summary>
          <p className="mt-2 max-w-2xl">
            The model uses market and labour data available seven days and one day before each decision.
            AI summarises recorded evidence. Forecasts are never backfilled. Probabilities are model
            estimates. This portfolio project does not provide financial advice.
          </p>
        </details>
      </div>
    </>
  );
}
