import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { listOrgApplications, listOrganizations } from '../api/tenancyApi';
import EmptyState, { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import AppSetupCard, { AppCard } from '../features/onboarding/AppSetupCard';
import OrgSetupForm from '../features/onboarding/OrgSetupForm';
import PiProUpgradeCard from '../features/onboarding/PiProUpgradeCard';

const WIZARD_STEPS = [
  { id: 1, title: 'Sign In', desc: 'Pi Identity' },
  { id: 2, title: 'Organization', desc: 'Team Workspace' },
  { id: 3, title: 'Register App', desc: 'Portal Setup' },
  { id: 4, title: 'Ready to Launch', desc: 'Share & Monitor' },
];

function WizardStepper({ currentStep }) {
  return (
    <nav aria-label="Onboarding progress" className="ui-card p-4 sm:p-5">
      <ol className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {WIZARD_STEPS.map((step) => {
          const isCompleted = currentStep > step.id;
          const isCurrent = currentStep === step.id;
          return (
            <li
              key={step.id}
              className={`flex items-center gap-3 rounded-xl px-3 py-2.5 border transition ${
                isCurrent
                  ? 'border-brand-500 bg-brand-50/70'
                  : isCompleted
                    ? 'border-emerald-200 bg-emerald-50/60'
                    : 'border-slate-200 bg-slate-50/60'
              }`}
            >
              <span
                className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                  isCurrent
                    ? 'bg-brand-600 text-white'
                    : isCompleted
                      ? 'bg-emerald-600 text-white'
                      : 'bg-slate-200 text-slate-600'
                }`}
              >
                {isCompleted ? '✓' : step.id}
              </span>
              <div className="min-w-0">
                <p
                  className={`text-xs font-bold truncate ${
                    isCurrent
                      ? 'text-brand-900'
                      : isCompleted
                        ? 'text-emerald-900'
                        : 'text-slate-600'
                  }`}
                >
                  {step.title}
                </p>
                <p className="text-[11px] text-slate-500 truncate">{step.desc}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export default function OnboardingPage() {
  const { user, loading: authLoading } = useAuth();
  const [orgs, setOrgs] = useState([]);
  const [selectedOrgId, setSelectedOrgId] = useState('');
  const [apps, setApps] = useState([]);
  const [wizardStep, setWizardStep] = useState(2);
  const [showNewOrgForm, setShowNewOrgForm] = useState(false);
  const [newlyCreatedApp, setNewlyCreatedApp] = useState(null);
  const [copiedNewLink, setCopiedNewLink] = useState(false);
  const [loadingOrgs, setLoadingOrgs] = useState(false);
  const [loadingApps, setLoadingApps] = useState(false);
  const [error, setError] = useState(null);
  const initialRoutedRef = useRef(false);
  const selectedOrgRef = useRef('');

  const selectOrg = useCallback((orgId) => {
    selectedOrgRef.current = orgId;
    setSelectedOrgId(orgId);
  }, []);

  const loadApps = useCallback(async (orgId, { autoAdvance = false } = {}) => {
    if (!orgId) {
      setApps([]);
      return;
    }
    setLoadingApps(true);
    setError(null);
    try {
      const data = await listOrgApplications(orgId);
      setApps(data);
      if (autoAdvance && !initialRoutedRef.current) {
        initialRoutedRef.current = true;
        setWizardStep(data.length > 0 ? 4 : 3);
      }
    } catch (err) {
      setError(err.message || 'Unable to load applications.');
    } finally {
      setLoadingApps(false);
    }
  }, []);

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
        const firstId = selectedOrgRef.current || data[0].id;
        selectOrg(firstId);
        setShowNewOrgForm(false);
        await loadApps(firstId, { autoAdvance: true });
      } else {
        initialRoutedRef.current = true;
        setWizardStep(2);
        setShowNewOrgForm(true);
      }
    } catch (err) {
      setError(err.message || 'Unable to load organizations.');
    } finally {
      setLoadingOrgs(false);
    }
  }, [loadApps, selectOrg, user]);

  useEffect(() => {
    loadOrganizations();
  }, [loadOrganizations]);

  useEffect(() => {
    if (selectedOrgId && initialRoutedRef.current) {
      loadApps(selectedOrgId);
    }
  }, [loadApps, selectedOrgId]);

  const selectedOrg = orgs.find((o) => o.id === selectedOrgId) || null;

  const handleCopyLaunchUrl = async (url) => {
    try {
      await navigator.clipboard?.writeText(url);
      setCopiedNewLink(true);
      setTimeout(() => setCopiedNewLink(false), 2000);
    } catch {
      setCopiedNewLink(false);
    }
  };

  if (authLoading) {
    return <LoadingState message="Checking Pi session..." />;
  }

  if (!user) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <WizardStepper currentStep={1} />
        <div className="ui-card p-6 sm:p-8 space-y-4">
          <span className="inline-flex items-center rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand-700">
            Step 1 · Pi Authentication
          </span>
          <h1 className="text-2xl font-bold text-slate-900">Developer &amp; Business Onboarding</h1>
          <p className="text-sm text-slate-600 leading-relaxed">
            Follow our quick 4-step wizard to create your organization, register your Pi
            application, and launch a customer Reporting Portal.
          </p>
          <div className="pt-2">
            <PiSignInButton />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Developer Onboarding
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Step-by-step workspace setup for Pi application issue intelligence.
          </p>
        </div>

        {orgs.length > 0 && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                setShowNewOrgForm(false);
                setWizardStep(2);
              }}
              className={`min-h-[44px] px-3.5 rounded-xl text-xs font-semibold border transition ${
                wizardStep === 2
                  ? 'border-brand-500 bg-brand-50 text-brand-700'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              Organizations ({orgs.length})
            </button>
            {selectedOrg && (
              <button
                type="button"
                onClick={() => setWizardStep(3)}
                className={`min-h-[44px] px-3.5 rounded-xl text-xs font-semibold border transition ${
                  wizardStep === 3
                    ? 'border-brand-500 bg-brand-50 text-brand-700'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                + New Application
              </button>
            )}
            {apps.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  setNewlyCreatedApp(null);
                  setWizardStep(4);
                }}
                className={`min-h-[44px] px-3.5 rounded-xl text-xs font-semibold border transition ${
                  wizardStep === 4
                    ? 'border-brand-500 bg-brand-50 text-brand-700'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                My Apps ({apps.length})
              </button>
            )}
          </div>
        )}
      </div>

      <WizardStepper currentStep={wizardStep} />

      <ErrorBanner message={error} onRetry={loadOrganizations} />

      {loadingOrgs ? (
        <LoadingState message="Loading your organizations..." />
      ) : wizardStep === 2 ? (
        <div className="space-y-5">
          {orgs.length === 0 ? (
            <EmptyState
              title="No organizations yet"
              description="Step 2: Create your first organization below to continue to app registration."
            />
          ) : (
            !showNewOrgForm && (
              <div className="ui-card p-6 space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <span className="inline-flex items-center rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand-700">
                      Step 2 · Choose Workspace
                    </span>
                    <h2 className="text-lg font-bold text-slate-900 mt-1">
                      Select an Organization
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowNewOrgForm(true)}
                    className="ui-btn-secondary text-xs"
                  >
                    + Create New Organization
                  </button>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  {orgs.map((org) => {
                    const active = org.id === selectedOrgId;
                    return (
                      <button
                        key={org.id}
                        type="button"
                        onClick={() => selectOrg(org.id)}
                        className={`text-left rounded-xl border p-4 min-h-[72px] transition ${
                          active
                            ? 'border-brand-600 bg-brand-50/70 ring-2 ring-brand-500/20'
                            : 'border-slate-200 bg-white hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">{org.name}</span>
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-600">
                            {org.role}
                          </span>
                        </div>
                        <p className="text-xs font-mono text-slate-500 mt-1">{org.slug}</p>
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                  {apps.length > 0 ? (
                    <button
                      type="button"
                      onClick={() => {
                        setNewlyCreatedApp(null);
                        setWizardStep(4);
                      }}
                      className="ui-btn-secondary text-xs"
                    >
                      View Existing Apps ({apps.length})
                    </button>
                  ) : (
                    <span />
                  )}
                  <button
                    type="button"
                    disabled={!selectedOrgId}
                    onClick={() => setWizardStep(3)}
                    className="ui-btn-primary"
                  >
                    <span>Continue with {selectedOrg?.name || 'Organization'}</span>
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
              </div>
            )
          )}

          {(orgs.length === 0 || showNewOrgForm) && (
            <OrgSetupForm
              onCancel={orgs.length > 0 ? () => setShowNewOrgForm(false) : null}
              onCreated={(newOrg) => {
                setOrgs((prev) => [...prev, newOrg]);
                selectOrg(newOrg.id);
                setShowNewOrgForm(false);
                setWizardStep(3);
              }}
            />
          )}
        </div>
      ) : wizardStep === 3 && selectedOrg ? (
        <div className="space-y-4">
          <div className="ui-card px-5 py-3.5 flex flex-wrap items-center justify-between gap-2 bg-slate-50/70">
            <p className="text-xs text-slate-600">
              Active Organization:{' '}
              <strong className="text-slate-900">
                {selectedOrg.name} ({selectedOrg.role})
              </strong>
            </p>
            {apps.length > 0 && (
              <button
                type="button"
                onClick={() => {
                  setNewlyCreatedApp(null);
                  setWizardStep(4);
                }}
                className="text-xs font-semibold text-brand-600 hover:underline"
              >
                Skip to Registered Apps ({apps.length}) →
              </button>
            )}
          </div>

          <AppSetupCard
            organizationId={selectedOrg.id}
            onBack={() => setWizardStep(2)}
            onCreated={(newApp) => {
              setApps((prev) => [...prev, newApp]);
              setNewlyCreatedApp(newApp);
              setWizardStep(4);
            }}
          />
        </div>
      ) : (
        <div className="space-y-6">
          {newlyCreatedApp ? (
            <div className="rounded-2xl border border-emerald-200 bg-gradient-to-br from-emerald-50 to-white p-6 sm:p-8 space-y-5 shadow-card">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                    Step 4 · Setup Complete
                  </span>
                  <span className="text-xs font-mono text-slate-500">
                    {newlyCreatedApp.app_identifier}
                  </span>
                </div>
                <h2 className="text-xl font-bold text-slate-900">
                  {newlyCreatedApp.name} is ready for issue reporting
                </h2>
                <p className="text-sm text-slate-600">
                  Share this Reporting Portal link inside your Pi app so Pioneers can report bugs
                  with screenshots.
                </p>
              </div>

              <div className="rounded-xl border border-emerald-200 bg-white p-4 space-y-2">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Generated Customer Reporting URL
                </p>
                <div className="flex flex-wrap items-center gap-2">
                  <code className="flex-1 min-w-0 truncate text-sm font-mono text-slate-900">
                    {newlyCreatedApp.reporting_url}
                  </code>
                  <button
                    type="button"
                    onClick={() => handleCopyLaunchUrl(newlyCreatedApp.reporting_url)}
                    className="ui-btn-secondary text-xs px-4"
                  >
                    {copiedNewLink ? 'Copied!' : 'Copy Link'}
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <Link to={`/apps/${newlyCreatedApp.id}/dashboard`} className="ui-btn-primary">
                  <span>Open Developer Dashboard</span>
                  <span aria-hidden="true">→</span>
                </Link>
                <Link to={`/report/${newlyCreatedApp.reporting_slug}`} className="ui-btn-secondary">
                  Preview Reporting Portal
                </Link>
                <button type="button" onClick={() => setWizardStep(3)} className="ui-btn-secondary">
                  + Register Another App
                </button>
                <button
                  type="button"
                  onClick={() => setNewlyCreatedApp(null)}
                  className="ui-btn-secondary text-xs"
                >
                  View All Apps ({apps.length})
                </button>
              </div>
            </div>
          ) : (
            <section className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">
                    Registered Applications {selectedOrg ? `— ${selectedOrg.name}` : ''}
                  </h2>
                  <p className="text-xs text-slate-500">
                    Manage portals, teams, and developer triage dashboards.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setWizardStep(3)}
                  className="ui-btn-primary text-xs px-4"
                >
                  + Register Application
                </button>
              </div>

              {loadingApps ? (
                <LoadingState message="Loading applications..." />
              ) : apps.length === 0 ? (
                <EmptyState
                  title="No applications registered yet"
                  description="Register your first Pi application to generate a Reporting Portal URL."
                  action={
                    <button
                      type="button"
                      onClick={() => setWizardStep(3)}
                      className="ui-btn-primary"
                    >
                      Register Application →
                    </button>
                  }
                />
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  {apps.map((app) => (
                    <AppCard key={app.id} app={app} />
                  ))}
                </div>
              )}

              {selectedOrg && (
                <PiProUpgradeCard
                  organizationId={selectedOrg.id}
                  organizationName={selectedOrg.name}
                  currentPlan={selectedOrg.plan || 'free'}
                  onUpgraded={loadOrganizations}
                />
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
