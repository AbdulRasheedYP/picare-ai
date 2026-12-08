import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getTrackedReport, resolveApiAssetUrl } from '../api/reportingApi';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import SeverityBadge from '../components/SeverityBadge';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import FollowupThread from '../features/tracking/FollowupThread';
import StatusTimeline from '../features/tracking/StatusTimeline';

export default function TrackReportPage() {
  const { trackingRef } = useParams();
  const { user, loading: authLoading } = useAuth();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadReport = useCallback(async () => {
    if (!user || !trackingRef) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await getTrackedReport(trackingRef);
      setReport(data);
    } catch (err) {
      setReport(null);
      setError(err.message || 'Unable to load report tracking details.');
    } finally {
      setLoading(false);
    }
  }, [trackingRef, user]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  if (authLoading || loading) {
    return <LoadingState message="Loading report progress..." />;
  }

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Sign in to track {trackingRef}</h1>
        <PiSignInButton />
      </div>
    );
  }

  if (!report) {
    return (
      <div className="space-y-4">
        <ErrorBanner message={error || 'Report not found.'} onRetry={loadReport} />
        <Link to="/my-reports" className="text-sm font-medium text-brand-600 hover:underline">
          ← Back to My Reports
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <header className="ui-card p-4 sm:p-5 space-y-2">
        <Link to="/my-reports" className="text-xs font-semibold text-brand-600 hover:underline">
          ← Back to My Reports
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <p className="text-xs font-mono text-slate-500">
              {report.tracking_ref} · {report.application_name}
            </p>
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900 mt-0.5 break-words">
              {report.title}
            </h1>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {report.incident_summary?.severity && (
              <SeverityBadge severity={report.incident_summary.severity} />
            )}
            <StatusBadge status={report.status} />
          </div>
        </div>
      </header>

      <div className="grid gap-5 lg:grid-cols-12 items-start">
        <div className="lg:col-span-7 space-y-5 min-w-0">
          <StatusTimeline currentStatus={report.status} aiStatus={report.ai_status} />

          <section className="ui-card p-5 space-y-3">
            <h2 className="text-base font-bold text-slate-900">Submitted Details</h2>
            <p className="text-sm text-slate-700 whitespace-pre-wrap">{report.description}</p>
            {report.steps_to_reproduce && (
              <div className="pt-2 border-t border-slate-100">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Steps to Reproduce
                </h3>
                <p className="mt-1 text-sm text-slate-700 whitespace-pre-wrap">
                  {report.steps_to_reproduce}
                </p>
              </div>
            )}

            {report.attachments?.length > 0 && (
              <div className="pt-2 border-t border-slate-100 space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Attached Screenshots
                </h3>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {report.attachments.map((att) => (
                    <a
                      key={att.id}
                      href={resolveApiAssetUrl(att.url)}
                      target="_blank"
                      rel="noreferrer"
                      className="block rounded-xl border border-slate-200 overflow-hidden bg-slate-50"
                    >
                      <img
                        src={resolveApiAssetUrl(att.url)}
                        alt="Submitted issue screenshot"
                        className="h-32 w-full object-cover"
                      />
                    </a>
                  ))}
                </div>
              </div>
            )}
          </section>
        </div>

        <div className="lg:col-span-5 space-y-5 min-w-0">
          {report.incident_summary?.resolution_notes && (
            <section className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 space-y-1.5">
              <h2 className="text-sm font-bold text-emerald-900">Developer Resolution Notes</h2>
              <p className="text-sm text-emerald-800 whitespace-pre-wrap">
                {report.incident_summary.resolution_notes}
              </p>
            </section>
          )}

          <FollowupThread
            trackingRef={report.tracking_ref}
            followups={report.followups || []}
            reportStatus={report.status}
            onFollowupAdded={(created, verified) => {
              setReport((prev) => ({
                ...prev,
                status: verified ? 'verified' : prev.status,
                followups: [...(prev.followups || []), created],
              }));
            }}
          />
        </div>
      </div>
    </div>
  );
}
