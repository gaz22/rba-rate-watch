"use client";

import { useState } from "react";
import { Decision, formatDate } from "@/components/decision";
import Horizon from "../horizon";
import report from "../explanations.json";

const names: Record<string, string> = {
  bank_bill_spread: "Bank bill spread",
  bank_bill_change_5d: "5-day bank bill change",
  bank_bill_change_20d: "20-day bank bill change",
  unemployment_rate_sa: "Unemployment rate",
  unemployment_change_1m: "1-month unemployment change",
  unemployment_change_3m: "3-month unemployment change",
};
const features = report.features.map((key, i) => ({ key, i, label: names[key] ?? key }));
const card = "rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm sm:p-6";
const signed = (n: number) => n.toFixed(3).replace(/^(?!-|0\.000)/, "+");

type Meeting = (typeof report.results)[number]["meetings"][number];

function strongest(model: Meeting["cat"], meeting: Meeting) {
  const index = model.effects.reduce((best, value, i, all) =>
    Math.abs(value) > Math.abs(all[best]) ? i : best, 0);
  const value = model.effects[index];
  if (value === 0) return "Only the baseline separated the two outcomes.";
  const direction = value > 0 ? meeting.cat.prediction : meeting.alternative;
  return `${features[index].label} had the largest effect, favouring ${direction}.`;
}

function Breakdown({ meeting }: { meeting: Meeting }) {
  const { cat, linear, alternative } = meeting;
  const max = Math.max(...cat.effects.map(Math.abs), 0.00001);
  const order = [...features].sort((a, b) => Math.abs(cat.effects[b.i]) - Math.abs(cat.effects[a.i]));
  return (
    <>
      <div className="mt-6 grid gap-4 border-y border-zinc-100 py-5 sm:grid-cols-[1fr_1fr_auto]">
        {([["CatBoost", cat], ["Logistic regression", linear]] as const).map(([name, model]) => (
          <div key={name}>
            <div className="flex flex-wrap items-center gap-2 text-sm font-medium">
              {name} <Decision value={model.prediction} />
            </div>
            <p className="mt-2 text-sm leading-6 text-zinc-600">{strongest(model, meeting)}</p>
          </div>
        ))}
        <div className="flex items-center gap-2 self-start text-sm font-medium">
          RBA <Decision value={meeting.actual} />
        </div>
      </div>
      <h3 className="mt-6 font-semibold">Why CatBoost favoured {cat.prediction} over {alternative}</h3>
      <p className="mt-1 text-sm leading-6 text-zinc-600">
        {cat.prediction === linear.prediction
          ? `Both models agreed. ${alternative} was CatBoost’s second choice.`
          : `Logistic regression favoured ${alternative}. Both columns compare the same outcomes.`}
        {" "}Positive scores favour {cat.prediction}. Negative scores favour {alternative}.
      </p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[540px] text-right text-sm tabular-nums">
          <caption className="sr-only">Feature contributions for {formatDate(meeting.date)}</caption>
          <thead className="text-xs text-zinc-500">
            <tr>
              <th className="py-3 text-left">Signal</th>
              <th>Input</th><th>CatBoost SHAP</th><th>Logistic regression</th>
            </tr>
          </thead>
          <tbody>
            {order.map(({ i, key, label }) => (
              <tr key={key} className="border-t border-zinc-100">
                <th scope="row" className="py-3 text-left font-medium">{label}</th>
                <td>{meeting.inputs[i].toFixed(2)}{key === "unemployment_rate_sa" ? "%" : " pp"}</td>
                <td>
                  <div className="flex items-center justify-end gap-2">
                    <div aria-hidden className="relative h-3 w-24 border-zinc-300 before:absolute before:inset-y-0 before:left-1/2 before:border-l">
                      <div
                        className={`absolute top-0.5 h-2 rounded-sm ${cat.effects[i] < 0 ? "right-1/2 bg-zinc-400" : "left-1/2 bg-zinc-900"}`}
                        style={{ width: `${50 * Math.abs(cat.effects[i]) / max}%` }}
                      />
                    </div>
                    <span className="w-14">{signed(cat.effects[i])}</span>
                  </div>
                </td>
                <td>{signed(linear.effects[i])}</td>
              </tr>
            ))}
          </tbody>
          <tfoot className="border-t border-zinc-200">
            <tr><th colSpan={2} className="pt-3 text-left font-medium">Baseline</th>
              <td className="pt-3">{signed(cat.baseline)}</td><td className="pt-3">{signed(linear.baseline)}</td></tr>
            <tr className="font-semibold"><th colSpan={2} className="pt-2 text-left">Final score difference</th>
              <td className="pt-2">{signed(cat.margin)}</td><td className="pt-2">{signed(linear.margin)}</td></tr>
          </tfoot>
        </table>
      </div>
      <p className="mt-4 text-xs leading-5 text-zinc-500">
        Inputs as of {formatDate(meeting.forecast)}. “pp” means percentage points. Each model’s baseline
        plus its contributions gives the difference in raw scores, subject to rounding. These scores
        are not probabilities. Compare directions across models, as their scales differ.
      </p>
    </>
  );
}

