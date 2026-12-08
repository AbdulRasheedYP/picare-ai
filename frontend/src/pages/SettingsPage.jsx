import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { listOrgApplications, updateApplication } from '../api/tenancyApi';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import PiProUpgradeCard from '../features/onboarding/PiProUpgradeCard';
import RolePermissionsMatrix from '../features/onboarding/RolePermissionsMatrix';
import TeamMembersPanel from '../features/onboarding/TeamMembersPanel';

const ROLE_BADGE = {
  owner: 'bg-purple-100 text-purple-800 border-purple-200',
  admin: 'bg-indigo-100 text-indigo-800 border-indigo-200',
  developer: 'bg-brand-50 text-brand-700 border-brand-200',
  viewer: 'bg-slate-100 text-slate-700 border-slate-200',
};

const VIEW_HEADER = {
  general: {
    title: 'General & App Settings',
    subtitle: 'Manage your Pi identity, organization workspaces, and portal configuration.',
  },
  roles: {
    title: 'Team Members & Access Roles',
    subtitle: 'Invite teammates by Pi username and control organization permissions.',
  },
  billing: {
    title: 'Plan & Pi Payments',
    subtitle: 'Upgrade workspaces with Pi and review blockchain-verified receipts.',
  },
};

const VALID_TABS = new Set(['general', 'roles', 'billing']);

