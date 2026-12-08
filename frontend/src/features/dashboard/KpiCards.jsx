export default function KpiCards({ metrics }) {
  const cards = [
    { label: 'Total Reports', value: metrics?.total_reports ?? 0, tone: 'text-slate-900' },
    { label: 'Open Incidents', value: metrics?.open_incidents ?? 0, tone: 'text-brand-700' },
    {
      label: 'Critical / High',
      value: metrics?.critical_high_incidents ?? 0,
      tone: 'text-red-700',
    },
    {
      label: 'Recurring Incidents',
      value: metrics?.recurring_incidents ?? 0,
      tone: 'text-amber-700',
    },
    {
      label: 'Needs Duplicate Review',
      value: metrics?.needs_duplicate_review ?? 0,
      tone: 'text-indigo-700',
    },
    {
      label: 'Est. Affected Users',
      value: metrics?.total_estimated_affected_users ?? 0,
      tone: 'text-slate-900',
    },
  ];

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
      {cards.map((card) => (
        <div
          key={card.label}
          className="ui-card p-3.5 sm:p-4 flex flex-col justify-between min-h-[82px]"
        >
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 leading-snug">
            {card.label}
          </p>
          <p className={`text-2xl font-extrabold tabular-nums pt-1.5 ${card.tone}`}>{card.value}</p>
        </div>
      ))}
    </div>
  );
}
