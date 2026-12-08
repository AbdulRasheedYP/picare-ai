const SEVERITY_STYLES = {
  critical: 'bg-red-100 text-red-800 border border-red-200',
  high: 'bg-orange-100 text-orange-800 border border-orange-200',
  medium: 'bg-amber-100 text-amber-800 border border-amber-200',
  low: 'bg-slate-100 text-slate-700 border border-slate-200',
};

export default function SeverityBadge({ severity }) {
  const normalized = (severity || 'medium').toLowerCase();
  const style = SEVERITY_STYLES[normalized] || SEVERITY_STYLES.medium;

  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${style}`}
    >
      {normalized}
    </span>
  );
}
