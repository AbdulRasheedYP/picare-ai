import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { getPortalApp } from '../api/reportingApi';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import ReportForm from '../features/portal/ReportForm';
import ReportSuccessCard from '../features/portal/ReportSuccessCard';

export default function ReportingPortalPage() {
  const { reportingSlug } = useParams();
  const { user, loading: authLoading } = useAuth();
  const [portalApp, setPortalApp] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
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

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="ui-card p-6 space-y-1.5 bg-gradient-to-br from-white to-slate-50">
        <span className="inline-flex items-center rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-brand-700">
          Report an Issue
        </span>
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
          {portalApp.name}
        </h1>
        {portalApp.description && <p className="text-sm text-slate-600">{portalApp.description}</p>}
      </div>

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
