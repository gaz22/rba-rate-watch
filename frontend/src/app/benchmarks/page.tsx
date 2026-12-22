import ComparisonHeader from "./comparison-header";
import ModelComparison from "./model-comparison";

export const metadata = { title: "Models | RBA Rate Watch" };

export default function Benchmarks() {
  return (
    <>
      <ComparisonHeader active="/benchmarks" />
      <ModelComparison />
    </>
  );
}
