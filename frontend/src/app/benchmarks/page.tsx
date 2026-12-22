import RateWatchHeader from "@/components/rate-watch-header";
import ModelComparison from "./model-comparison";

export const metadata = { title: "Models | RBA Rate Watch" };

export default function Benchmarks() {
  return (
    <>
      <RateWatchHeader active="/benchmarks" title="Model comparison">
        Historical results since 2018. Logistic regression powers the live forecasts.
      </RateWatchHeader>
      <ModelComparison />
    </>
  );
}
