import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listMyReports } from '../api/reportingApi';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function MyReportsPage() {
  const { user, loading: authLoading } = useAuth();
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadReports = useCallback(async () => {
    if (!user) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await listMyReports({ status: statusFilter });
      setItems(data.items || []);
    } catch (err) {
      setError(err.message || 'Unable to load your submitted reports.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, user]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  if (authLoading) {
    return <LoadingState message="Checking Pi session..." />;
  }

  if (!user) {
    return (
      <div className="max-w-xl mx-auto ui-card p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">My Submitted Reports</h1>
        <p className="text-sm text-slate-600">
          Sign in with your Pi account to track issues you have reported.
        </p>
        <PiSignInButton />
      </div>
    );
  }

  const resolvedCnt = items.filter((r) =>
    ['resolved', 'verified', 'closed'].includes(r.status),
  ).length;
  const openCnt = items.length - resolvedCnt;

  return (
    <div className="space-y-5">
      <header className="ui-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900">
            My Submitted Reports
          </h1>
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
            <span className="inline-flex items-center rounded-full bg-slate-100 px-2.5 py-0.5 font-semibold text-slate-800 tabular-nums">
              {items.length} Total
            </span>
            <span className="inline-flex items-center rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 font-semibold text-amber-800 tabular-nums">
              {openCnt} Active
            </span>
            <span className="inline-flex items-center rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 font-semibold text-emerald-800 tabular-nums">
              {resolvedCnt} Fixed
            </span>
          </div>
        </div>

        <select
          aria-label="Filter reports by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm leading-snug font-medium"
        >
          <option value="">All Statuses</option>
          <option value="reported">Reported</option>
          <option value="analysing">Analysing</option>
          <option value="under_review">Under Review</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
          <option value="verified">Verified</option>
          <option value="closed">Closed</option>
        </select>
      </header>

      <ErrorBanner message={error} onRetry={loadReports} />

      {loading ? (
        <LoadingState message="Loading your reports..." />
      ) : items.length === 0 ? (
        <EmptyState
          title="No reports found"
          description="Issues you submit through an application's Reporting Portal link will appear here."
          action={
            <Link to="/directory" className="ui-btn-primary text-xs px-4">
              Browse Pi Apps Directory →
            </Link>
          }
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {items.map((rep) => (
            <li key={rep.id}>
              <Link
                to={`/track/${rep.tracking_ref}`}
                className="ui-card block p-4 sm:p-5 h-full hover:border-brand-400 hover:shadow-elevated transition space-y-2.5"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-mono text-slate-500 truncate">
                      {rep.tracking_ref} · {rep.application_name}
                    </p>
                    <h2 className="text-base font-bold text-slate-900 mt-0.5 break-words">
                      {rep.title}
                    </h2>
                  </div>
                  <StatusBadge status={rep.status} />
                </div>
                <p className="text-xs text-slate-500 capitalize">
                  Category: {rep.category.replace('_', '/')} · Submitted{' '}
                  {new Date(rep.created_at).toLocaleDateString()}
                </p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