export default function Explorer() {
  const [days, setDays] = useState(1);
  const [selected, setSelected] = useState("");
  const [onlyDisagreements, setOnlyDisagreements] = useState(false);
  const result = report.results.find(item => item.days === days);
  if (!result) return null;
  const { meetings, importance } = result;
  const disagreements = meetings.filter(m => m.cat.prediction !== m.linear.prediction);
  const options = onlyDisagreements && disagreements.length ? disagreements : meetings;
  const meeting = options.find(m => m.date === selected) ?? options[0];
  const ranked = [...features].sort((a, b) => importance[b.i] - importance[a.i]);
  const peak = importance[ranked[0].i] || 1;

  return (
    <div className="space-y-6">
      <Horizon days={days} onChange={setDays} />
      <section className={card}>
      <h2 className="text-xl font-semibold tracking-tight">What influences CatBoost predictions?</h2>
      <p className="mt-2 text-sm leading-6 text-zinc-600">
        Average impact across all {meetings.length} historical meetings and all three outcomes.
      </p>
        <ol className="mt-5 space-y-3">
          {ranked.map(({ i, key, label }) => (
            <li key={key} className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 text-sm sm:grid-cols-[15rem_1fr_3rem]">
              <span>{label}</span>
              <div className="col-span-2 row-start-2 h-2 rounded-full bg-zinc-100 sm:col-span-1 sm:row-start-auto">
                <div className="h-full rounded-full bg-zinc-800" style={{ width: `${100 * importance[i] / peak}%` }} />
              </div>
              <span className="text-right tabular-nums">{importance[i].toFixed(3)}</span>
            </li>
          ))}
        </ol>
        <details className="mt-5 text-sm leading-6">
          <summary className="cursor-pointer font-medium">How to read SHAP values</summary>
          <p className="mt-2 max-w-3xl text-zinc-600">
            SHAP assigns each input a share of the change from CatBoost’s baseline score.
            This ranking averages absolute SHAP values so opposing effects cannot cancel.
            Each model trained only on earlier years. These explanations describe model behaviour,
            not the RBA’s reasons for its decisions.
          </p>
        </details>
      <details className="mt-3">
        <summary className="cursor-pointer text-sm font-medium">Explore individual predictions</summary>
        <div className="mt-4 flex flex-wrap items-center gap-4 text-sm">
          <select aria-label="RBA meeting" value={meeting.date} onChange={e => setSelected(e.target.value)}
            className="rounded-lg border border-zinc-300 bg-white px-3 py-2">
            {options.map(m => <option key={m.date} value={m.date}>{formatDate(m.date)}</option>)}
          </select>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={options === disagreements} disabled={!disagreements.length}
              onChange={e => setOnlyDisagreements(e.target.checked)} className="accent-zinc-900" />
            Only disagreements ({disagreements.length})
          </label>
        </div>
        <Breakdown meeting={meeting} />
      </details>
      </section>
    </div>
  );
}
