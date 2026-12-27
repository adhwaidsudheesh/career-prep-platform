export function PortalPlaceholder({
  portal,
  title,
  day,
  description,
  features,
}: {
  portal: string;
  title: string;
  day: string;
  description: string;
  features: string[];
}) {
  return (
    <div className="space-y-5">
      <header className="border-b border-[var(--rule)] pb-4">
        <p className="text-xs uppercase tracking-wider text-[var(--ink-muted)] font-medium">
          {portal} · Scheduled for {day}
        </p>
        <h1 className="text-2xl font-semibold text-[var(--ink)] mt-0.5">{title}</h1>
        <p className="text-sm text-[var(--ink-muted)] mt-1">{description}</p>
      </header>
      <section className="panel p-6 space-y-3">
        <p className="margin-note text-[21px]">
          Building one day at a time — this portal unlocks on {day}.
        </p>
        <ul className="list-disc pl-5 text-sm text-[var(--ink)] space-y-1">
          {features.map((f) => (
            <li key={f}>{f}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
