import { getForecastComparison } from "@/lib/api";
import ComparisonHeader from "../comparison-header";
import LiveComparison from "../live-comparison";

export const instant = false;
export const metadata = { title: "Live comparison | RBA Rate Watch" };

export default async function LivePage() {
  const report = await getForecastComparison().catch(() => null);
  return (
    <>
      <ComparisonHeader active="/benchmarks/live" />
      <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold tracking-tight">Logistic regression vs CatBoost</h2>
        {!report ? (
          <p className="mt-2 text-sm text-zinc-600">Live results are temporarily unavailable.</p>
        ) : report.overall.paired === 0 ? (
          <p className="mt-2 text-sm text-zinc-600">
            Waiting for the first meeting where both models record a forecast.
          </p>
        ) : (
          <LiveComparison report={report} />
        )}
      </section>
    </>
  );
}
