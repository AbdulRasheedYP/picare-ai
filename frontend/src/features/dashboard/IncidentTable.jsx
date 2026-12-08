import { Link } from 'react-router-dom';
import EmptyState from '../../components/EmptyState';
import SeverityBadge from '../../components/SeverityBadge';
import StatusBadge from '../../components/StatusBadge';

const STATUS_OPTIONS = [
  { value: '', label: 'All Statuses' },
  { value: 'reported', label: 'Reported' },
  { value: 'analysing', label: 'Analysing' },
  { value: 'under_review', label: 'Under Review' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'verified', label: 'Verified' },
  { value: 'closed', label: 'Closed' },
];

const SEVERITY_OPTIONS = [
  { value: '', label: 'All Severities' },
  { value: 'critical', label: 'Critical' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
];

const CATEGORY_OPTIONS = [
  { value: '', label: 'All Categories' },
  { value: 'crash', label: 'Crash' },
  { value: 'payment', label: 'Payment' },
  { value: 'auth', label: 'Auth' },
  { value: 'performance', label: 'Performance' },
  { value: 'ui_ux', label: 'UI/UX' },
  { value: 'integration', label: 'Integration' },
  { value: 'other', label: 'Other' },
];

export default function IncidentTable({
  appId,
  items,
  pagination,
  filters,
  onFilterChange,
  loading = false,
}) {
  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <label htmlFor="incident-search" className="block text-xs font-medium text-slate-600">
              Search Incidents
            </label>
            <input
              id="incident-search"
              type="search"
              value={filters.q}
              onChange={(e) => onFilterChange({ q: e.target.value, page: 1 })}
              placeholder="Search title or summary..."
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>

          <div>
            <label htmlFor="filter-status" className="block text-xs font-medium text-slate-600">
              Status
            </label>
            <select
              id="filter-status"
              value={filters.status}
              onChange={(e) => onFilterChange({ status: e.target.value, page: 1 })}
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 py-2.5 text-sm leading-snug bg-white"
            >
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-severity" className="block text-xs font-medium text-slate-600">
              Severity
            </label>
            <select
              id="filter-severity"
              value={filters.severity}
              onChange={(e) => onFilterChange({ severity: e.target.value, page: 1 })}
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 py-2.5 text-sm leading-snug bg-white"
            >
              {SEVERITY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-sort" className="block text-xs font-medium text-slate-600">
              Sort By
            </label>
            <select
              id="filter-sort"
              value={filters.sort}
              onChange={(e) => onFilterChange({ sort: e.target.value, page: 1 })}
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 py-2.5 text-sm leading-snug bg-white"
            >
              <option value="created_at">Newest First</option>
              <option value="severity">Highest Severity</option>
              <option value="report_count">Most Reports</option>
              <option value="updated_at">Recently Updated</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Filter by category"
              value={filters.category}
              onChange={(e) => onFilterChange({ category: e.target.value, page: 1 })}
              className="min-h-[44px] rounded-lg border border-slate-300 px-3 py-2.5 text-xs font-medium leading-snug bg-white"
            >
              {CATEGORY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <label className="inline-flex items-center gap-2 min-h-[44px] px-2 text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={filters.needsReview}
                onChange={(e) => onFilterChange({ needsReview: e.target.checked, page: 1 })}
                className="h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              <span>Needs Duplicate Review Only</span>
            </label>
          </div>

          <span className="text-xs text-slate-500">
            {pagination?.total_items ?? items.length} incident(s)
          </span>
        </div>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title="No matching incidents"
          description="Try clearing filters, or share your Reporting Portal link to collect customer bug reports."
        />
      ) : (
        <div className={`space-y-3 ${loading ? 'opacity-60' : ''}`}>
          {items.map((inc) => (
            <Link
              key={inc.id}
              to={`/apps/${appId}/incidents/${inc.id}`}
              className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-brand-400 transition-colors"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <SeverityBadge severity={inc.severity} />
                    <StatusBadge status={inc.status} />
                    {inc.needs_duplicate_review && (
                      <span className="inline-flex items-center rounded-full bg-indigo-100 text-indigo-800 px-2.5 py-0.5 text-xs font-semibold">
                        Duplicate Review
                      </span>
                    )}
                    <span className="text-xs text-slate-500 capitalize">
                      {inc.category.replace('_', '/')}
                    </span>
                  </div>

                  <h3 className="font-semibold text-slate-900">{inc.title}</h3>
                  <p className="text-sm text-slate-600 line-clamp-2">{inc.summary}</p>
                </div>

                <div className="text-right shrink-0 space-y-1">
                  <p className="text-xs font-semibold text-slate-800">
                    {inc.report_count} {inc.report_count === 1 ? 'report' : 'reports'}
                  </p>
                  <p className="text-xs text-slate-500">~{inc.estimated_affected_users} affected</p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {pagination && pagination.total_pages > 1 && (
        <div className="flex items-center justify-between pt-2">
          <button
            type="button"
            disabled={pagination.page <= 1}
            onClick={() => onFilterChange({ page: pagination.page - 1 })}
            className="min-h-[44px] px-4 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 disabled:opacity-50"
          >
            Previous
          </button>
          <span className="text-xs text-slate-600">
            Page {pagination.page} of {pagination.total_pages}
          </span>
          <button
            type="button"
            disabled={pagination.page >= pagination.total_pages}
            onClick={() => onFilterChange({ page: pagination.page + 1 })}
            className="min-h-[44px] px-4 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
