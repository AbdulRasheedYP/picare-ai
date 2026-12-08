import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getAppDashboard, listAppIncidents } from '../api/dashboardApi';
import { getApplication } from '../api/tenancyApi';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import IncidentTable from '../features/dashboard/IncidentTable';
import KpiCards from '../features/dashboard/KpiCards';

const DEFAULT_FILTERS = {
  q: '',
  status: '',
  severity: '',
  category: '',
  needsReview: false,
  sort: 'created_at',
  page: 1,
  pageSize: 20,
};

export default function DeveloperDashboardPage() {
  const { appId } = useParams();
  const { user, loading: authLoading } = useAuth();
  const [app, setApp] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [incidentsData, setIncidentsData] = useState({ items: [], pagination: null });
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [loadingInitial, setLoadingInitial] = useState(true);
  const [loadingList, setLoadingList] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);
  const [error, setError] = useState(null);

  const loadDashboardOverview = useCallback(async () => {
    if (!user || !appId) {
      setLoadingInitial(false);
      return;
    }
    setLoadingInitial(true);
    setError(null);
    try {
      const [appInfo, dashInfo] = await Promise.all([
        getApplication(appId),
        getAppDashboard(appId),
      ]);
      setApp(appInfo);
      setDashboard(dashInfo);
    } catch (err) {
      setError(err.message || 'Unable to load developer dashboard.');
    } finally {
      setLoadingInitial(false);
    }
  }, [appId, user]);

  const loadIncidents = useCallback(async () => {
    if (!user || !appId) {
      return;
    }
    setLoadingList(true);
    try {
      const data = await listAppIncidents(appId, filters);
      setIncidentsData(data);
    } catch (err) {
      setError(err.message || 'Unable to load incidents list.');
    } finally {
      setLoadingList(false);
    }
  }, [appId, filters, user]);

  useEffect(() => {
    loadDashboardOverview();
  }, [loadDashboardOverview]);

  useEffect(() => {
    loadIncidents();
  }, [loadIncidents]);

  const handleFilterChange = (patch) => {
    setFilters((prev) => ({ ...prev, ...patch }));
  };

  if (authLoading || loadingInitial) {
    return <LoadingState message="Loading Developer Dashboard..." />;
  }

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Developer Sign-In Required</h1>
        <p className="text-sm text-slate-600">
          Sign in with your Pi account to inspect reliability KPIs and customer bug reports.
        </p>
        <PiSignInButton />
      </div>
    );
  }

  if (error && !dashboard) {
    return (
      <div className="space-y-4">
        <ErrorBanner message={error} onRetry={loadDashboardOverview} />
        <Link to="/onboarding" className="text-sm font-medium text-brand-600 hover:underline">
          ← Back to Onboarding
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="ui-card p-5 sm:p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/onboarding" className="text-xs font-semibold text-brand-600 hover:underline">
            ← Back to Organizations &amp; Apps
          </Link>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 mt-1">
            {app?.name || 'Application'} Dashboard
          </h1>
          {app?.reporting_slug && (
            <p className="text-xs text-slate-500 mt-0.5">
              Portal slug:{' '}
              <span className="font-mono text-slate-700">/report/{app.reporting_slug}</span>
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {app?.reporting_url && (
            <button
              type="button"
              onClick={async () => {
                try {
                  await navigator.clipboard?.writeText(app.reporting_url);
                  setCopiedLink(true);
                  setTimeout(() => setCopiedLink(false), 2000);
                } catch {
                  setCopiedLink(false);
                }
              }}
              className="ui-btn-secondary text-xs px-4"
            >
              {copiedLink ? 'Copied!' : 'Copy Portal Link'}
            </button>
          )}
          {app?.reporting_slug && (
            <Link to={`/report/${app.reporting_slug}`} className="ui-btn-secondary text-xs px-4">
              Preview Reporting Portal
            </Link>
          )}
          <Link to={`/apps/${appId}/settings`} className="ui-btn-primary text-xs px-4">
            App Settings &amp; Team
          </Link>
        </div>
      </div>

      <ErrorBanner message={error} onRetry={loadIncidents} />

      {dashboard && <KpiCards metrics={dashboard.metrics} byCategory={dashboard.by_category} />}

      {dashboard && dashboard.metrics.total_reports === 0 ? (
        <EmptyState
          title="No bug reports received yet"
          description="Share your dedicated Reporting Portal link inside your Pi app so Pioneers can report issues here."
          action={
            app?.reporting_slug && (
              <Link
                to={`/report/${app.reporting_slug}`}
                className="inline-flex items-center min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700"
              >
                Preview Reporting Portal
              </Link>
            )
          }
        />
      ) : (
        <IncidentTable
          appId={appId}
          items={incidentsData.items}
          pagination={incidentsData.pagination}
          filters={filters}
          onFilterChange={handleFilterChange}
          loading={loadingList}
        />
      )}
    </div>
  );
}
