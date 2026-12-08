export function RadialProgressRing({
  value = 0,
  label = 'Resolved',
  size = 64,
  strokeColor = '#059669',
}) {
  const pct = Math.max(0, Math.min(100, Number(value) || 0));
  const strokeWidth = 6;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - pct / 100);

  return (
    <div
      className="relative inline-flex items-center justify-center shrink-0"
      style={{ width: size, height: size }}
      aria-label={`${label}: ${pct}%`}
    >
      <svg width={size} height={size} className="-rotate-90" aria-hidden="true">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#e2e8f0"
          strokeWidth={strokeWidth}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          className="transition-all duration-500"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className="text-xs font-extrabold text-slate-900 tabular-nums">{pct}%</span>
      </div>
    </div>
  );
}

export function DonutBreakdownChart({
  title,
  subtitle,
  segments = [],
  centerLabel = 'Total',
  emptyMessage = 'No data recorded yet',
}) {
  const total = segments.reduce((acc, item) => acc + (Number(item.value) || 0), 0);
  const size = 112;
  const strokeWidth = 14;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  let cumulativeFraction = 0;
  const arcs = segments
    .filter((seg) => seg.value > 0)
    .map((seg) => {
      const fraction = total > 0 ? seg.value / total : 0;
      const dashLength = fraction * circumference;
      const offset = -cumulativeFraction * circumference;
      cumulativeFraction += fraction;
      return { ...seg, dashLength, offset };
    });

  return (
    <div className="ui-card p-4 space-y-3 min-w-0">
      <div>
        <h3 className="text-xs font-bold uppercase tracking-wide text-slate-700">{title}</h3>
        {subtitle && <p className="text-[11px] text-slate-500 mt-0.5">{subtitle}</p>}
      </div>

      {total === 0 ? (
        <p className="text-xs text-slate-500 py-6 text-center">{emptyMessage}</p>
      ) : (
        <div className="flex flex-wrap items-center gap-4">
          <div className="relative shrink-0" style={{ width: size, height: size }}>
            <svg width={size} height={size} className="-rotate-90" aria-label={title}>
              <circle
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke="#f1f5f9"
                strokeWidth={strokeWidth}
              />
              {arcs.map((arc) => (
                <circle
                  key={arc.label}
                  cx={size / 2}
                  cy={size / 2}
                  r={radius}
                  fill="none"
                  stroke={arc.color}
                  strokeWidth={strokeWidth}
                  strokeDasharray={`${arc.dashLength} ${circumference}`}
                  strokeDashoffset={arc.offset}
                />
              ))}
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center leading-tight">
              <span className="text-lg font-extrabold text-slate-900 tabular-nums">{total}</span>
              <span className="text-[10px] font-medium uppercase text-slate-500">
                {centerLabel}
              </span>
            </div>
          </div>

          <ul className="flex-1 min-w-[130px] space-y-1.5">
            {segments.map((seg) => {
              const pct = total > 0 ? Math.round((seg.value / total) * 100) : 0;
              return (
                <li key={seg.label} className="flex items-center justify-between gap-2 text-xs">
                  <span className="inline-flex items-center gap-1.5 text-slate-700 truncate">
                    <span
                      className="h-2.5 w-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: seg.color }}
                    />
                    <span className="truncate capitalize">{seg.label}</span>
                  </span>
                  <span className="font-semibold text-slate-900 tabular-nums shrink-0">
                    {seg.value}{' '}
                    <span className="text-[10px] font-normal text-slate-400">({pct}%)</span>
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}

export function HorizontalBarChart({
  title,
  subtitle,
  items = [],
  emptyMessage = 'No data available yet',
}) {
  const maxVal = items.reduce((mx, item) => Math.max(mx, Number(item.value) || 0), 0);

  return (
    <div className="ui-card p-4 space-y-3 min-w-0">
      <div>
        <h3 className="text-xs font-bold uppercase tracking-wide text-slate-700">{title}</h3>
        {subtitle && <p className="text-[11px] text-slate-500 mt-0.5">{subtitle}</p>}
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-slate-500 py-6 text-center">{emptyMessage}</p>
      ) : (
        <ul className="space-y-2.5">
          {items.map((item) => {
            const denominator = item.maxValue ?? (maxVal > 0 ? maxVal : 1);
            const widthPct = Math.max(
              item.value > 0 ? 6 : 0,
              Math.min(100, Math.round((item.value / denominator) * 100)),
            );
            return (
              <li key={item.label} className="space-y-1">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-medium text-slate-700 capitalize truncate">
                    {item.label}
                  </span>
                  <span className="font-bold text-slate-900 tabular-nums shrink-0">
                    {item.displayValue ?? item.value}
                  </span>
                </div>
                <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      item.colorClass || 'bg-brand-600'
                    }`}
                    style={{ width: `${widthPct}%` }}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export function StackedHealthBar({ title, segments = [] }) {
  const total = segments.reduce((sum, s) => sum + (Number(s.count) || 0), 0);

  return (
    <div className="space-y-2 min-w-0">
      {title && (
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-slate-700">{title}</span>
          <span className="text-[11px] text-slate-500 tabular-nums">{total} total</span>
        </div>
      )}
      <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden flex">
        {total === 0 ? (
          <div className="h-full w-full bg-slate-200" />
        ) : (
          segments
            .filter((s) => s.count > 0)
            .map((s) => (
              <div
                key={s.label}
                className={`h-full ${s.colorClass}`}
                style={{ width: `${(s.count / total) * 100}%` }}
                title={`${s.label}: ${s.count}`}
              />
            ))
        )}
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px]">
        {segments.map((s) => (
          <span key={s.label} className="inline-flex items-center gap-1.5 text-slate-600">
            <span className={`h-2 w-2 rounded-full ${s.colorClass}`} />
            <span>{s.label}:</span>
            <strong className={`tabular-nums ${s.textClass || 'text-slate-900'}`}>{s.count}</strong>
          </span>
        ))}
      </div>
    </div>
  );
}
