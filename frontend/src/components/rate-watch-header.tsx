import Link from "next/link";

const pages = [
  { href: "/", label: "Overview" },
  { href: "/history", label: "History" },
  { href: "/benchmarks", label: "Models" },
] as const;

type Props = {
  active: (typeof pages)[number]["href"];
  title: string;
  children?: React.ReactNode;
};

export default function RateWatchHeader({ active, title, children }: Props) {
  return (
    <header className="mb-10">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm font-medium uppercase tracking-[0.18em] text-zinc-500">
          RBA Rate Watch
        </p>
        <nav aria-label="Main" className="flex rounded-full border border-zinc-200 bg-white p-1 shadow-sm">
          {pages.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              aria-current={active === href ? "page" : undefined}
              className={`rounded-full px-3 py-2 text-sm font-medium transition-colors sm:px-4 ${
                active === href
                  ? "bg-zinc-950 text-white"
                  : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-950"
              }`}
            >
              {label}
            </Link>
          ))}
        </nav>
      </div>
      <h1 className="mt-5 text-4xl font-semibold tracking-tight text-zinc-950 sm:text-5xl">
        {title}
      </h1>
      {children && <p className="mt-4 max-w-3xl text-base leading-7 text-zinc-600">{children}</p>}
    </header>
  );
}
