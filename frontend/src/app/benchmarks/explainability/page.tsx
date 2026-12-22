import ComparisonHeader from "../comparison-header";
import Explorer from "./explorer";

export const metadata = { title: "Explainability | RBA Rate Watch" };

export default function Explainability() {
  return (
    <>
      <ComparisonHeader active="/benchmarks/explainability" />
      <Explorer />
    </>
  );
}
