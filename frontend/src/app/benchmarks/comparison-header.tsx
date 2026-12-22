import Link from "next/link";
import RateWatchHeader from "@/components/rate-watch-header";

const views = [
  { href: "/benchmarks", label: "Historical backtest" },
  { href: "/benchmarks/live", label: "Live comparison" },
] as const;

export default function ComparisonHeader({ live = false }: { live?: boolean }) {
  const active = live ? "/benchmarks/live" : "/benchmarks";
  return (
    <>
      <RateWatchHeader active="/benchmarks" title="Model comparison">
        {live
          ? "Logistic regression powers the live forecast. CatBoost makes a separate prediction using the same inputs."
          : "Historical results since 2018. Logistic regression powers the live forecasts."}
      </RateWatchHeader>
      <nav aria-label="Comparison views" className="mb-6 flex gap-5 border-b border-zinc-200 text-sm font-medium">
        {views.map(({ href, label }) => (
          <Link
            key={href}
            href={href}
            aria-current={href === active ? "page" : undefined}
            className="-mb-px border-b-2 border-transparent pb-3 text-zinc-500 hover:text-zinc-950 aria-[current=page]:border-zinc-950 aria-[current=page]:text-zinc-950"
          >
            {label}
          </Link>
        ))}
      </nav>
    </>
  );
}
