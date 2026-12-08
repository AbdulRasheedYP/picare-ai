import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getAppDashboard, listAppIncidents } from '../api/dashboardApi';
import { getApplication } from '../api/tenancyApi';
import { DonutBreakdownChart, HorizontalBarChart } from '../components/AnalyticsCharts';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import IncidentTable from '../features/dashboard/IncidentTable';
import KpiCards from '../features/dashboard/KpiCards';

const CATEGORY_LABELS = {
  payment: 'Payment',
  auth: 'Auth',
  crash: 'Crash',
  performance: 'Performance',
  ui_ux: 'UI/UX',
  integration: 'Integration',
  other: 'Other',
};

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

  const items = incidentsData.items || [];
  const severityCounts = { critical: 0, high: 0, medium: 0, low: 0 };
  const statusCounts = { active: 0, progress: 0, resolved: 0 };
  for (const inc of items) {
    if (inc.severity in severityCounts) {
      severityCounts[inc.severity] += 1;
    }
    if (['resolved', 'verified', 'closed'].includes(inc.status)) {
      statusCounts.resolved += 1;
    } else if (inc.status === 'in_progress') {
      statusCounts.progress += 1;
    } else {
      statusCounts.active += 1;
    }
  }

  const categoryBars = Object.entries(dashboard?.by_category || {})
    .sort((a, b) => b[1] - a[1])
    .map(([cat, count]) => ({
      label: CATEGORY_LABELS[cat] || cat.replace('_', '/'),
      value: count,
      colorClass: cat === 'payment' ? 'bg-brand-600' : 'bg-indigo-500',
    }));

  const pipelineBars = [
    {
      label: 'Open Triage Queue',
      value: dashboard?.metrics?.open_incidents ?? statusCounts.active,
      colorClass: 'bg-amber-500',
    },
    {
      label: 'In Progress Fixes',
      value: statusCounts.progress,
      colorClass: 'bg-brand-600',
    },
    {
      label: 'Recurring Clusters',
      value: dashboard?.metrics?.recurring_incidents ?? 0,
      colorClass: 'bg-indigo-500',
    },
    {
      label: 'Resolved / Verified',
      value: statusCounts.resolved,
      colorClass: 'bg-emerald-500',
    },
  ];

  return (
    <div className="space-y-5">
      <div className="ui-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/onboarding" className="text-xs font-semibold text-brand-600 hover:underline">
            ← Back to Organizations &amp; Apps
          </Link>
          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900 mt-0.5">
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
              className="ui-btn-secondary text-xs px-3.5"
            >
              {copiedLink ? 'Copied!' : 'Copy Portal Link'}
            </button>
          )}
          {app?.reporting_slug && (
            <Link to={`/report/${app.reporting_slug}`} className="ui-btn-secondary text-xs px-3.5">
              Preview Reporting Portal
            </Link>
          )}
          <Link to={`/apps/${appId}/settings`} className="ui-btn-primary text-xs px-4">
            App Settings &amp; Team
          </Link>
        </div>
      </div>

      <ErrorBanner message={error} onRetry={loadIncidents} />

      {dashboard && <KpiCards metrics={dashboard.metrics} />}

      {dashboard && (
        <section className="grid gap-4 md:grid-cols-3">
          <DonutBreakdownChart
            title="Severity Distribution"
            subtitle="Active & historical incident risk mix"
            centerLabel="Incidents"
            segments={[
              { label: 'Critical', value: severityCounts.critical, color: '#dc2626' },
              { label: 'High', value: severityCounts.high, color: '#ea580c' },
              { label: 'Medium', value: severityCounts.medium, color: '#d97706' },
              { label: 'Low', value: severityCounts.low, color: '#059669' },
            ]}
          />
          <HorizontalBarChart
            title="Reports by Category"
            subtitle="Distribution across Pi app modules"
            items={categoryBars}
          />
          <HorizontalBarChart
            title="Triage & Resolution Funnel"
            subtitle="Real-time engineering workflow stage"
            items={pipelineBars}
          />
        </section>
      )}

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
