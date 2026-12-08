const STATUS_LABELS = {
  reported: 'Reported',
  analysing: 'Analysing',
  under_review: 'Under Review',
  in_progress: 'In Progress',
  resolved: 'Resolved',
  verified: 'Verified',
  closed: 'Closed',
};

const STATUS_STYLES = {
  reported: 'bg-slate-100 text-slate-700',
  analysing: 'bg-indigo-50 text-indigo-700',
  under_review: 'bg-amber-50 text-amber-800',
  in_progress: 'bg-sky-50 text-sky-700',
  resolved: 'bg-emerald-50 text-emerald-700',
  verified: 'bg-teal-50 text-teal-800',
  closed: 'bg-slate-200 text-slate-600',
};

export default function StatusBadge({ status }) {
  const label = STATUS_LABELS[status] || status;
  const style = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700';

  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${style}`}
    >
      {label}
    </span>
  );
}
