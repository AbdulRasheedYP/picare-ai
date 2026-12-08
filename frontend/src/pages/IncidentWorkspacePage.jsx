import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  getDashboardAttachmentUrl,
  getIncidentDetail,
  listAppIncidents,
} from '../api/dashboardApi';
import { getApplication } from '../api/tenancyApi';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import SeverityBadge from '../components/SeverityBadge';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import AiInvestigationPanel from '../features/dashboard/AiInvestigationPanel';
import DuplicateReviewBanner from '../features/dashboard/DuplicateReviewBanner';
import ResolutionForm from '../features/dashboard/ResolutionForm';

const WRITE_ROLES = new Set(['owner', 'admin', 'developer']);

export default function IncidentWorkspacePage() {
  const { appId, incidentId } = useParams();
  const navigate = useNavigate();
  const { user, organizations, loading: authLoading } = useAuth();
  const [app, setApp] = useState(null);
  const [detail, setDetail] = useState(null);
  const [otherIncidents, setOtherIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionError, setActionError] = useState(null);

  const loadWorkspace = useCallback(
    async ({ silent = false } = {}) => {
      if (!user || !appId || !incidentId) {
        setLoading(false);
        return;
      }
      if (!silent) {
        setLoading(true);
      }
      setError(null);
      try {
        const [appInfo, workspaceDetail, allIncidents] = await Promise.all([
          getApplication(appId),
          getIncidentDetail(appId, incidentId),
          listAppIncidents(appId, { pageSize: 25 }),
        ]);
        setApp(appInfo);
        setDetail(workspaceDetail);
        setOtherIncidents((allIncidents.items || []).filter((item) => item.id !== incidentId));
      } catch (err) {
        setError(err.message || 'Unable to load incident workspace.');
      } finally {
        setLoading(false);
      }
    },
    [appId, incidentId, user],
  );

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  if (authLoading || loading) {
    return <LoadingState message="Loading Incident Workspace..." />;
  }

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Sign in required</h1>
        <PiSignInButton />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="space-y-4">
        <ErrorBanner message={error || 'Incident not found.'} onRetry={loadWorkspace} />
        <Link
          to={`/apps/${appId}/dashboard`}
          className="text-sm font-medium text-brand-600 hover:underline"
        >
          ← Back to Dashboard
        </Link>
      </div>
    );
  }

  const { incident, reports } = detail;
  const orgMembership = app
    ? organizations.find((org) => org.organization_id === app.organization_id)
    : null;
  const callerRole = orgMembership?.role || 'viewer';
  const canWrite = WRITE_ROLES.has(callerRole);
  const anyAnalysing = reports.some(
    (rep) => rep.ai_status === 'pending' || rep.ai_status === 'processing',
  );
  const primaryReportWithAi = reports.find((rep) => rep.ai_investigation) || reports[0] || null;

  const handleDuplicateResolved = async (res, decision) => {
    if ((decision === 'split_new' || decision === 'merge_into') && res.incident_id !== incidentId) {
      navigate(`/apps/${appId}/incidents/${res.incident_id}`);
      return;
    }
    await loadWorkspace({ silent: true });
  };

  return (
    <div className="space-y-5">
      <header className="ui-card p-4 sm:p-5 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        <div className="space-y-1.5 min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={`/apps/${appId}/dashboard`}
              className="text-xs font-semibold text-brand-600 hover:underline"
            >
              ← {app?.name || 'App'} Dashboard
            </Link>
            <span className="text-slate-300">·</span>
            <SeverityBadge severity={incident.severity} />
            <StatusBadge status={incident.status} />
            <span className="text-xs text-slate-500 capitalize">
              {incident.category.replace('_', '/')}
            </span>
            <span className="text-xs font-medium text-slate-600">
              {incident.report_count} report(s) · ~{incident.estimated_affected_users} affected
            </span>
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900 break-words">
            {incident.title}
          </h1>
          <p className="text-sm text-slate-600 max-w-3xl">{incident.summary}</p>
        </div>

        <button
          type="button"
          onClick={() => loadWorkspace({ silent: true })}
          className="ui-btn-secondary text-xs px-4 shrink-0 self-start"
        >
          Refresh Workspace
        </button>
      </header>

      {anyAnalysing && (
        <div
          role="status"
          className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 flex flex-wrap items-center justify-between gap-3"
        >
          <p className="text-xs font-medium text-indigo-800">
            AI analysis is still running on one or more linked reports. Refresh to inspect the
            latest diagnosis.
          </p>
          <button
            type="button"
            onClick={() => loadWorkspace({ silent: true })}
            className="min-h-[44px] px-4 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
          >
            Refresh AI Status
          </button>
        </div>
      )}

      <ErrorBanner message={actionError} onRetry={() => setActionError(null)} />

      <div className="grid gap-6 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 space-y-6">
          <AiInvestigationPanel
            investigation={primaryReportWithAi?.ai_investigation || null}
            aiStatus={primaryReportWithAi?.ai_status || 'pending'}
          />

          <section className="space-y-4">
            <h2 className="text-lg font-bold text-slate-900">
              Linked Customer Reports ({reports.length})
            </h2>

            {reports.length === 0 ? (
              <EmptyState
                title="No reports currently linked"
                description="All linked reports may have been split or merged into another incident."
              />
            ) : (
              reports.map((rep) => (
                <article key={rep.id} className="ui-card p-5 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <span className="text-xs font-mono font-semibold text-brand-700">
                        {rep.tracking_ref}
                      </span>
                      <h3 className="text-base font-semibold text-slate-900 mt-0.5">{rep.title}</h3>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={rep.status} />
                      <span className="text-xs text-slate-500">AI: {rep.ai_status}</span>
                    </div>
                  </div>

                  <p className="text-sm text-slate-700 whitespace-pre-line">{rep.description}</p>

                  {rep.steps_to_reproduce && (
                    <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700 space-y-1">
                      <p className="font-semibold text-slate-800">Steps to Reproduce</p>
                      <p className="whitespace-pre-line">{rep.steps_to_reproduce}</p>
                    </div>
                  )}

                  {rep.attachments?.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-semibold text-slate-700">Customer Screenshots</p>
                      <div className="flex flex-wrap gap-3">
                        {rep.attachments.map((att) => (
                          <a
                            key={att.id}
                            href={getDashboardAttachmentUrl(att.url)}
                            target="_blank"
                            rel="noreferrer"
                            className="block rounded-xl border border-slate-200 overflow-hidden bg-slate-50 hover:opacity-90 transition"
                          >
                            <img
                              src={getDashboardAttachmentUrl(att.url)}
                              alt={`Screenshot for ${rep.tracking_ref}`}
                              className="h-28 w-40 object-cover"
                            />
                          </a>
                        ))}
                      </div>
                    </div>
                  )}

                  <DuplicateReviewBanner
                    appId={appId}
                    report={rep}
                    otherIncidents={otherIncidents}
                    canWrite={canWrite}
                    onResolved={handleDuplicateResolved}
                    onError={setActionError}
                  />

                  {rep.followups?.length > 0 && (
                    <div className="border-t border-slate-100 pt-3 space-y-2">
                      <p className="text-xs font-semibold text-slate-600">Notes &amp; Follow-ups</p>
                      <ul className="space-y-2">
                        {rep.followups.map((fu) => (
                          <li
                            key={fu.id}
                            className={`rounded-xl p-3 text-xs ${
                              fu.is_public
                                ? 'bg-slate-50 border border-slate-200 text-slate-800'
                                : 'bg-amber-50/70 border border-amber-200 text-amber-950'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2 mb-1">
                              <span className="font-semibold capitalize">{fu.author_role}</span>
                              <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-medium text-slate-600">
                                {fu.is_public ? 'Customer Visible' : 'Internal Only'}
                              </span>
                            </div>
                            <p>{fu.message}</p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </article>
              ))
            )}
          </section>
        </div>

        <aside className="lg:col-span-5 lg:sticky lg:top-24">
          <ResolutionForm
            appId={appId}
            incident={incident}
            canWrite={canWrite}
            onUpdated={() => loadWorkspace({ silent: true })}
          />
        </aside>
      </div>
    </div>
  );
}
