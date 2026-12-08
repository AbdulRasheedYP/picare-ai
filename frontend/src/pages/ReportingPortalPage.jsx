import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { getPortalApp, getPortalPulse, voteIncidentMeToo } from '../api/reportingApi';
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
  },
  degraded: {
    label: 'Active Issues Reported',
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
  },
  critical: {
    label: 'Critical Issue Alert',
    classes: 'bg-red-50 text-red-800 border-red-200',
    dot: 'bg-red-500 animate-pulse',
  },
};

export default function ReportingPortalPage() {
  const { reportingSlug } = useParams();
  const { user, loading: authLoading } = useAuth();
  const [portalApp, setPortalApp] = useState(null);
  const [pulse, setPulse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [voteError, setVoteError] = useState(null);
  const [votingId, setVotingId] = useState('');
  const [submittedResult, setSubmittedResult] = useState(null);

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
      <div className="max-w-2xl mx-auto space-y-4">
        <ErrorBanner message={error || 'Reporting portal unavailable.'} onRetry={loadPortal} />
      </div>
    );
  }

  const healthMeta = HEALTH_META[pulse?.health_status || 'operational'] || HEALTH_META.operational;
  const knownIncidents = pulse?.incidents || [];

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="ui-card p-6 space-y-3 bg-gradient-to-br from-white to-slate-50">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-brand-700">
            Live App Pulse &amp; Support Portal
          </span>
          {pulse && (
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${healthMeta.classes}`}
            >
              <span className={`h-2 w-2 rounded-full ${healthMeta.dot}`} />
              {healthMeta.label}
            </span>
          )}
        </div>

        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            {portalApp.name}
          </h1>
          {portalApp.description && (
            <p className="text-sm text-slate-600 mt-1">{portalApp.description}</p>
          )}
        </div>

        {pulse && (
          <div className="grid grid-cols-3 gap-2.5 pt-1 text-center sm:text-left">
            <div className="rounded-xl border border-slate-200 bg-white px-3 py-2">
              <p className="text-[10px] font-semibold uppercase text-slate-500">Resolution</p>
              <p className="text-base font-extrabold text-emerald-700 tabular-nums">
                {pulse.resolution_rate_pct}%
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white px-3 py-2">
              <p className="text-[10px] font-semibold uppercase text-slate-500">Open Issues</p>
              <p className="text-base font-extrabold text-slate-900 tabular-nums">
                {pulse.open_incidents_count}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white px-3 py-2">
              <p className="text-[10px] font-semibold uppercase text-slate-500">Fixed</p>
              <p className="text-base font-extrabold text-brand-700 tabular-nums">
                {pulse.resolved_incidents_count}
              </p>
            </div>
          </div>
        )}
      </div>

      {knownIncidents.length > 0 && (
        <section className="ui-card p-5 sm:p-6 space-y-3.5">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Experiencing a Known Issue? Confirm With One Tap
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Save time by checking if Pioneers already reported your issue below.
            </p>
          </div>

          <ErrorBanner message={voteError} />

          <ul className="space-y-2.5">
            {knownIncidents.slice(0, 4).map((inc) => (
              <li
                key={inc.id}
                className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-3.5 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="space-y-1.5 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <SeverityBadge severity={inc.severity} />
                    <StatusBadge status={inc.status} />
                  </div>
                  <p className="text-sm font-semibold text-slate-900 break-words">{inc.title}</p>
                  <p className="text-[11px] text-slate-500">
                    {inc.estimated_affected_users} Pioneer(s) affected · {inc.report_count}{' '}
                    report(s)
                  </p>
                </div>

                <button
                  type="button"
                  disabled={inc.viewer_has_voted || votingId === inc.id}
                  onClick={() => handleMeToo(inc.id)}
                  className={`min-h-[44px] shrink-0 px-3.5 rounded-xl text-xs font-semibold border transition ${
                    inc.viewer_has_voted
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-700 cursor-default'
                      : 'bg-white border-brand-200 text-brand-700 hover:bg-brand-50'
                  }`}
                >
                  {inc.viewer_has_voted
                    ? '✓ Confirmed (+1)'
                    : votingId === inc.id
                      ? 'Confirming...'
                      : 'Me Too (+1)'}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {authLoading ? (
        <LoadingState message="Checking Pi authentication..." />
      ) : !user ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Sign in with Pi to submit</h2>
          <p className="text-sm text-slate-600">
            Verify with your Pi account so you can receive a tracking number and follow resolution
            updates.
          </p>
          <PiSignInButton />
        </div>
      ) : submittedResult ? (
        <ReportSuccessCard result={submittedResult} appName={portalApp.name} />
      ) : (
        <ReportForm portalApp={portalApp} onSubmitted={setSubmittedResult} />
      )}
    </div>
  );
}
