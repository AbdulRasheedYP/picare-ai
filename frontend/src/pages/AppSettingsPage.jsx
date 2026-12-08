import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getApplication, updateApplication } from '../api/tenancyApi';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import PiProUpgradeCard from '../features/onboarding/PiProUpgradeCard';
import RolePermissionsMatrix from '../features/onboarding/RolePermissionsMatrix';
import TeamMembersPanel from '../features/onboarding/TeamMembersPanel';

export default function AppSettingsPage() {
  const { appId } = useParams();
  const { user, organizations, loading: authLoading } = useAuth();
  const [app, setApp] = useState(null);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [piAppUrl, setPiAppUrl] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [savedMsg, setSavedMsg] = useState('');
  const [copiedEmbed, setCopiedEmbed] = useState(false);

  const userId = user?.id;

  const loadApp = useCallback(async () => {
    if (!userId || !appId) {
      setLoading(false);
      return;
    }
    setLoading((prev) => (app ? prev : true));
    setError(null);
    try {
      const data = await getApplication(appId);
      setApp(data);
      setName(data.name);
      setDescription(data.description || '');
      setPiAppUrl(data.pi_app_url || '');
      setIsActive(data.is_active);
    } catch (err) {
      setError(err.message || 'Unable to load application settings.');
    } finally {
      setLoading(false);
    }
  }, [appId, userId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadApp();
  }, [loadApp]);

  const handleSave = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSavedMsg('');
    try {
      const updated = await updateApplication(appId, {
        name: name.trim(),
        description: description.trim(),
        pi_app_url: piAppUrl.trim() || null,
        is_active: isActive,
      });
      setApp(updated);
      setSavedMsg('Application settings saved.');
    } catch (err) {
      setError(err.message || 'Failed to update application settings.');
    } finally {
      setSaving(false);
    }
  };

  if (authLoading || loading) {
    return <LoadingState message="Loading application settings..." />;
  }

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Sign in required</h1>
        <PiSignInButton />
      </div>
    );
  }

  if (!app) {
    return (
      <div className="space-y-4">
        <ErrorBanner message={error || 'Application not found.'} onRetry={loadApp} />
        <Link to="/onboarding" className="text-sm font-medium text-brand-600 hover:underline">
          ← Back to Onboarding
        </Link>
      </div>
    );
  }

  const orgMembership = organizations.find((o) => o.organization_id === app.organization_id);
  const callerRole = orgMembership?.role || 'viewer';
  const canEdit = callerRole === 'owner' || callerRole === 'admin';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{app.name} Settings</h1>
          <p className="text-xs font-mono text-slate-500 mt-0.5">{app.app_identifier}</p>
        </div>
        {app.reporting_slug && (
          <Link to={`/report/${app.reporting_slug}`} className="ui-btn-secondary text-xs px-4">
            Open Reporting Portal →
          </Link>
        )}
      </div>

      <ErrorBanner message={error} onRetry={loadApp} />

      <div className="grid gap-5 lg:grid-cols-12 items-start">
        <div className="lg:col-span-6 space-y-5 min-w-0">
          <form onSubmit={handleSave} className="ui-card p-5 space-y-4">
            <h2 className="text-base font-bold text-slate-900">Application Configuration</h2>

            <div>
              <label htmlFor="settings-name" className="block text-xs font-medium text-slate-700">
                Application Name
              </label>
              <input
                id="settings-name"
                type="text"
                disabled={!canEdit}
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="ui-input mt-1"
              />
            </div>

            <div>
              <label htmlFor="settings-desc" className="block text-xs font-medium text-slate-700">
                Description
              </label>
              <textarea
                id="settings-desc"
                rows={3}
                disabled={!canEdit}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 p-3 text-sm disabled:bg-slate-100"
              />
            </div>

            <div>
              <label htmlFor="settings-url" className="block text-xs font-medium text-slate-700">
                Pi App / PiNet URL
              </label>
              <input
                id="settings-url"
                type="url"
                disabled={!canEdit}
                value={piAppUrl}
                onChange={(e) => setPiAppUrl(e.target.value)}
                className="ui-input mt-1"
              />
            </div>

            <label className="flex items-center gap-3 min-h-[44px] text-sm text-slate-700">
              <input
                type="checkbox"
                disabled={!canEdit}
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="h-5 w-5 rounded border-slate-300"
              />
              <span>Reporting Portal active (accepting customer issue reports)</span>
            </label>

            {savedMsg && <p className="text-xs font-medium text-emerald-700">{savedMsg}</p>}

            {canEdit && (
              <button type="submit" disabled={saving} className="ui-btn-primary text-xs px-5">
                {saving ? 'Saving...' : 'Save Settings'}
              </button>
            )}
          </form>

          <section className="ui-card p-5 space-y-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Embed Support Link in Your Pi App
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Drop this zero-SDK link in your Pi App footer or Help menu.
              </p>
            </div>
            <div className="rounded-xl bg-slate-950 text-slate-100 p-3.5 flex flex-wrap items-center justify-between gap-3">
              <code className="text-xs font-mono text-brand-300 break-all flex-1 min-w-0">
                {`<a href="${app.reporting_url}" target="_blank" rel="noopener noreferrer">Report Bug & Check Live Status on PiCare AI</a>`}
              </code>
              <button
                type="button"
                onClick={async () => {
                  const snippet = `<a href="${app.reporting_url}" target="_blank" rel="noopener noreferrer">Report Bug & Check Live Status on PiCare AI</a>`;
                  await navigator.clipboard?.writeText(snippet);
                  setCopiedEmbed(true);
                  setTimeout(() => setCopiedEmbed(false), 2000);
                }}
                className="min-h-[44px] shrink-0 px-3.5 rounded-xl bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
              >
                {copiedEmbed ? 'Copied Snippet!' : 'Copy HTML Snippet'}
              </button>
            </div>
          </section>
        </div>

        <div className="lg:col-span-6 space-y-5 min-w-0">
          <PiProUpgradeCard
            organizationId={app.organization_id}
            organizationName={orgMembership?.name}
            currentPlan={orgMembership?.plan || 'free'}
          />

          <TeamMembersPanel organizationId={app.organization_id} callerRole={callerRole} />

          <RolePermissionsMatrix />
        </div>
      </div>
    </div>
  );
}
