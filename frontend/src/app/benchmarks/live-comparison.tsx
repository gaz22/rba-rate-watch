"use client";

import { useState } from "react";
import Horizon from "./horizon";
import { Decision, formatDate } from "@/components/decision";
import type { ForecastComparison } from "@/lib/api";

type Props = { report: ForecastComparison };

function accuracy(value: number | null) {
  return value === null ? "—" : (value * 100).toFixed(1) + "%";
}

export default function LiveComparison({ report }: Props) {
  const [days, setDays] = useState(report.by_horizon["1"].paired ? 1 : 7);
  const scores = report.by_horizon[days === 7 ? "7" : "1"];
  const message = "mt-3 text-sm text-zinc-600";
  const selector = <div className="mt-4"><Horizon days={days} onChange={setDays} /></div>;
  if (!scores.paired) {
    return <>{selector}<p className={message}>No paired forecasts for this horizon yet.</p></>;
  }

  const forecasts = report.forecasts.filter(pair => pair.horizon_days === days);
  return (
    <>
      {selector}
      <p className={message}>{scores.resolved} of {scores.paired} paired forecasts resolved</p>
      <div className="my-5 grid grid-cols-2 gap-4">
        <div>
          <h3 className="text-sm font-medium">Logistic regression · Production</h3>
          <p className="mt-1 text-2xl font-semibold">{accuracy(scores.champion_accuracy)}</p>
        </div>
        <div>
          <h3 className="text-sm font-medium">CatBoost · Challenger</h3>
          <p className="mt-1 text-2xl font-semibold">{accuracy(scores.challenger_accuracy)}</p>
        </div>
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer font-medium">Prediction history</summary>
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
        <p className="text-xs text-zinc-500">
          Across both horizons, {report.overall.resolved} of {report.overall.paired} pairs resolved.
          Logistic regression accuracy {accuracy(report.overall.champion_accuracy)} ·
          CatBoost accuracy {accuracy(report.overall.challenger_accuracy)}.
        </p>
      </details>
    </>
  );
}
