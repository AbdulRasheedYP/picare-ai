import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listOrgApplications, listOrganizations } from '../api/tenancyApi';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import { AppCard } from '../features/onboarding/AppSetupCard';

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Register & Generate Link',
    desc: 'Set up your organization in a 4-step guided wizard and get a custom Reporting Portal URL.',
  },
  {
    step: '02',
    title: 'Collect Structured Reports',
    desc: 'Pioneers submit clear bug descriptions and sanitized screenshots right inside Pi Browser.',
  },
  {
    step: '03',
    title: 'AI Triage & Resolution',
    desc: 'Gemini redacts secrets, groups duplicate complaints via pgvector, and drafts verification plans.',
  },
];

function AuthenticatedHomeHub({ user }) {
  const [orgs, setOrgs] = useState([]);
  const [selectedOrgId, setSelectedOrgId] = useState('');
  const [apps, setApps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const orgList = await listOrganizations();
      setOrgs(orgList);
      if (orgList.length > 0) {
        const firstId = orgList[0].id;
        setSelectedOrgId(firstId);
        const appList = await listOrgApplications(firstId);
        setApps(appList);
      } else {
        setApps([]);
      }
    } catch (err) {
      setError(err.message || 'Unable to load workspace summary.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  const handleOrgSwitch = async (orgId) => {
    setSelectedOrgId(orgId);
    try {
      const appList = await listOrgApplications(orgId);
      setApps(appList);
    } catch (err) {
      setError(err.message || 'Unable to load applications.');
    }
  };

  const selectedOrg = orgs.find((o) => o.id === selectedOrgId) || null;

  return (
    <div className="space-y-8">
      <section className="ui-card p-6 sm:p-8 bg-gradient-to-br from-white via-white to-brand-50/50">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1.5">
            <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 border border-brand-100 px-3 py-0.5 text-xs font-semibold text-brand-700">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Signed in as @{user.pi_username}
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
              PiCare AI Workspace Hub
            </h1>
            <p className="text-sm text-slate-600">
              Launch app dashboards, track bug reports, or explore the Pi Ecosystem Directory.
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <Link to="/onboarding" className="ui-btn-primary text-xs px-4">
              {orgs.length === 0 ? 'Start 4-Step Setup →' : '+ Setup New App'}
            </Link>
            <Link to="/directory" className="ui-btn-secondary text-xs px-4">
              Explore Pi Apps Directory
            </Link>
            <Link to="/my-reports" className="ui-btn-secondary text-xs px-4">
              My Submitted Reports
            </Link>
          </div>
        </div>
      </section>

      <ErrorBanner message={error} onRetry={loadWorkspace} />

      {loading ? (
        <LoadingState message="Loading your PiCare workspace..." />
      ) : orgs.length === 0 || apps.length === 0 ? (
        <section className="grid gap-4 sm:grid-cols-3">
          <Link
            to="/onboarding"
            className="ui-card p-6 space-y-2 border-brand-200 bg-brand-50/40 hover:shadow-elevated transition"
          >
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-brand-600 text-xs font-bold text-white">
              1
            </span>
            <h2 className="font-bold text-slate-900">Developer 4-Step Setup →</h2>
            <p className="text-sm text-slate-600">
              {orgs.length === 0
                ? 'Create your organization and register your first Pi app in 60 seconds.'
                : `Add your first Pi app inside ${selectedOrg?.name || 'your workspace'}.`}
            </p>
          </Link>

          <Link to="/directory" className="ui-card p-6 space-y-2 hover:shadow-elevated transition">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-100 text-xs font-bold text-emerald-800">
              2
            </span>
            <h2 className="font-bold text-slate-900">Explore Ecosystem Directory →</h2>
            <p className="text-sm text-slate-600">
              Browse live Pi applications, view bug resolution rates, or report an issue.
            </p>
          </Link>

          <Link to="/my-reports" className="ui-card p-6 space-y-2 hover:shadow-elevated transition">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-slate-100 text-xs font-bold text-slate-700">
              3
            </span>
            <h2 className="font-bold text-slate-900">Track My Bug Reports →</h2>
            <p className="text-sm text-slate-600">
              Follow developer status updates and confirm verified fixes in Pi Browser.
            </p>
          </Link>
        </section>
      ) : (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-lg font-bold text-slate-900">Your Applications</h2>
              {selectedOrg?.plan === 'pro' && (
                <span className="rounded-full bg-emerald-100 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold uppercase text-emerald-800">
                  PRO Workspace
                </span>
              )}
            </div>

            {orgs.length > 1 && (
              <select
                aria-label="Switch active organization"
                value={selectedOrgId}
                onChange={(e) => handleOrgSwitch(e.target.value)}
                className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-semibold leading-snug"
              >
                {orgs.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name} ({org.role})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {apps.map((app) => (
              <AppCard key={app.id} app={app} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

export default function LandingPage() {
  const { user, loading } = useAuth();

  if (loading) {
    return <LoadingState message="Checking Pi session..." />;
  }

  if (user) {
    return <AuthenticatedHomeHub user={user} />;
  }

  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-3xl border border-slate-200/80 bg-white p-6 sm:p-10 lg:p-12 shadow-elevated">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 border border-brand-100 px-3.5 py-1 text-xs font-semibold text-brand-700">
            <span className="h-2 w-2 rounded-full bg-brand-600" />
            Pi Ecosystem Issue Intelligence
          </span>

          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-slate-900 leading-tight">
            Turn user bug reports into structured developer intelligence.
          </h1>

          <p className="text-slate-600 max-w-2xl text-sm sm:text-base leading-relaxed">
            PiCare AI gives every Pi application a zero-friction Reporting Portal, automatic
            semantic duplicate grouping, and verified AI root-cause triage—while keeping Pioneers
            updated end to end.
          </p>

          <div className="pt-2 space-y-3">
            <PiSignInButton />
            <div>
              <Link
                to="/directory"
                className="inline-flex items-center text-xs font-semibold text-brand-600 hover:underline"
              >
                Browse Public Pi App Reliability Directory →
              </Link>
            </div>
          </div>
        </div>
      </section>

      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900">How PiCare AI Works</h2>
          <p className="text-xs text-slate-500">
            End-to-end reliability loop for Pi developers and Pioneers
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          {WORKFLOW_STEPS.map((item) => (
            <div key={item.step} className="ui-card p-6 space-y-3">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-brand-50 text-xs font-bold text-brand-700">
                {item.step}
              </span>
              <h3 className="font-semibold text-slate-900">{item.title}</h3>
              <p className="text-sm text-slate-600 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        <div className="ui-card p-5 space-y-1.5">
          <h3 className="font-semibold text-slate-900">Simple Reporting Portal</h3>
          <p className="text-sm text-slate-600">
            Share one link in your Pi app so Pioneers can report bugs with screenshots in seconds.
          </p>
        </div>
        <div className="ui-card p-5 space-y-1.5">
          <h3 className="font-semibold text-slate-900">Duplicate Grouping</h3>
          <p className="text-sm text-slate-600">
            Semantic similarity groups recurring complaints into shared incidents automatically.
          </p>
        </div>
        <div className="ui-card p-5 space-y-1.5">
          <h3 className="font-semibold text-slate-900">Actionable Investigation</h3>
          <p className="text-sm text-slate-600">
            Separates confirmed facts from AI hypotheses and generates verification checklists.
          </p>
        </div>
      </section>
    </div>
  );
}
