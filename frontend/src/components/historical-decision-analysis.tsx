"use client";

import { useState } from "react";

import type {
  HistoricalDecisionRationale,
  HistoricalDecisionSummary,
} from "@/lib/api";

type HistoricalDecisionAnalysisProps = {
  decisions: HistoricalDecisionSummary[];
  initialRationale: HistoricalDecisionRationale | null;
};

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en-AU", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

function decisionBadgeClasses(decision: "CUT" | "HOLD" | "HIKE"): string {
  if (decision === "CUT") {
    return "bg-emerald-50 text-emerald-700 ring-emerald-600/20";
  }

  if (decision === "HIKE") {
    return "bg-rose-50 text-rose-700 ring-rose-600/20";
  }

  return "bg-zinc-100 text-zinc-700 ring-zinc-600/20";
}

export default function HistoricalDecisionAnalysis({
  decisions,
  initialRationale,
}: HistoricalDecisionAnalysisProps) {
  const initialDate =
    initialRationale?.announcement_date ??
    decisions[0]?.announcement_date ??
    "";

  const [selectedDate, setSelectedDate] = useState(initialDate);

  const [rationale, setRationale] =
    useState<HistoricalDecisionRationale | null>(initialRationale);

  const [loading, setLoading] = useState(false);

  const [error, setError] = useState<string | null>(null);

  async function selectDecision(announcementDate: string) {
    setSelectedDate(announcementDate);
    setLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams({
        announcement_date: announcementDate,
      });

      const response = await fetch(
        `/api/historical-decision-rationale?${params.toString()}`,
        {
          cache: "no-store",
        },
      );

      if (response.status === 404) {
        setRationale(null);

        setError("No stored analysis is available for this decision.");

        return;
      }

      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}.`);
      }

      const result = (await response.json()) as HistoricalDecisionRationale;

      setRationale(result);
    } catch {
      setRationale(null);

      setError("Historical decision analysis is temporarily unavailable.");
    } finally {
      setLoading(false);
    }
  }

  if (decisions.length === 0) {
    return (
      <section>
        <div className="mb-4">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-950">
            Historical decision analysis
          </h2>

          <p className="mt-2 max-w-3xl text-sm leading-6 text-zinc-600">
            Grounded summaries of the RBA&apos;s stated reasoning for previous
            monetary-policy decisions.
          </p>
        </div>

        <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          <p className="text-sm text-zinc-500">
            No historical analyses have been stored yet.
          </p>
        </div>
      </section>
    );
  }

  return (
    <section>
      <div className="mb-4">
        <h2 className="text-2xl font-semibold tracking-tight text-zinc-950">
          Historical decision analysis
        </h2>

        <p className="mt-2 max-w-3xl text-sm leading-6 text-zinc-600">
          Why did the RBA make previous cash-rate decisions? These summaries are
          generated only from the official statement released for each decision.
        </p>
      </div>

      <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 border-b border-zinc-200 pb-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <label
              htmlFor="historical-decision"
              className="text-xs font-medium uppercase tracking-wide text-zinc-500"
            >
              Decision
            </label>

            <select
              id="historical-decision"
              value={selectedDate}
              disabled={loading}
              onChange={(event) => {
                void selectDecision(event.target.value);
              }}
              className="mt-2 block w-full min-w-64 rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm font-medium text-zinc-900 shadow-sm outline-none focus:border-zinc-500 disabled:cursor-wait disabled:opacity-60"
            >
              {decisions.map((decision) => (
                <option
                  key={decision.announcement_date}
                  value={decision.announcement_date}
                >
                  {formatDate(decision.announcement_date)}
                  {" — "}
                  {decision.actual_decision}
                </option>
              ))}
            </select>
          </div>

          {loading && (
            <p className="text-sm text-zinc-500">Loading analysis…</p>
          )}
        </div>

        {error && (
          <div className="mt-6 rounded-xl border border-zinc-200 bg-zinc-50 p-4">
            <p className="text-sm text-zinc-600">{error}</p>
          </div>
        )}

        {!loading && rationale && (
          <div className="mt-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-sm text-zinc-500">
                  {formatDate(rationale.announcement_date)}
                </p>

                <div className="mt-2 flex flex-wrap items-center gap-3">
                  <span
                    className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset ${decisionBadgeClasses(
                      rationale.actual_decision,
                    )}`}
                  >
                    {rationale.actual_decision}
                  </span>

                  <p className="text-xl font-semibold tracking-tight text-zinc-950">
                    {rationale.previous_cash_rate_pct.toFixed(2)}%
                    <span className="mx-2 text-zinc-400">→</span>
                    {rationale.new_cash_rate_pct.toFixed(2)}%
                  </p>
                </div>
              </div>

              <p className="text-xs text-zinc-500">
                Effective {formatDate(rationale.effective_date)}
              </p>
            </div>

            <div className="mt-7">
              <p className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                RBA stated rationale
              </p>

              <p className="mt-3 whitespace-pre-line text-sm leading-7 text-zinc-700">
                {rationale.rba_rationale}
              </p>
            </div>

            <div className="mt-7 border-t border-zinc-200 pt-5">
              <a
                href={rationale.source_url}
                target="_blank"
                rel="noreferrer"
                className="text-sm font-medium text-zinc-900 underline decoration-zinc-300 underline-offset-4 hover:decoration-zinc-700"
              >
                Official RBA media release {rationale.release_number}
              </a>

              <p className="mt-3 max-w-3xl text-xs leading-5 text-zinc-500">
                This summary was generated once from the official RBA decision
                statement only. It does not use later economic data, news
                coverage, market commentary, or this project&apos;s forecasting
                model.
              </p>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
