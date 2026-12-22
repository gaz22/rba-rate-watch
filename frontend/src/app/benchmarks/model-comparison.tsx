"use client";

import { useState } from "react";
import { formatDate } from "@/components/decision";
import Horizon from "./horizon";
import report from "./report.json";

const metrics = [
  ["accuracy", "Accuracy"],
  ["balanced", "Balanced accuracy"],
  ["macroF1", "Macro F1"],
  ["loss", "Log loss"],
] as const;

type Model = (typeof report.results)[number]["models"][number];

function MetricsTable({ models, detailed = false }: { models: Model[]; detailed?: boolean }) {
  const columns = detailed ? metrics.slice(2) : metrics.slice(0, 2);
  const caption = detailed ? "Additional metrics" : "Historical accuracy";
  return (
      <div className="mt-5 overflow-x-auto">
        <table className="w-full text-right text-sm tabular-nums">
          <caption className="sr-only">{caption}</caption>
          <thead className="text-zinc-500">
            <tr>
              <th className="bg-white py-3 pr-2 text-left font-medium">Model</th>
              {columns.map(([key, label]) => (
                <th key={key} scope="col" className="pl-2 font-medium">{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {models.map(model => (
              <tr key={model.name} className="border-t border-zinc-100">
                <th scope="row" className="bg-white py-3 pr-2 text-left font-medium">
                  {model.name}
                </th>
                {columns.map(([key]) => {
                  const best = key === "loss" ? Math.min : Math.max;
                  const leading = model[key] === best(...models.map(m => m[key]));
                  return (
                    <td key={key} className={`pl-2 ${leading ? "font-bold text-zinc-950" : "text-zinc-600"}`}>
                      {leading && <span className="sr-only">Best score </span>}
                      {key === "accuracy" || key === "balanced"
                        ? (100 * model[key]).toFixed(1) + "%"
                        : model[key].toFixed(3)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
  );
}

const card = "rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm sm:p-6";

export default function ModelComparison() {
  const [days, setDays] = useState(1);
  const { models, count, end } = report.results.find(r => r.days === days)!;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Horizon days={days} onChange={setDays} />
        <p className="text-sm text-zinc-500">{count} decisions through {formatDate(end)}</p>
      </div>
      <section className={card}>
        <h2 className="text-xl font-semibold tracking-tight">Historical accuracy</h2>
        <MetricsTable models={models} />
        <p className="mt-2 text-xs leading-5 text-zinc-500">
          Balanced accuracy weights CUT, HOLD and HIKE equally. Best scores in bold.
        </p>
        <details className="mt-5 border-t border-zinc-100 pt-4 text-sm">
          <summary className="cursor-pointer font-medium">Detailed metrics and confusion matrices</summary>
          <MetricsTable models={models} detailed />
          <p className="text-xs text-zinc-500">Lower log loss is better.</p>
          <p className="my-4 text-zinc-600">Rows show actual decisions. Columns show predictions.</p>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {models.map(model => (
              <table key={model.name} className="text-center text-xs leading-7 tabular-nums">
                <caption className="font-medium">{model.name}</caption>
                <thead><tr><th />{report.labels.map(label => <th key={label}>{label}</th>)}</tr></thead>
                <tbody>{model.matrix.map((row, i) => (
                  <tr key={i}>
                    <th scope="row">{report.labels[i]}</th>
                    {row.map((n, j) => <td key={j} className={i === j ? "bg-zinc-100 font-semibold" : ""}>{n}</td>)}
                  </tr>
                ))}</tbody>
              </table>
            ))}
          </div>
        </details>
      </section>
      <details className="text-sm leading-6 text-zinc-600">
        <summary className="cursor-pointer font-medium text-zinc-900">How the models work</summary>
        <p className="mt-3 max-w-2xl">
          Logistic regression powers live forecasts. CatBoost uses the same inputs in parallel.
          Live accuracy counts only resolved predictions made by both models for the same meeting and horizon.
        </p>
          <p className="mt-3 max-w-2xl text-zinc-600">
            Always HOLD predicts no change every time. The other models use bank bill rates and
            unemployment signals. Logistic regression weights each signal. Random forest averages
            many decision trees. XGBoost and CatBoost add trees sequentially to correct earlier errors.
          </p>

          <p className="mt-3 max-w-2xl text-zinc-600">
            For each test year we trained only on earlier years, using data available by each forecast date.
            Accuracy counts every meeting equally. Balanced accuracy gives CUT, HOLD and HIKE equal weight.
            Macro F1 averages each class’s F1 score, combining precision and recall.
            Log loss penalises confident mistakes. Logistic regression and random forest used balanced
            class weights. The boosting models used equal weights per meeting.
          </p>
      </details>
    </div>
  );
}