export default function SettingsPage() {
  const { user, organizations, loading: authLoading } = useAuth();
  const [searchParams] = useSearchParams();
  const rawTab = searchParams.get('tab');
  const activeTab = VALID_TABS.has(rawTab) ? rawTab : 'general';

  const [selectedOrgId, setSelectedOrgId] = useState('');
  const [apps, setApps] = useState([]);
  const [selectedAppId, setSelectedAppId] = useState('');
  const [loadingApps, setLoadingApps] = useState(false);

  const [appName, setAppName] = useState('');
  const [appDesc, setAppDesc] = useState('');
  const [appUrl, setAppUrl] = useState('');
  const [appActive, setAppActive] = useState(true);
  const [savingApp, setSavingApp] = useState(false);
  const [savedAppMsg, setSavedAppMsg] = useState('');
  const [copiedEmbed, setCopiedEmbed] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (organizations.length > 0 && !selectedOrgId) {
      setSelectedOrgId(organizations[0].organization_id);
    }
  }, [organizations, selectedOrgId]);

  const loadAppsForOrg = useCallback(async (orgId) => {
    if (!orgId) {
      setApps([]);
      return;
    }
    setLoadingApps(true);
    setError(null);
    try {
      const list = await listOrgApplications(orgId);
      setApps(list || []);
      if (list && list.length > 0) {
        setSelectedAppId((prev) => (prev && list.some((a) => a.id === prev) ? prev : list[0].id));
      } else {
        setSelectedAppId('');
      }
    } catch (err) {
      setError(err.message || 'Unable to load workspace applications.');
    } finally {
      setLoadingApps(false);
    }
  }, []);

  useEffect(() => {
    if (user && selectedOrgId) {
      loadAppsForOrg(selectedOrgId);
    }
  }, [user, selectedOrgId, loadAppsForOrg]);

  const selectedOrg =
    organizations.find((o) => o.organization_id === selectedOrgId) || organizations[0] || null;
  const selectedApp = apps.find((a) => a.id === selectedAppId) || apps[0] || null;

  useEffect(() => {
    if (selectedApp) {
      setAppName(selectedApp.name || '');
      setAppDesc(selectedApp.description || '');
      setAppUrl(selectedApp.pi_app_url || '');
      setAppActive(Boolean(selectedApp.is_active));
      setSavedAppMsg('');
    }
  }, [selectedApp]);

  if (authLoading) {
    return <LoadingState message="Loading settings..." />;
  }

  if (!user) {
    return (
      <div className="max-w-xl mx-auto ui-card p-6 space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Sign in to manage Settings</h1>
        <p className="text-sm text-slate-600">
          Authenticate with Pi to access organization roles, application settings, and Pi billing.
        </p>
        <PiSignInButton />
      </div>
    );
  }

  const callerRole = selectedOrg?.role || 'viewer';
  const canEditApp = callerRole === 'owner' || callerRole === 'admin';
  const headerMeta = VIEW_HEADER[activeTab];

  const handleSaveApp = async (event) => {
    event.preventDefault();
    if (!selectedApp) return;
    setSavingApp(true);
    setError(null);
    setSavedAppMsg('');
    try {
      const updated = await updateApplication(selectedApp.id, {
        name: appName.trim(),
        description: appDesc.trim(),
        pi_app_url: appUrl.trim() || null,
        is_active: appActive,
      });
      setApps((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      setSavedAppMsg('Application configuration saved.');
    } catch (err) {
      setError(err.message || 'Unable to save application settings.');
    } finally {
      setSavingApp(false);
    }
  };

  return (
    <div className="space-y-5">
      <header className="ui-card p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900">
            {headerMeta.title}
          </h1>
          <p className="text-xs sm:text-sm text-slate-600 mt-0.5">{headerMeta.subtitle}</p>
        </div>

        {organizations.length > 0 && (
          <div className="flex flex-wrap items-center gap-2.5">
            <div>
              <label htmlFor="settings-org-select" className="sr-only">
                Active Organization
              </label>
              <select
                id="settings-org-select"
                value={selectedOrg?.organization_id || ''}
                onChange={(e) => setSelectedOrgId(e.target.value)}
                className="min-h-[40px] rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold leading-snug"
              >
                {organizations.map((org) => (
                  <option key={org.organization_id} value={org.organization_id}>
                    {org.name} ({org.role})
                  </option>
                ))}
              </select>
            </div>
            {selectedOrg && (
              <span
                className={`rounded-full border px-2.5 py-1 text-[11px] font-bold uppercase ${
                  ROLE_BADGE[callerRole] || ROLE_BADGE.viewer
                }`}
              >
                Role: {callerRole}
              </span>
            )}
          </div>
        )}
      </header>

      <ErrorBanner message={error} />

      {organizations.length === 0 ? (
        <section className="ui-card p-6 space-y-4">
          <div className="space-y-1">
            <h2 className="text-base font-bold text-slate-900">
              Account Identity: @{user.pi_username}
            </h2>
            <p className="text-xs text-slate-600">
              You have not created or joined a developer organization yet. Complete onboarding to
              manage team roles and Pi plans.
            </p>
          </div>
          <Link to="/onboarding" className="ui-btn-primary text-xs px-4">
            Create Organization in Onboarding →
          </Link>
        </section>
      ) : activeTab === 'roles' ? (
        <div className="grid gap-5 lg:grid-cols-12 items-start">
          <div className="lg:col-span-7 min-w-0">
            <TeamMembersPanel
              organizationId={selectedOrg.organization_id}
              callerRole={callerRole}
            />
          </div>
          <div className="lg:col-span-5 min-w-0">
            <RolePermissionsMatrix />
          </div>
        </div>
      ) : activeTab === 'billing' ? (
        <div className="grid gap-5 lg:grid-cols-12 items-start">
          <div className="lg:col-span-7 min-w-0">
            <PiProUpgradeCard
              organizationId={selectedOrg.organization_id}
              organizationName={selectedOrg.name}
              currentPlan={selectedOrg.plan || 'free'}
            />
          </div>
          <aside className="lg:col-span-5 ui-card p-5 space-y-3.5 min-w-0">
            <div>
              <h2 className="text-base font-bold text-slate-900">Workspace Tier Comparison</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Transparent Pi-powered pricing with verified on-chain receipts.
              </p>
            </div>
            <ul className="space-y-2 text-xs">
              <li className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1">
                <p className="font-bold text-slate-900">Starter Free (0 π)</p>
                <p className="text-slate-600">
                  Public Reporting Portal, semantic duplicate clustering, and basic AI triage.
                </p>
              </li>
              <li className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 space-y-1">
                <p className="font-bold text-emerald-900">PiCare Pro (5 π / 30 days)</p>
                <p className="text-emerald-800">
                  Unlimited portals, PRO Verified badge in Directory, priority AI root-cause plans,
                  and blockchain payment receipts.
                </p>
              </li>
            </ul>
          </aside>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12 items-start">
          <section className="lg:col-span-5 ui-card p-5 space-y-4 min-w-0">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-slate-900">Pi Account &amp; Workspaces</h2>
              <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold uppercase text-emerald-700">
                Pi Verified
              </span>
            </div>
            <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-3.5 space-y-1">
              <p className="text-[11px] font-semibold uppercase text-slate-400">
                Signed-in Pioneer
              </p>
              <p className="text-sm font-mono font-bold text-slate-900">@{user.pi_username}</p>
              <p className="text-[11px] font-mono text-slate-500 truncate">{user.pi_uid}</p>
            </div>
            <div className="space-y-2">
              <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                Your Organizations ({organizations.length})
              </p>
              <ul className="space-y-2">
                {organizations.map((org) => (
                  <li
                    key={org.organization_id}
                    className="rounded-xl border border-slate-200/80 bg-white px-3.5 py-2.5 flex items-center justify-between gap-2 text-xs"
                  >
                    <span className="font-semibold text-slate-800 truncate">{org.name}</span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${
                          ROLE_BADGE[org.role] || ROLE_BADGE.viewer
                        }`}
                      >
                        {org.role}
                      </span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                        {org.plan || 'free'}
                      </span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <section className="lg:col-span-7 ui-card p-5 space-y-4 min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-bold text-slate-900">Application Configuration</h2>
              {apps.length > 1 && (
                <select
                  aria-label="Select application to configure"
                  value={selectedApp?.id || ''}
                  onChange={(e) => setSelectedAppId(e.target.value)}
                  className="min-h-[38px] rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold leading-snug"
                >
                  {apps.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {loadingApps ? (
              <LoadingState message="Loading applications..." />
            ) : !selectedApp ? (
              <div className="rounded-xl border border-dashed border-slate-200 p-5 text-center space-y-2">
                <p className="text-sm font-semibold text-slate-800">
                  No applications in {selectedOrg.name} yet
                </p>
                <Link to="/onboarding" className="ui-btn-primary text-xs px-4">
                  Register First App →
                </Link>
              </div>
            ) : (
              <form onSubmit={handleSaveApp} className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="general-app-name"
                      className="block text-xs font-semibold text-slate-700"
                    >
                      Application Name
                    </label>
                    <input
                      id="general-app-name"
                      type="text"
                      required
                      minLength={2}
                      disabled={!canEditApp}
                      value={appName}
                      onChange={(e) => setAppName(e.target.value)}
                      className="ui-input mt-1"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="general-app-url"
                      className="block text-xs font-semibold text-slate-700"
                    >
                      PiNet / App URL
                    </label>
                    <input
                      id="general-app-url"
                      type="url"
                      disabled={!canEditApp}
                      value={appUrl}
                      onChange={(e) => setAppUrl(e.target.value)}
                      className="ui-input mt-1"
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="general-app-desc"
                    className="block text-xs font-semibold text-slate-700"
                  >
                    Portal Description
                  </label>
                  <textarea
                    id="general-app-desc"
                    rows={2}
                    disabled={!canEditApp}
                    value={appDesc}
                    onChange={(e) => setAppDesc(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-300 p-3 text-sm disabled:bg-slate-100"
                  />
                </div>

                <label className="flex items-center gap-2.5 text-xs sm:text-sm text-slate-700">
                  <input
                    type="checkbox"
                    disabled={!canEditApp}
                    checked={appActive}
                    onChange={(e) => setAppActive(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300"
                  />
                  <span>Reporting Portal active (accepting customer bug reports)</span>
                </label>

                {savedAppMsg && (
                  <p className="text-xs font-semibold text-emerald-700">{savedAppMsg}</p>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2">
                  {canEditApp ? (
                    <button
                      type="submit"
                      disabled={savingApp}
                      className="ui-btn-primary text-xs px-4"
                    >
                      {savingApp ? 'Saving...' : 'Save Changes'}
                    </button>
                  ) : (
                    <span className="text-xs text-slate-500">
                      Only Owners/Admins can edit application configuration.
                    </span>
                  )}
                  <Link
                    to={`/report/${selectedApp.reporting_slug}`}
                    className="ui-btn-secondary text-xs px-3.5"
                  >
                    Preview Portal →
                  </Link>
                </div>

                <div className="pt-3 border-t border-slate-100 space-y-2">
                  <p className="text-xs font-bold text-slate-800">
                    Embed Support Link in Your Pi App
                  </p>
                  <div className="rounded-xl bg-slate-950 text-slate-100 p-3 flex flex-wrap items-center justify-between gap-2">
                    <code className="text-[11px] font-mono text-brand-300 break-all flex-1 min-w-0">
                      {`<a href="${selectedApp.reporting_url}" target="_blank" rel="noopener noreferrer">Report Bug & Check Live Status on PiCare AI</a>`}
                    </code>
                    <button
                      type="button"
                      onClick={async () => {
                        const snippet = `<a href="${selectedApp.reporting_url}" target="_blank" rel="noopener noreferrer">Report Bug & Check Live Status on PiCare AI</a>`;
                        await navigator.clipboard?.writeText(snippet);
                        setCopiedEmbed(true);
                        setTimeout(() => setCopiedEmbed(false), 2000);
                      }}
                      className="min-h-[38px] shrink-0 px-3 rounded-lg bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
                    >
                      {copiedEmbed ? 'Copied!' : 'Copy HTML'}
                    </button>
                  </div>
                </div>
              </form>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
