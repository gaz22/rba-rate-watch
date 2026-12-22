export function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en-AU", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${value}T00:00:00Z`));
}

export function Decision({ value }: { value: string }) {
  const color = value === "CUT" ? "bg-emerald-50 text-emerald-700"
    : value === "HIKE" ? "bg-rose-50 text-rose-700" : "bg-zinc-100 text-zinc-700";
  return <span className={`rounded-full px-3 py-1 text-xs font-semibold ${color}`}>{value}</span>;
}
