import Link from "next/link";
import RateWatchHeader from "@/components/rate-watch-header";

const views = [
  { href: "/benchmarks", label: "Historical backtest" },
  { href: "/benchmarks/live", label: "Live comparison" },
  { href: "/benchmarks/explainability", label: "Explainability" },
] as const;

type View = (typeof views)[number]["href"];

export default function ComparisonHeader({ active }: { active: View }) {
  return (
    <>
      <RateWatchHeader active="/benchmarks" title="Model comparison" />
      <nav aria-label="Comparison views" className="mb-6 flex justify-between gap-2 border-b border-zinc-200 text-xs font-medium sm:justify-start sm:gap-6 sm:text-sm">
        {views.map(({ href, label }) => (
          <Link
            key={href}
            href={href}
            aria-current={href === active ? "page" : undefined}
            className="-mb-px border-b-2 border-transparent pb-3 text-center text-zinc-500 hover:text-zinc-950 aria-[current=page]:border-zinc-950 aria-[current=page]:text-zinc-950"
          >
            {label}
          </Link>
        ))}
      </nav>
    </>
  );
}
