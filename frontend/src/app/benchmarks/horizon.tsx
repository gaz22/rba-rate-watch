type Props = {
  days: number;
  onChange: (days: number) => void;
};

export default function Horizon({ days, onChange }: Props) {
  return (
    <div role="group" aria-label="Time before decision" className="inline-flex rounded-xl bg-zinc-100 p-1">
      {[1, 7].map(value => (
        <button
          key={value}
          aria-pressed={days === value}
          onClick={() => onChange(value)}
          className="cursor-pointer rounded-lg px-3 py-2 text-sm font-medium text-zinc-600 aria-pressed:bg-white aria-pressed:text-zinc-950 aria-pressed:shadow-sm"
        >
          {value} {value === 1 ? "day" : "days"} before
        </button>
      ))}
    </div>
  );
}
