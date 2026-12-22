"use client";

import { useState } from "react";
import { formatDate } from "@/components/decision";
import report from "./report.json";

const metrics = [
  ["accuracy", "Accuracy"],
  ["balanced", "Balanced accuracy"],
  ["macroF1", "Macro F1"],
  ["loss", "Log loss"],
] as const;

export default function ModelComparison() {
  const [index, setIndex] = useState(0);
  const { models, count, end, days } = report.results[index];
  return (
    <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div role="group" aria-label="Time before decision" className="flex rounded-xl bg-zinc-100 p-1">
          {report.results.map((result, i) => (
            <button
              key={result.days}
              aria-pressed={index === i}
              onClick={() => setIndex(i)}
              className="cursor-pointer rounded-lg px-3 py-2 text-sm font-medium text-zinc-600 aria-pressed:bg-white aria-pressed:text-zinc-950 aria-pressed:shadow-sm"
            >
              {result.days} {result.days === 1 ? "day" : "days"} before
            </button>
          ))}
        </div>
        <p className="text-sm text-zinc-500">{count} decisions through {formatDate(end)}</p>
      </div>
      <div className="mt-5 overflow-x-auto">
        <table className="w-full text-right text-sm tabular-nums">
          <caption className="sr-only">Model performance {days} days before each decision</caption>
          <thead className="text-zinc-500">
            <tr>
              <th className="sticky left-0 bg-white py-3 pr-3 text-left font-medium">Model</th>
              {metrics.map(([key, label]) => (
                <th key={key} scope="col" className="min-w-20 px-2 font-medium">{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {models.map(model => (
              <tr key={model.name} className="border-t border-zinc-100">
                <th scope="row" className="sticky left-0 min-w-28 bg-white py-4 pr-3 text-left font-medium">
                  {model.name}
                </th>
                {metrics.map(([key]) => {
                  const best = key === "loss" ? Math.min : Math.max;
                  const leading = model[key] === best(...models.map(m => m[key]));
                  return (
                    <td key={key} className={`px-2 ${leading ? "font-bold text-zinc-950" : "text-zinc-600"}`}>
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
      <p className="mb-6 text-xs leading-5 text-zinc-500">Best scores in bold. Lower log loss is better.</p>
      <div className="divide-y divide-zinc-100 border-t border-zinc-100 text-sm leading-6">
        <details className="py-4">
          <summary className="cursor-pointer font-medium">Confusion matrices</summary>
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
        <details className="py-4">
          <summary className="cursor-pointer font-medium">How the models work</summary>
          <p className="mt-3 max-w-2xl text-zinc-600">
            Always HOLD predicts no change every time. The other models use bank bill rates and
            unemployment signals. Logistic regression weights each signal. Random forest averages
            many decision trees. XGBoost and CatBoost add trees sequentially to correct earlier errors.
          </p>
        </details>
        <details className="pt-4">
          <summary className="cursor-pointer font-medium">Evaluation methodology</summary>
          <p className="mt-3 max-w-2xl text-zinc-600">
            For each test year we trained only on earlier years, using data available by each forecast date.
            Accuracy counts every meeting equally. Balanced accuracy gives CUT, HOLD and HIKE equal weight.
            Macro F1 averages each class’s F1 score, combining precision and recall.
            Log loss penalises confident mistakes. Logistic regression and random forest used balanced
            class weights. The boosting models used equal weights per meeting.
          </p>
        </details>
      </div>
    </section>
  );
}
