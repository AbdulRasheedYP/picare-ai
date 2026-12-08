import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { approvePiPayment, completePiPayment, simulateDevPayment } from '../api/paymentsApi';
import { getPortalDirectory, nominateCommunityApp } from '../api/reportingApi';
import {
  DonutBreakdownChart,
  HorizontalBarChart,
  RadialProgressRing,
} from '../components/AnalyticsCharts';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { ensurePiSdkInitialized, isPiBrowserRuntime, useAuth } from '../context/AuthContext';

const BOOST_AMOUNT_PI = 1;

const HEALTH_PILL = {
  operational: {
    label: 'Operational',
    classes: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  degraded: {
    label: 'Investigating',
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
  },
  critical: {
    label: 'Critical Alert',
    classes: 'bg-red-50 text-red-700 border-red-200',
    dot: 'bg-red-500 animate-pulse',
  },
};

const HUNTER_TIER_STYLE = {
  'Gold Guardian': 'bg-amber-100 text-amber-800 border-amber-200',
  'Silver Sentinel': 'bg-slate-200 text-slate-800 border-slate-300',
  'Bronze Scout': 'bg-orange-50 text-orange-800 border-orange-200',
};

const VALID_TABS = new Set(['apps', 'pulse', 'leaderboard']);

export default function EcosystemDirectoryPage() {
  const { user, devMockEnabled } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = VALID_TABS.has(searchParams.get('tab')) ? searchParams.get('tab') : 'apps';

  const [activeTab, setActiveTab] = useState(initialTab);
  const [directory, setDirectory] = useState(null);
  const [search, setSearch] = useState('');
  const [proOnly, setProOnly] = useState(false);
  const [claimFilter, setClaimFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [boostingId, setBoostingId] = useState('');
  const [boostNotice, setBoostNotice] = useState('');
  const [showNominateForm, setShowNominateForm] = useState(false);
  const [nomName, setNomName] = useState('');
  const [nomUrl, setNomUrl] = useState('');
  const [nomDesc, setNomDesc] = useState('');
  const [nominating, setNominating] = useState(false);
  const [nomError, setNomError] = useState(null);
  const [nominatedApp, setNominatedApp] = useState(null);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getPortalDirectory();
      setDirectory(data);
    } catch (err) {
      setError(err.message || 'Unable to load Pi Ecosystem Directory.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDirectory();
  }, [loadDirectory]);

  useEffect(() => {
    const paramTab = searchParams.get('tab');
    setActiveTab(VALID_TABS.has(paramTab) ? paramTab : 'apps');
  }, [searchParams]);

  const handleTabChange = (tabId) => {
    setActiveTab(tabId);
    if (tabId === 'apps') {
      setSearchParams({}, { replace: true });
    } else {
      setSearchParams({ tab: tabId }, { replace: true });
    }
  };

  const handleBoostApp = async (app) => {
    if (!user) {
      setError('Sign in with Pi first to boost bug triage priority.');
      return;
    }
    setBoostingId(app.id);
    setError(null);
    setBoostNotice('');

    const hasPiPayments =
      typeof window !== 'undefined' && typeof window.Pi?.createPayment === 'function';
    const canUsePiSdk = hasPiPayments && (isPiBrowserRuntime() || import.meta.env.MODE === 'test');

    if (canUsePiSdk) {
      try {
        ensurePiSdkInitialized();
        await Promise.resolve(
          window.Pi.createPayment(
            {
              amount: BOOST_AMOUNT_PI,
              memo: `Priority Bug Boost for ${app.name}`,
              metadata: { payment_type: 'priority_bug_boost', application_id: app.id },
            },
            {
              onReadyForServerApproval: async (paymentId) => {
                try {
                  await approvePiPayment({
                    payment_id: paymentId,
                    payment_type: 'priority_bug_boost',
                    application_id: app.id,
                    amount_pi: BOOST_AMOUNT_PI,
                    memo: `Priority Bug Boost for ${app.name}`,
                  });
                } catch (err) {
                  setError(err.message || 'Boost approval failed.');
                  setBoostingId('');
                }
              },
              onReadyForServerCompletion: async (paymentId, txid) => {
                try {
                  await completePiPayment({ payment_id: paymentId, txid });
                  setBoostNotice(`Sent ${BOOST_AMOUNT_PI} π Priority Boost to ${app.name}!`);
                } catch (err) {
                  setError(err.message || 'Boost completion failed.');
                } finally {
                  setBoostingId('');
                }
              },
              onCancel: () => setBoostingId(''),
              onError: (err) => {
                setError(err?.message || 'Pi payment failed.');
                setBoostingId('');
              },
            },
          ),
        );
      } catch (err) {
        setError(err?.message || 'Pi payment initialization failed.');
        setBoostingId('');
      }
      return;
    }

    if (devMockEnabled) {
      try {
        await simulateDevPayment({
          payment_type: 'priority_bug_boost',
          application_id: app.id,
          amount_pi: BOOST_AMOUNT_PI,
          memo: `Priority Bug Boost for ${app.name}`,
        });
        setBoostNotice(`Dev simulated ${BOOST_AMOUNT_PI} π Priority Boost for ${app.name}!`);
      } catch (err) {
        setError(err.message || 'Could not simulate priority boost.');
      } finally {
        setBoostingId('');
      }
      return;
    }

    setBoostingId('');
    setError('Open inside Pi Browser to send a Pi Priority Boost.');
  };

  const handleNominateSubmit = async (event) => {
    event.preventDefault();
    setNominating(true);
    setNomError(null);
    setNominatedApp(null);
    try {
      const created = await nominateCommunityApp({
        name: nomName.trim(),
        pi_app_url: nomUrl.trim() || null,
        description: nomDesc.trim(),
      });
      setNominatedApp(created);
      setNomName('');
      setNomUrl('');
      setNomDesc('');
      setShowNominateForm(false);
      await loadDirectory();
      handleTabChange('apps');
    } catch (err) {
      setNomError(err.message || 'Unable to nominate this Pi app.');
    } finally {
      setNominating(false);
    }
  };

  if (loading) {
    return <LoadingState message="Loading Pi Ecosystem Reliability Directory..." />;
  }

  const allApps = directory?.apps || [];
  const filteredApps = allApps.filter((app) => {
    if (proOnly && app.plan !== 'pro') {
      return false;
    }
    if (claimFilter === 'claimed' && app.is_claimed === false) {
      return false;
    }
    if (claimFilter === 'unclaimed' && app.is_claimed !== false) {
      return false;
    }
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      return (
        app.name.toLowerCase().includes(q) || (app.description || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  const summary = directory?.summary || {
    active_apps: 0,
    total_reports: 0,
    total_resolved_incidents: 0,
  };
  const hunters = directory?.top_bug_hunters || [];
  const livePulse = directory?.live_pulse || [];

  const operationalCnt = allApps.filter(
    (a) => (a.health_status || 'operational') === 'operational',
  ).length;
  const investigatingCnt = allApps.filter((a) => a.health_status === 'degraded').length;
  const criticalCnt = allApps.filter((a) => a.health_status === 'critical').length;
  const totalOpenAll = allApps.reduce((s, a) => s + (a.open_incidents || 0), 0);
  const totalResolvedAll = allApps.reduce((s, a) => s + (a.resolved_incidents || 0), 0);
  const overallFixRate =
    totalOpenAll + totalResolvedAll > 0
      ? Math.round((totalResolvedAll / (totalOpenAll + totalResolvedAll)) * 100)
      : 100;

  const topResolutionBars = [...allApps]
    .sort(
      (a, b) => b.resolution_rate_pct - a.resolution_rate_pct || b.total_reports - a.total_reports,
    )
    .slice(0, 4)
    .map((a) => ({
      label: a.name,
      value: a.resolution_rate_pct,
      maxValue: 100,
      displayValue: `${a.resolution_rate_pct}%`,
      colorClass: a.resolution_rate_pct >= 75 ? 'bg-emerald-500' : 'bg-brand-600',
    }));

  const subTabs = [
    { id: 'apps', label: 'Apps Directory', count: allApps.length },
    { id: 'pulse', label: 'Live Pulse & Insights', count: livePulse.length },
    { id: 'leaderboard', label: 'Bug Hunter Leaderboard', count: hunters.length },
  ];

  return (
    <div className="space-y-4">
      <section className="ui-card p-4 sm:p-5 bg-gradient-to-br from-white to-brand-50/40 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900">
              Pi App Reliability Directory
            </h1>
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <span className="inline-flex items-center gap-1 rounded-full bg-white border border-slate-200 px-2.5 py-0.5 font-semibold text-slate-800 tabular-nums">
                {summary.active_apps} Apps
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white border border-slate-200 px-2.5 py-0.5 font-semibold text-brand-700 tabular-nums">
                {summary.total_reports} Reports
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-white border border-slate-200 px-2.5 py-0.5 font-semibold text-emerald-700 tabular-nums">
                {summary.total_resolved_incidents} Fixed
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setShowNominateForm((prev) => !prev)}
              className="ui-btn-primary text-xs px-4"
            >
              {showNominateForm ? 'Close Nominate Form' : '+ Nominate Any Pi App'}
            </button>
          </div>
        </div>

        {showNominateForm && (
          <div className="rounded-2xl border border-brand-200 bg-white p-4 space-y-3 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  Nominate an Unclaimed Pi Ecosystem App
                </h2>
                <p className="text-xs text-slate-500">
                  Add any PiNet or Pi app so Pioneers can report bugs right away—its developer can
                  claim it anytime.
                </p>
              </div>
              <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700">
                Community Tracked
              </span>
            </div>

            {!user ? (
              <div className="space-y-2.5 pt-1">
                <p className="text-xs font-medium text-slate-700">
                  Sign in with your Pi account to nominate an ecosystem app:
                </p>
                <PiSignInButton label="Sign in with Pi to Nominate" />
              </div>
            ) : (
              <form onSubmit={handleNominateSubmit} className="space-y-3">
                <ErrorBanner message={nomError} />
                <div className="grid gap-3 sm:grid-cols-3">
                  <input
                    type="text"
                    required
                    minLength={2}
                    maxLength={150}
                    aria-label="Pi App Name"
                    placeholder="App name (e.g. PiMap Explorer)"
                    value={nomName}
                    onChange={(e) => setNomName(e.target.value)}
                    className="ui-input"
                  />
                  <input
                    type="url"
                    maxLength={500}
                    aria-label="Pi App URL"
                    placeholder="https://app.pinet.com (optional)"
                    value={nomUrl}
                    onChange={(e) => setNomUrl(e.target.value)}
                    className="ui-input"
                  />
                  <input
                    type="text"
                    maxLength={500}
                    aria-label="App Description"
                    placeholder="What does this Pi app do?"
                    value={nomDesc}
                    onChange={(e) => setNomDesc(e.target.value)}
                    className="ui-input"
                  />
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={nominating}
                    className="ui-btn-primary text-xs px-4"
                  >
                    {nominating ? 'Adding to Directory...' : 'Add Unclaimed Pi App'}
                  </button>
                </div>
              </form>
            )}
          </div>
        )}

        <div
          aria-label="Directory Sub-Menu"
          role="tablist"
          className="flex flex-wrap gap-2 pt-2 border-t border-slate-200/70"
        >
          {subTabs.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => handleTabChange(tab.id)}
                className={`inline-flex items-center gap-2 min-h-[40px] px-3.5 rounded-xl text-xs font-semibold border transition ${
                  active
                    ? 'bg-brand-600 text-white border-brand-600 shadow-sm'
                    : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <span>{tab.label}</span>
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                    active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-700'
                  }`}
                >
                  {tab.count}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {nominatedApp && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs text-emerald-900">
          <span>
            <strong>{nominatedApp.name}</strong> is now live in the Ecosystem Directory! Pioneers
            can submit issues &amp; status updates immediately.
          </span>
          <Link
            to={`/report/${nominatedApp.reporting_slug}`}
            className="font-bold text-emerald-800 hover:underline"
          >
            Open Live Pulse &amp; Report →
          </Link>
        </div>
      )}

      <ErrorBanner message={error} onRetry={loadDirectory} />
      {boostNotice && (
        <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          {boostNotice}
        </p>
      )}

      {activeTab === 'apps' && (
        <section className="space-y-4">
          <div className="ui-card p-3.5 sm:p-4 flex flex-wrap items-center justify-between gap-3">
            <input
              type="search"
              aria-label="Search Pi apps"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search Pi apps..."
              className="ui-input flex-1 min-w-[180px]"
            />

            <div className="flex flex-wrap items-center gap-2">
              <div
                className="flex flex-wrap items-center gap-1.5"
                role="group"
                aria-label="App status filter"
              >
                {[
                  { key: 'all', label: 'All' },
                  { key: 'claimed', label: 'Claimed' },
                  { key: 'unclaimed', label: 'Unclaimed' },
                ].map((opt) => (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setClaimFilter(opt.key)}
                    className={`min-h-[36px] rounded-lg px-2.5 text-xs font-semibold border transition ${
                      claimFilter === opt.key
                        ? 'bg-brand-50 border-brand-300 text-brand-700'
                        : 'bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              <label className="inline-flex items-center gap-1.5 min-h-[36px] px-2 text-xs font-semibold text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={proOnly}
                  onChange={(e) => setProOnly(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-brand-600"
                />
                <span>PRO Only</span>
              </label>
            </div>
          </div>

          {filteredApps.length === 0 ? (
            <EmptyState
              title="No matching Pi apps found"
              description="Try clearing your search or nominate any Pi app using the button above."
            />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {filteredApps.map((app) => {
                const health = HEALTH_PILL[app.health_status] || HEALTH_PILL.operational;
                return (
                  <article
                    key={app.id}
                    className="ui-card min-w-0 p-4 sm:p-5 space-y-3.5 flex flex-col justify-between transition hover:shadow-elevated"
                  >
                    <div className="space-y-2.5 min-w-0">
                      <div className="flex items-start justify-between gap-2 min-w-0">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <h2 className="text-base font-bold text-slate-900 break-words">
                              {app.name}
                            </h2>
                            {app.plan === 'pro' && (
                              <span className="rounded-full bg-emerald-100 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-800">
                                PRO
                              </span>
                            )}
                            {app.is_claimed === false && (
                              <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold uppercase text-indigo-700">
                                Unclaimed
                              </span>
                            )}
                          </div>
                          <p className="text-xs font-mono text-slate-500 truncate">
                            /report/{app.reporting_slug}
                          </p>
                        </div>

                        <span
                          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${health.classes}`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${health.dot}`} />
                          {health.label}
                        </span>
                      </div>

                      <p className="text-xs sm:text-sm text-slate-600 line-clamp-2 min-h-[2.25rem]">
                        {app.description || 'Active Pi Application Reporting Portal'}
                      </p>

                      <div className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-slate-500 font-medium">Resolution Rate</span>
                          <span className="font-bold text-slate-800 tabular-nums">
                            {app.resolution_rate_pct}%
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-emerald-500 transition-all"
                            style={{ width: `${app.resolution_rate_pct}%` }}
                          />
                        </div>
                        <p className="text-[11px] text-slate-500">
                          {app.resolved_incidents} of {app.resolved_incidents + app.open_incidents}{' '}
                          incident(s) resolved · {app.total_reports} report(s)
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-2 pt-1">
                      <Link
                        to={`/report/${app.reporting_slug}`}
                        className="ui-btn-primary text-xs px-3 flex-1 text-center"
                      >
                        Live Pulse &amp; Report
                      </Link>
                      {app.is_claimed === false ? (
                        <Link
                          to={`/report/${app.reporting_slug}?claim=1`}
                          className="ui-btn-secondary text-xs px-3"
                        >
                          Claim App →
                        </Link>
                      ) : (
                        <button
                          type="button"
                          disabled={boostingId === app.id}
                          onClick={() => handleBoostApp(app)}
                          className="ui-btn-secondary text-xs px-3"
                        >
                          {boostingId === app.id ? 'Boosting...' : `Boost (${BOOST_AMOUNT_PI} π)`}
                        </button>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}

      {activeTab === 'pulse' && (
        <section className="space-y-4">
          <div className="grid gap-4 md:grid-cols-3">
            <div className="ui-card p-4 flex items-center justify-between gap-4">
              <div className="space-y-1 min-w-0">
                <h2 className="text-xs font-bold uppercase tracking-wide text-slate-700">
                  Ecosystem Resolution Score
                </h2>
                <p className="text-[11px] text-slate-500">
                  {totalResolvedAll} fixed vs {totalOpenAll} open across active Pi apps
                </p>
                <p className="text-xs font-semibold text-emerald-700 pt-1">
                  {overallFixRate >= 60 ? 'Strong Reliability Trend' : 'Active Triage Underway'}
                </p>
              </div>
              <RadialProgressRing
                value={overallFixRate}
                label="Ecosystem Fix Rate"
                size={76}
                strokeColor="#059669"
              />
            </div>

            <DonutBreakdownChart
              title="App Health Mix"
              subtitle="Live operational status breakdown"
              centerLabel="Apps"
              segments={[
                { label: 'Operational', value: operationalCnt, color: '#059669' },
                { label: 'Investigating', value: investigatingCnt, color: '#d97706' },
                { label: 'Critical', value: criticalCnt, color: '#dc2626' },
              ]}
            />

            <HorizontalBarChart
              title="Top Resolution Rates"
              subtitle="Percentage of incidents fixed per app"
              items={topResolutionBars}
            />
          </div>

          <div className="ui-card p-5 space-y-3.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-bold text-slate-900">Live Ecosystem Pulse Feed</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Real-time issue reports, active alerts, and verified fixes across Pi apps
                </p>
              </div>
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500 animate-pulse shrink-0" />
            </div>

            {livePulse.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center">
                No recent ecosystem incidents recorded yet.
              </p>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {livePulse.map((evt) => {
                  const isFixed = ['resolved', 'verified', 'closed'].includes(evt.status);
                  return (
                    <Link
                      key={evt.incident_id}
                      to={`/report/${evt.reporting_slug}`}
                      className="block rounded-xl border border-slate-200/80 bg-slate-50/70 hover:bg-brand-50/40 p-3.5 transition space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span className="font-semibold text-brand-700 truncate">
                          {evt.application_name}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase shrink-0 ${
                            isFixed
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {isFixed ? 'Fixed' : evt.severity}
                        </span>
                      </div>
                      <p className="text-xs font-semibold text-slate-800 line-clamp-1">
                        {evt.title}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {evt.estimated_affected_users} Pioneer(s) affected · Confirm (+1) →
                      </p>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>
        </section>
      )}

      {activeTab === 'leaderboard' && (
        <section className="grid gap-4 lg:grid-cols-12 items-start">
          <div className="lg:col-span-8 ui-card p-5 space-y-4">
            <div>
              <h2 className="text-base font-bold text-slate-900">Top Pioneer Bug Hunters</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Community members helping Pi apps identify and verify production fixes
              </p>
            </div>

            {hunters.length === 0 ? (
              <p className="text-xs text-slate-500 py-4">
                Submit a helpful bug report to appear on the ecosystem leaderboard.
              </p>
            ) : (
              <ul className="space-y-2.5">
                {hunters.map((hunter, idx) => {
                  const tierClasses =
                    HUNTER_TIER_STYLE[hunter.rank_badge] || HUNTER_TIER_STYLE['Bronze Scout'];
                  return (
                    <li
                      key={hunter.pi_username}
                      className="rounded-xl border border-slate-200/80 bg-slate-50 px-4 py-3 flex flex-wrap items-center justify-between gap-3"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xs font-bold text-white">
                          {idx + 1}
                        </span>
                        <div className="min-w-0">
                          <span className="block truncate text-sm font-mono font-semibold text-slate-900">
                            @{hunter.pi_username}
                          </span>
                          <span className="text-xs font-medium text-emerald-700">
                            {hunter.resolved_reports} fixed · {hunter.total_reports} reports
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center gap-2.5 shrink-0">
                        {hunter.rank_badge && (
                          <span
                            className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${tierClasses}`}
                          >
                            {hunter.rank_badge}
                          </span>
                        )}
                        <span className="text-xs font-extrabold text-brand-700 tabular-nums">
                          {hunter.points ?? hunter.resolved_reports * 10 + hunter.total_reports * 2}{' '}
                          pts
                        </span>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          <aside className="lg:col-span-4 ui-card p-5 space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Bug-Hunter Rank Tiers</h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              Earn <strong>+2 pts</strong> for every clear bug report and <strong>+10 pts</strong>{' '}
              when the developer ships and verifies your fix.
            </p>
            <ul className="space-y-2 text-xs pt-1">
              <li className="flex items-center justify-between rounded-lg bg-amber-50/70 border border-amber-200 px-3 py-2">
                <span className="font-bold text-amber-800">Gold Guardian</span>
                <span className="font-semibold text-amber-900">30+ pts</span>
              </li>
              <li className="flex items-center justify-between rounded-lg bg-slate-100 border border-slate-300 px-3 py-2">
                <span className="font-bold text-slate-800">Silver Sentinel</span>
                <span className="font-semibold text-slate-900">10–29 pts</span>
              </li>
              <li className="flex items-center justify-between rounded-lg bg-orange-50/70 border border-orange-200 px-3 py-2">
                <span className="font-bold text-orange-800">Bronze Scout</span>
                <span className="font-semibold text-orange-900">2–9 pts</span>
              </li>
            </ul>
          </aside>
        </section>
      )}
    </div>
  );
}
