export default function KpiCards({ metrics, byCategory = {} }) {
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

  const categories = Object.entries(byCategory);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {cards.map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-1"
          >
            <p className="text-xs font-medium text-slate-500">{card.label}</p>
            <p className={`text-2xl font-bold ${card.tone}`}>{card.value}</p>
          </div>
        ))}
      </div>

      {categories.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
            Reports by Category
          </p>
          <div className="flex flex-wrap gap-2">
            {categories.map(([cat, count]) => (
              <span
                key={cat}
                className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700"
              >
                <span className="capitalize">{cat.replace('_', '/')}</span>
                <span className="rounded-full bg-white px-1.5 py-0.5 text-[11px] font-bold text-slate-900">
                  {count}
                </span>
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
