import { useCallback, useEffect, useState } from 'react';
import { listOrgApplications, listOrganizations } from '../api/tenancyApi';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import AppSetupCard, { AppCard } from '../features/onboarding/AppSetupCard';
import OrgSetupForm from '../features/onboarding/OrgSetupForm';

export default function OnboardingPage() {
  const { user, loading: authLoading } = useAuth();
  const [orgs, setOrgs] = useState([]);
  const [selectedOrgId, setSelectedOrgId] = useState('');
  const [apps, setApps] = useState([]);
  const [loadingOrgs, setLoadingOrgs] = useState(false);
  const [loadingApps, setLoadingApps] = useState(false);
  const [error, setError] = useState(null);

  const loadOrganizations = useCallback(async () => {
    if (!user) {
      return;
    }
    setLoadingOrgs(true);
    setError(null);
    try {
      const data = await listOrganizations();
      setOrgs(data);
      if (data.length > 0) {
        setSelectedOrgId((prev) => prev || data[0].id);
      }
    } catch (err) {
      setError(err.message || 'Unable to load organizations.');
    } finally {
      setLoadingOrgs(false);
    }
  }, [user]);

  const loadApps = useCallback(async (orgId) => {
    if (!orgId) {
      setApps([]);
      return;
    }
    setLoadingApps(true);
    setError(null);
    try {
      const data = await listOrgApplications(orgId);
      setApps(data);
    } catch (err) {
      setError(err.message || 'Unable to load applications.');
    } finally {
      setLoadingApps(false);
    }
  }, []);

  useEffect(() => {
    loadOrganizations();
  }, [loadOrganizations]);

  useEffect(() => {
    loadApps(selectedOrgId);
  }, [loadApps, selectedOrgId]);

  if (authLoading) {
    return <LoadingState message="Checking Pi session..." />;
  }

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Developer & Business Onboarding</h1>
        <p className="text-sm text-slate-600">
          Sign in with your Pi account to register an organization, add your Pi application, and
          generate your Reporting Portal link.
        </p>
        <PiSignInButton />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Developer Onboarding</h1>
        <p className="text-sm text-slate-600 mt-1">
          Create an organization and register Pi applications to receive structured customer issue
          reports.
        </p>
      </div>

      <ErrorBanner message={error} onRetry={loadOrganizations} />

      <OrgSetupForm
        onCreated={(newOrg) => {
          setOrgs((prev) => [...prev, newOrg]);
          setSelectedOrgId(newOrg.id);
        }}
      />

      {loadingOrgs ? (
        <LoadingState message="Loading your organizations..." />
      ) : orgs.length === 0 ? (
        <EmptyState
          title="No organizations yet"
          description="Create your first organization above to register a Pi application."
        />
      ) : (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-4 flex flex-wrap items-center justify-between gap-3">
            <label htmlFor="active-org-select" className="text-sm font-medium text-slate-700">
              Active Organization
            </label>
            <select
              id="active-org-select"
              value={selectedOrgId}
              onChange={(e) => setSelectedOrgId(e.target.value)}
              className="min-h-[44px] min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 text-sm font-medium"
            >
              {orgs.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name} ({org.role})
                </option>
              ))}
            </select>
          </div>

          {selectedOrgId && (
            <>
              <AppSetupCard
                organizationId={selectedOrgId}
                onCreated={(newApp) => setApps((prev) => [...prev, newApp])}
              />

              <section className="space-y-3">
                <h2 className="text-lg font-semibold text-slate-900">Registered Applications</h2>
                {loadingApps ? (
                  <LoadingState message="Loading applications..." />
                ) : apps.length === 0 ? (
                  <EmptyState
                    title="No applications registered yet"
                    description="Register your first Pi application above to generate a Reporting Portal URL."
                  />
                ) : (
                  <div className="grid gap-4 sm:grid-cols-2">
                    {apps.map((app) => (
                      <AppCard key={app.id} app={app} />
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </div>
      )}
    </div>
  );
}
