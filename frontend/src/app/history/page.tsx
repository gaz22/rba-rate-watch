import RateWatchHeader from "@/components/rate-watch-header";
import HistoricalDecisionAnalysis from "@/components/historical-decision-analysis";
import ForecastPerformancePanel from "@/components/forecast-performance";
import { getForecastPerformance, getHistoricalDecisions, getHistoricalDecisionRationale } from "@/lib/api";

export const instant = false;
export const metadata = { title: "History | RBA Rate Watch" };

export default async function History() {
  const [{ decisions }, performance] = await Promise.all([
    getHistoricalDecisions(), getForecastPerformance(),
  ]);
  const latest = decisions[0];
  const initial = latest ? await getHistoricalDecisionRationale(latest.announcement_date) : null;

  return (
    <>
      <RateWatchHeader active="/history" title="Decision history">
        Explore the RBA’s reasons for each decision and compare our live forecasts with outcomes.
      </RateWatchHeader>
      <div className="space-y-6">
        <HistoricalDecisionAnalysis decisions={decisions} initialRationale={initial} />
        <ForecastPerformancePanel performance={performance} />
      </div>
    </>
  );
}
