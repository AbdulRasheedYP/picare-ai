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
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">My Submitted Reports</h1>
        <p className="text-sm text-slate-600">
          Sign in with your Pi account to track issues you have reported.
        </p>
        <PiSignInButton />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Submitted Reports</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Track status updates and developer resolutions across Pi apps.
          </p>
        </div>

        <select
          aria-label="Filter reports by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="min-h-[44px] rounded-lg border border-slate-300 bg-white px-3 text-sm"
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
      </div>

      <ErrorBanner message={error} onRetry={loadReports} />

      {loading ? (
        <LoadingState message="Loading your reports..." />
      ) : items.length === 0 ? (
        <EmptyState
          title="No reports found"
          description="Issues you submit through an application's Reporting Portal link will appear here."
        />
      ) : (
        <ul className="space-y-3">
          {items.map((rep) => (
            <li key={rep.id}>
              <Link
                to={`/track/${rep.tracking_ref}`}
                className="block rounded-xl border border-slate-200 bg-white p-4 hover:border-brand-500 transition-colors shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-mono text-slate-500">
                      {rep.tracking_ref} · {rep.application_name}
                    </p>
                    <h2 className="text-base font-semibold text-slate-900 mt-0.5">{rep.title}</h2>
                  </div>
                  <StatusBadge status={rep.status} />
                </div>
                <p className="mt-2 text-xs text-slate-500 capitalize">
                  Category: {rep.category} · Submitted{' '}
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
