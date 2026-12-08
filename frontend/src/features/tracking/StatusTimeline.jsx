const LIFECYCLE_STEPS = [
  { key: 'reported', label: 'Reported' },
  { key: 'analysing', label: 'Analysing' },
  { key: 'under_review', label: 'Under Review' },
  { key: 'in_progress', label: 'In Progress' },
  { key: 'resolved', label: 'Resolved' },
  { key: 'verified', label: 'Verified' },
  { key: 'closed', label: 'Closed' },
];

export default function StatusTimeline({ currentStatus, aiStatus }) {
  const activeIdx = Math.max(
    0,
    LIFECYCLE_STEPS.findIndex((step) => step.key === currentStatus),
  );
  const isAiRunning = aiStatus === 'pending' || aiStatus === 'processing';

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-slate-900">Issue Progress</h2>
        {isAiRunning && (
          <span
            role="status"
            className="inline-flex items-center gap-2 rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700"
          >
            <span className="h-2 w-2 animate-pulse rounded-full bg-indigo-600" />
            AI Analysing report...
          </span>
        )}
      </div>

      <ol className="grid grid-cols-2 sm:grid-cols-7 gap-2">
        {LIFECYCLE_STEPS.map((step, idx) => {
          const completed = idx <= activeIdx;
          const isCurrent = idx === activeIdx;
          return (
            <li
              key={step.key}
              className={`rounded-lg border px-2.5 py-2 text-center text-xs font-medium ${
                isCurrent
                  ? 'border-brand-600 bg-brand-50 text-brand-700 font-semibold'
                  : completed
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                    : 'border-slate-200 bg-slate-50 text-slate-500'
              }`}
            >
              {step.label}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
