import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { getPortalApp, getPortalPulse, voteIncidentMeToo } from '../api/reportingApi';
import { claimCommunityApp, createOrganization, listOrganizations } from '../api/tenancyApi';
import { RadialProgressRing, StackedHealthBar } from '../components/AnalyticsCharts';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import SeverityBadge from '../components/SeverityBadge';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import ReportForm from '../features/portal/ReportForm';
import ReportSuccessCard from '../features/portal/ReportSuccessCard';

const HEALTH_META = {
  operational: {
    label: 'All Systems Operational',
    classes: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    dot: 'bg-emerald-500',
    ringColor: '#059669',
  },
  degraded: {
    label: 'Active Issues Reported',
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
    ringColor: '#d97706',
  },
  critical: {
    label: 'Critical Issue Alert',
    classes: 'bg-red-50 text-red-800 border-red-200',
    dot: 'bg-red-500 animate-pulse',
    ringColor: '#dc2626',
  },
};

export default function ReportingPortalPage() {
  const { reportingSlug } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user, loading: authLoading, refreshSession } = useAuth();
  const [portalApp, setPortalApp] = useState(null);
  const [pulse, setPulse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [voteError, setVoteError] = useState(null);
  const [votingId, setVotingId] = useState('');
  const [showAllIncidents, setShowAllIncidents] = useState(false);
  const [submittedResult, setSubmittedResult] = useState(null);
  const [showClaimPanel, setShowClaimPanel] = useState(searchParams.get('claim') === '1');
  const [claimOrgs, setClaimOrgs] = useState([]);
  const [claimOrgId, setClaimOrgId] = useState('');
  const [newOrgName, setNewOrgName] = useState('');
  const [claiming, setClaiming] = useState(false);
  const [claimError, setClaimError] = useState(null);

  const loadPortal = useCallback(async () => {
    if (!reportingSlug) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await getPortalApp(reportingSlug);
      setPortalApp(data);
      try {
        const pulseData = await getPortalPulse(reportingSlug);
        setPulse(pulseData);
      } catch {
        setPulse(null);
      }
    } catch (err) {
      setPortalApp(null);
      setError(err.message || 'Unable to load reporting portal.');
    } finally {
      setLoading(false);
    }
  }, [reportingSlug]);

  useEffect(() => {
    loadPortal();
  }, [loadPortal]);

  useEffect(() => {
    if (!showClaimPanel || !user) {
      return;
    }
    listOrganizations()
      .then((list) => {
        const eligible = (list || []).filter((o) => o.role === 'owner' || o.role === 'admin');
        setClaimOrgs(eligible);
        if (eligible.length > 0 && !claimOrgId) {
          setClaimOrgId(eligible[0].id);
        }
      })
      .catch(() => {
        setClaimOrgs([]);
      });
  }, [showClaimPanel, user, claimOrgId]);

  const handleClaimApp = async (event) => {
    event.preventDefault();
    if (!portalApp) {
      return;
    }
    setClaiming(true);
    setClaimError(null);
    try {
      let targetOrgId = claimOrgId;
      if (!targetOrgId) {
        const cleanOrg = newOrgName.trim();
        if (cleanOrg.length < 2) {
          throw new Error('Enter an organization or studio name to claim this app.');
        }
        const slug = cleanOrg
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, '-')
          .replace(/^-+|-+$/g, '')
          .slice(0, 60);
        const createdOrg = await createOrganization({
          name: cleanOrg,
          slug: slug || `studio-${Date.now()}`,
        });
        targetOrgId = createdOrg.id;
      }
      const claimed = await claimCommunityApp(portalApp.application_id, targetOrgId);
      await refreshSession({ silent: true });
      navigate(`/apps/${claimed.id}/dashboard`);
    } catch (err) {
      setClaimError(err.message || 'Unable to claim this application.');
    } finally {
      setClaiming(false);
    }
  };

  const handleMeToo = async (incidentId) => {
    if (!user) {
      setVoteError('Sign in with Pi below to confirm you are also experiencing this issue.');
      return;
    }
    setVotingId(incidentId);
    setVoteError(null);
    try {
      const res = await voteIncidentMeToo(reportingSlug, incidentId);
      setPulse((prev) =>
        prev
          ? {
              ...prev,
              incidents: prev.incidents.map((inc) =>
                inc.id === incidentId
                  ? {
                      ...inc,
                      estimated_affected_users: res.estimated_affected_users,
                      viewer_has_voted: true,
                    }
                  : inc,
              ),
            }
          : prev,
      );
    } catch (err) {
      setVoteError(err.message || 'Could not record confirmation.');
    } finally {
      setVotingId('');
    }
  };

  if (loading) {
    return <LoadingState message="Loading application reporting portal..." />;
  }

  if (!portalApp) {
    return (
      <div className="max-w-3xl mx-auto space-y-4">
        <ErrorBanner message={error || 'Reporting portal unavailable.'} onRetry={loadPortal} />
      </div>
    );
  }

  const healthMeta = HEALTH_META[pulse?.health_status || 'operational'] || HEALTH_META.operational;
  const knownIncidents = pulse?.incidents || [];
  const visibleIncidents = showAllIncidents ? knownIncidents : knownIncidents.slice(0, 2);
  const critHighCount = knownIncidents.filter((i) =>
    ['critical', 'high'].includes(i.severity),
  ).length;
  const medLowCount = knownIncidents.length - critHighCount;

  return (
    <div className="max-w-6xl mx-auto space-y-5">
      <header className="ui-card p-4 sm:p-5 bg-gradient-to-br from-white via-white to-brand-50/40 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3.5 sm:gap-4">
        <div className="space-y-1.5 min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center whitespace-nowrap rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-brand-700">
              Live App Pulse &amp; Support Portal
            </span>
            {pulse && (
              <span
                className={`inline-flex items-center whitespace-nowrap gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${healthMeta.classes}`}
              >
                <span className={`h-2 w-2 rounded-full ${healthMeta.dot}`} />
                {healthMeta.label}
              </span>
            )}
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900 break-words">
            {portalApp.name}
          </h1>
          {portalApp.description && (
            <p className="text-xs sm:text-sm text-slate-600 line-clamp-2">
              {portalApp.description}
            </p>
          )}
        </div>

        {pulse && (
          <div className="flex items-center justify-between sm:justify-start gap-4 shrink-0 w-full sm:w-auto rounded-2xl border border-slate-200/80 bg-white px-4 py-2.5">
            <RadialProgressRing
              value={pulse.resolution_rate_pct}
              label="Resolution"
              size={54}
              strokeColor={healthMeta.ringColor}
            />
            <div className="grid grid-cols-2 gap-x-4 gap-y-0.5 text-xs">
              <div>
                <p className="text-[10px] font-semibold uppercase text-slate-400">Open</p>
                <p className="text-base font-extrabold text-slate-900 tabular-nums">
                  {pulse.open_incidents_count}
                </p>
              </div>
              <div>
                <p className="text-[10px] font-semibold uppercase text-slate-400">Fixed</p>
                <p className="text-base font-extrabold text-emerald-700 tabular-nums">
                  {pulse.resolved_incidents_count}
                </p>
              </div>
            </div>
          </div>
        )}
      </header>

      {portalApp.is_claimed === false && (
        <section className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-indigo-100 border border-indigo-200 px-2.5 py-0.5 text-[10px] font-bold uppercase text-indigo-800">
                  Community Tracked · Unclaimed
                </span>
                <p className="text-xs font-bold text-slate-900">
                  Are you the developer of {portalApp.name}?
                </p>
              </div>
              <p className="text-xs text-slate-600">
                Claim this app to unlock your private AI Triage Dashboard and manage reported bugs.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowClaimPanel((prev) => !prev)}
              className="ui-btn-primary text-xs px-4"
            >
              {showClaimPanel ? 'Hide Claim Panel' : 'Claim Developer Dashboard →'}
            </button>
          </div>

          {showClaimPanel && (
            <div className="rounded-xl border border-indigo-200 bg-white p-4 space-y-3">
              {!user ? (
                <div className="space-y-2">
                  <p className="text-xs font-medium text-slate-700">
                    Sign in with Pi first to attach this app to your developer workspace:
                  </p>
                  <PiSignInButton label="Sign in with Pi to Claim" />
                </div>
              ) : (
                <form onSubmit={handleClaimApp} className="space-y-3">
                  <ErrorBanner message={claimError} />
                  {claimOrgs.length > 0 ? (
                    <div className="flex flex-wrap items-end gap-2.5">
                      <div className="flex-1 min-w-[200px]">
                        <label
                          htmlFor="claim-org-select"
                          className="block text-xs font-semibold text-slate-700"
                        >
                          Claim into Organization
                        </label>
                        <select
                          id="claim-org-select"
                          value={claimOrgId}
                          onChange={(e) => setClaimOrgId(e.target.value)}
                          className="ui-input mt-1"
                        >
                          {claimOrgs.map((org) => (
                            <option key={org.id} value={org.id}>
                              {org.name} ({org.role})
                            </option>
                          ))}
                        </select>
                      </div>
                      <button
                        type="submit"
                        disabled={claiming}
                        className="ui-btn-primary text-xs px-4"
                      >
                        {claiming ? 'Claiming Workspace...' : 'Confirm & Open Dashboard →'}
                      </button>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-end gap-2.5">
                      <div className="flex-1 min-w-[200px]">
                        <label
                          htmlFor="claim-new-org"
                          className="block text-xs font-semibold text-slate-700"
                        >
                          Create Studio / Organization Name
                        </label>
                        <input
                          id="claim-new-org"
                          type="text"
                          required
                          minLength={2}
                          maxLength={150}
                          placeholder="e.g. PiNet Official Team"
                          value={newOrgName}
                          onChange={(e) => setNewOrgName(e.target.value)}
                          className="ui-input mt-1"
                        />
                      </div>
                      <button
                        type="submit"
                        disabled={claiming}
                        className="ui-btn-primary text-xs px-4"
                      >
                        {claiming ? 'Claiming...' : 'Create Org & Claim App →'}
                      </button>
                    </div>
                  )}
                </form>
              )}
            </div>
          )}
        </section>
      )}

      <div className="grid gap-5 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 min-w-0">
          {authLoading ? (
            <LoadingState message="Checking Pi authentication..." />
          ) : !user ? (
            <div className="ui-card p-6 space-y-4">
              <h2 className="text-base font-semibold text-slate-900">Sign in with Pi to submit</h2>
              <p className="text-sm text-slate-600">
                Verify with your Pi account so you can receive a tracking number and follow
                resolution updates.
              </p>
              <PiSignInButton />
            </div>
          ) : submittedResult ? (
            <ReportSuccessCard result={submittedResult} appName={portalApp.name} />
          ) : (
            <ReportForm portalApp={portalApp} onSubmitted={setSubmittedResult} />
          )}
        </div>

        <aside className="lg:col-span-5 space-y-4 min-w-0">
          <section className="ui-card p-4 sm:p-5 space-y-3.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  Live Issue Pulse &amp; Known Bugs
                </h2>
                <p className="text-[11px] text-slate-500">
                  Same issue? Confirm with 1 tap instead of refiling.
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-bold text-slate-700 tabular-nums shrink-0">
                {knownIncidents.length}
              </span>
            </div>

            {pulse && (
              <div className="rounded-xl bg-slate-50 border border-slate-200/70 p-3 space-y-3">
                <StackedHealthBar
                  title="Status Mix"
                  segments={[
                    {
                      label: 'Open',
                      count: pulse.open_incidents_count,
                      colorClass: 'bg-amber-500',
                      textClass: 'text-amber-700',
                    },
                    {
                      label: 'Resolved',
                      count: pulse.resolved_incidents_count,
                      colorClass: 'bg-emerald-500',
                      textClass: 'text-emerald-700',
                    },
                  ]}
                />
                {knownIncidents.length > 0 && (
                  <StackedHealthBar
                    title="Severity Pulse"
                    segments={[
                      {
                        label: 'Critical/High',
                        count: critHighCount,
                        colorClass: 'bg-red-500',
                        textClass: 'text-red-700',
                      },
                      {
                        label: 'Medium/Low',
                        count: medLowCount,
                        colorClass: 'bg-brand-500',
                        textClass: 'text-brand-700',
                      },
                    ]}
                  />
                )}
              </div>
            )}

            <ErrorBanner message={voteError} />

            {knownIncidents.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-4 text-center space-y-1">
                <p className="text-xs font-semibold text-emerald-700">
                  No active incidents reported
                </p>
                <p className="text-[11px] text-slate-500">
                  Spotted something wrong? Use the form to alert the developer with AI triage.
                </p>
              </div>
            ) : (
              <>
                <ul className="space-y-2.5">
                  {visibleIncidents.map((inc) => (
                    <li
                      key={inc.id}
                      className="rounded-xl border border-slate-200/90 bg-white p-3 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <SeverityBadge severity={inc.severity} />
                          <StatusBadge status={inc.status} />
                        </div>
                        <span className="text-[11px] font-medium text-slate-500 tabular-nums">
                          {inc.estimated_affected_users} Pioneer(s) affected
                        </span>
                      </div>

                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-semibold text-slate-900 line-clamp-2 flex-1 min-w-0">
                          {inc.title}
                        </p>
                        <button
                          type="button"
                          disabled={inc.viewer_has_voted || votingId === inc.id}
                          onClick={() => handleMeToo(inc.id)}
                          className={`min-h-[36px] shrink-0 px-3 rounded-lg text-[11px] font-semibold border transition ${
                            inc.viewer_has_voted
                              ? 'bg-emerald-50 border-emerald-200 text-emerald-700 cursor-default'
                              : 'bg-brand-50/50 border-brand-200 text-brand-700 hover:bg-brand-100/70'
                          }`}
                        >
                          {inc.viewer_has_voted
                            ? '✓ Confirmed (+1)'
                            : votingId === inc.id
                              ? '...'
                              : 'Me Too (+1)'}
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>

                {knownIncidents.length > 2 && (
                  <button
                    type="button"
                    onClick={() => setShowAllIncidents((prev) => !prev)}
                    className="w-full min-h-[36px] rounded-xl border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600 hover:bg-slate-100 transition"
                  >
                    {showAllIncidents
                      ? 'Show fewer issues'
                      : `View all ${knownIncidents.length} known issues`}
                  </button>
                )}
              </>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
